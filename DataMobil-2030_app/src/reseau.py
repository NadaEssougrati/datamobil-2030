"""
Graphe multimodal (§7.2).

Le graphe a trois « couches » pour un même lieu x :
    P|x  à pied (arrêts, gares, centroïdes)      -> marche, bus, car, train, navette, grand taxi, ferry
    T|x  dans un petit taxi                        -> axes routiers, tarif au km
    V|x  dans sa voiture                           -> axes routiers, carburant au km
Monter dans un taxi (P|x -> T|x) coûte la prise en charge + l'attente ; descendre (T|x -> P|x) est gratuit.
La voiture part de l'origine (V|origine) et se gare à l'arrivée (V|x -> P|x).

Une ligne de transport collectif est « dépliée » : pour chaque paire d'arrêts (a, b) de la ligne,
une arête directe a -> b (durée cumulée, ticket payé une fois, attente = fréquence / 2).
Ainsi le ticket n'est pas compté à chaque arrêt et chaque changement de ligne est pénalisé.
"""
import numpy as np
import networkx as nx
from .config import (VOT, PENALITE_CORRESP, BPR_ALPHA, BPR_BETA, VITESSE_MARCHE_KMH, DETOUR_MARCHE,
                     DIST_MAX_MARCHE_KM, ATTENTE_TAXI_MIN, PARKING_MIN, PARKING_STADE_MIN,
                     PARKING_STADE_MAD, OCC_CHARGE)
from .donnees import Donnees, km

MODES_SUR_ROUTE = {"bus", "car", "navette", "grand_taxi"}
MODES_FORFAIT = {"bus", "navette"}   # ticket unique quelle que soit la distance


def bpr(t0, v, c):
    return t0 * (1 + BPR_ALPHA * (v / c) ** BPR_BETA)


class Reseau:
    def __init__(self, d: Donnees):
        self.d = d
        self.pos = {r.id: (float(r.lat), float(r.lon)) for r in d.noeuds.itertuples()}
        for v in d.villes.itertuples():
            self.pos[v.ville_id] = (float(v.lat), float(v.lon))
        self.stade = "stade_tanger"
        t = d.tarifs.set_index("mode")
        taxi = "petit_taxi" if "petit_taxi" in t.index else "taxi"
        col_min = "prix_min" if "prix_min" in t.columns else "prix_min_mad"
        val = lambda m, c, defaut: float(t.at[m, c]) if m in t.index and t.at[m, c] == t.at[m, c] else defaut
        self.taxi_pec = val(taxi, "prise_en_charge", 1.6)
        self.taxi_km = val(taxi, "prix_km", 2.5)
        self.taxi_min = val(taxi, col_min, 7.0)          # course minimum du petit taxi
        self.voiture_km = val("voiture", "prix_km", 1.05)
        self._routes()
        self._lignes()
        self._marche()

    # ------------------------------------------------------------ axes routiers
    def _routes(self):
        r = self.d.aretes[self.d.aretes["mode"] == "route"]
        self.seg = []                      # liste des tronçons routiers
        self.seg_id = {}
        for e in r.itertuples():
            if (e.de, e.vers) in self.seg_id:
                continue
            vitesse = e.distance_km / (e.duree_min / 60) if e.duree_min > 0 else 30
            if self.stade in (e.de, e.vers):
                typ = "stade"
            elif vitesse >= 85:
                typ = "autoroute"
            elif e.distance_km > 15:
                typ = "interurbain"
            else:
                typ = "urbain"
            cap = float(e.capacite) if e.capacite == e.capacite and e.capacite else 1800.0
            self.seg_id[(e.de, e.vers)] = len(self.seg)
            self.seg.append(dict(de=e.de, vers=e.vers, t0=float(e.duree_min), km=float(e.distance_km),
                                 cap=cap, type=typ))
        self.n_seg = len(self.seg)
        self.t0 = np.array([s["t0"] for s in self.seg])
        self.cap = np.array([s["cap"] for s in self.seg])
        self.G_route = nx.DiGraph()
        for i, s in enumerate(self.seg):
            self.G_route.add_edge(s["de"], s["vers"], t0=s["t0"], i=i)

    def chemin_route(self, a, b):
        """Tronçons routiers empruntés par un bus/car entre deux arrêts (plus court chemin libre)."""
        try:
            p = nx.shortest_path(self.G_route, a, b, weight="t0")
            return [self.seg_id[(u, v)] for u, v in zip(p, p[1:])]
        except (nx.NetworkXNoPath, nx.NodeNotFound):
            return []

    # ------------------------------------------------------------ lignes de transport collectif
    def _lignes(self):
        tc = self.d.aretes[self.d.aretes["mode"] != "route"]
        tc = tc[tc["mode"] != "marche"]
        self.tc_seg = {}                   # clé "ligne|a|b" -> capacité (pers/h)
        self.rides = []                    # arêtes dépliées
        for (nom, mode), grp in tc.groupby(["ligne", "mode"]):
            adj = {}
            info = {}
            for e in grp.itertuples():
                adj.setdefault(e.de, []).append(e.vers)
                cap = float(e.capacite) if e.capacite == e.capacite and e.capacite else 300.0
                freq = float(e.frequence_min) if e.frequence_min == e.frequence_min and e.frequence_min else 30.0
                info[(e.de, e.vers)] = dict(duree=float(e.duree_min), cout=float(e.cout_mad), freq=freq, cap=cap)
                self.tc_seg[f"{nom}|{e.de}|{e.vers}"] = cap
            for depart in adj:
                # parcours sans revenir en arrière : toutes les descentes possibles depuis `depart`
                pile = [(depart, [depart])]
                while pile:
                    x, chemin = pile.pop()
                    for y in adj.get(x, []):
                        if y in chemin:
                            continue
                        c2 = chemin + [y]
                        pile.append((y, c2))
                        paires = list(zip(c2, c2[1:]))
                        infos = [info[p] for p in paires]
                        cout = max(i["cout"] for i in infos) if mode in MODES_FORFAIT else sum(i["cout"] for i in infos)
                        self.rides.append(dict(
                            de=depart, vers=y, mode=mode, ligne=nom, arrets=c2,
                            durees=[i["duree"] for i in infos], cout=cout,
                            freq=infos[0]["freq"], tc=[f"{nom}|{a}|{b}" for a, b in paires],
                            routes=[self.chemin_route(a, b) if mode in MODES_SUR_ROUTE else [] for a, b in paires],
                            navette=(mode == "navette" or nom.lower().startswith("navette"))))
        self.tc_cles = list(self.tc_seg)
        self.tc_index = {k: i for i, k in enumerate(self.tc_cles)}
        self.tc_cap = np.array([self.tc_seg[k] for k in self.tc_cles]) if self.tc_cles else np.zeros(0)

    # ------------------------------------------------------------ marche
    def _marche(self):
        self.marches = []
        ids = list(self.d.noeuds["id"])
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                dk = km(*self.pos[a], *self.pos[b]) * DETOUR_MARCHE
                if dk <= DIST_MAX_MARCHE_KM:
                    t = dk / VITESSE_MARCHE_KMH * 60
                    self.marches += [(a, b, t, dk), (b, a, t, dk)]
        expl = self.d.aretes[self.d.aretes["mode"] == "marche"]
        for e in expl.itertuples():
            self.marches.append((e.de, e.vers, float(e.duree_min), float(e.distance_km)))

    # ------------------------------------------------------------ graphe chargé
    def temps_routes(self, v_route):
        """Durée chargée de chaque tronçon routier (BPR)."""
        return bpr(self.t0, v_route, self.cap)

    def graphe(self, v_route=None, v_tc=None, match=False):
        """
        Construit le graphe pondéré pour un créneau.
        v_route : véhicules/heure par tronçon ; v_tc : personnes/heure par segment de ligne.
        Poids 'c' = coût généralisé C(e) = temps + coût / VOT + pénalité de correspondance.
        """
        v_route = np.zeros(self.n_seg) if v_route is None else v_route
        v_tc = np.zeros(len(self.tc_cles)) if v_tc is None else v_tc
        t_route = self.temps_routes(v_route)
        occ = v_tc / np.maximum(self.tc_cap, 1) if len(self.tc_cles) else v_tc
        G = nx.DiGraph()

        def ajoute(u, v, **a):
            a["c"] = a["temps"] + a["cout"] / VOT + a.get("penalite", 0)
            if G.has_edge(u, v) and G[u][v]["c"] <= a["c"]:
                return
            G.add_edge(u, v, **a)

        # marche
        for a, b, t, dk in self.marches:
            ajoute(f"P|{a}", f"P|{b}", mode="marche", ligne="", temps=t, temps_libre=t, cout=0, km=dk, de=a, vers=b)
        # routes : couches taxi et voiture
        for i, s in enumerate(self.seg):
            for L, prix, mode in (("T", self.taxi_km, "taxi"), ("V", self.voiture_km, "voiture")):
                ajoute(f"{L}|{s['de']}", f"{L}|{s['vers']}", mode=mode, ligne="", temps=float(t_route[i]),
                       temps_libre=s["t0"], cout=prix * s["km"], km=s["km"], route=[i], de=s["de"], vers=s["vers"])
        for x in self.d.noeuds["id"]:
            ajoute(f"P|{x}", f"T|{x}", mode="taxi", ligne="prise en charge", temps=ATTENTE_TAXI_MIN,
                   temps_libre=ATTENTE_TAXI_MIN, cout=self.taxi_pec, penalite=PENALITE_CORRESP, de=x, vers=x, montee=True)
            ajoute(f"T|{x}", f"P|{x}", mode="taxi", ligne="descente", temps=0, temps_libre=0, cout=0, de=x, vers=x)
            stade = match and x == self.stade
            ajoute(f"V|{x}", f"P|{x}", mode="voiture", ligne="stationnement",
                   temps=PARKING_STADE_MIN if stade else PARKING_MIN, temps_libre=PARKING_MIN,
                   cout=PARKING_STADE_MAD if stade else 0, de=x, vers=x)
        # lignes dépliées
        for r in self.rides:
            if r["navette"] and not match:
                continue
            t, tl, occ_max = 0.0, 0.0, 0.0
            for d, segs, cle in zip(r["durees"], r["routes"], r["tc"]):
                ratio = (t_route[segs].sum() / self.t0[segs].sum()) if segs else 1.0
                t += d * ratio
                tl += d
                occ_max = max(occ_max, float(occ[self.tc_index[cle]]))
            attente = r["freq"] / 2
            if occ_max > OCC_CHARGE:   # véhicule plein : on rate un ou plusieurs passages
                attente += r["freq"] * min(3.0, (occ_max - OCC_CHARGE) * 5)
            ajoute(f"P|{r['de']}", f"P|{r['vers']}", mode=r["mode"], ligne=r["ligne"], temps=t + attente,
                   temps_libre=tl + r["freq"] / 2, cout=r["cout"], penalite=PENALITE_CORRESP, occ=occ_max,
                   tc=r["tc"], route=sum(r["routes"], []), arrets=r["arrets"], de=r["de"], vers=r["vers"],
                   attente=attente)
        # liaisons interurbaines (hors région -> points d'entrée)
        for l in self.d.liaisons.itertuples():
            t = float(l.duree_min) + float(l.frequence_min) / 2
            for a, b in ((l.ville_id, l.gare_id), (l.gare_id, l.ville_id)):   # aller et retour
                ajoute(f"P|{a}", f"P|{b}", mode=l.mode, ligne=l.ligne, temps=t, temps_libre=t,
                       cout=float(l.cout_mad), penalite=PENALITE_CORRESP, interurbain=True, de=a, vers=b,
                       attente=float(l.frequence_min) / 2, vers_ville=(b == l.ville_id))
        return G

    def noeud_proche(self, lat, lon):
        ids = list(self.d.noeuds["id"])
        return min(ids, key=lambda i: km(lat, lon, *self.pos[i]))
