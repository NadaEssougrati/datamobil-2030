"""
Charge du réseau par créneau (§7.1, §7.4, §7.8).

- Jour normal : trafic de fond = profil horaire type (pointes 8 h, 13 h, 18 h 30) × v/c de pointe
  par type d'axe. Si data/duree_google.csv existe (script 05), le v/c est recalé sur Google :
  Ic = t_trafic / t_libre  =>  v/c = ((Ic - 1) / 0,15)^(1/4).
- Jour de match : fond + spectateurs affectés par paquets de 10 % (affectation incrémentale) :
  après chaque paquet, la charge renchérit les arêtes et le paquet suivant est orienté ailleurs.
  Le résultat est une SIMULATION, jamais une prédiction.
"""
import math
import numpy as np
import networkx as nx
from .config import (N_CRENEAUX, H_DEBUT, PAS_MIN, VC_POINTE, OCC_FOND_POINTE, BPR_ALPHA, BPR_BETA,
                     ARRIVEE_CENTRE_MIN, ARRIVEE_ECART_MIN, ARRIVEE_FENETRE_MIN, SORTIE_DEBUT_MIN,
                     SORTIE_DUREE_MIN, PART_HEBERGEMENT, PART_ENTREES, N_PAQUETS, OCCUPATION_VOITURE,
                     OCCUPATION_TAXI, heure_vers_minutes, minutes_vers_creneau, creneau_vers_heure)
from .chemins import TOUS_TC

GROUPES = {
    # groupe : (part dans la catégorie du scénario, couche de départ, modes autorisés)
    "transport_collectif": [(1.0, "P", TOUS_TC | {"marche"})],
    "navette": [(1.0, "P", {"navette", "bus", "car", "grand_taxi", "train", "ferry", "marche"})],
    "voiture_taxi": [(0.7, "V", {"voiture", "marche"}), (0.3, "P", {"taxi", "marche"})],
}


def profil(minutes):
    """Intensité du trafic de fond entre 0 et 1 selon l'heure (profil type d'une ville marocaine)."""
    g = lambda c, a, s: a * math.exp(-((minutes - c) / s) ** 2 / 2)
    return min(1.0, 0.25 + g(8 * 60, 0.75, 50) + g(13 * 60, 0.45, 60) + g(18.5 * 60, 0.75, 70))


def filtrer(G, modes):
    H = nx.DiGraph()
    H.add_edges_from((u, v, e) for u, v, e in G.edges(data=True)
                     if (e["mode"] in modes or e.get("interurbain")) and not e.get("vers_ville"))
    return H


class Simulation:
    def __init__(self, reseau, donnees):
        self.r = reseau
        self.d = donnees
        self.jours = {"normal": self._fond()}
        self.stats = {}
        for s in donnees.scenarios:
            self.jours[s["id"]] = self.simuler_match(s)
        self._cache = {}

    # ------------------------------------------------------------ trafic de fond
    def _fond(self):
        r = self.r
        vc = np.array([VC_POINTE.get(s["type"], 0.6) for s in r.seg])
        calage = {}
        g = self.d.duree_google
        if len(g):
            g = g[g.get("jour_type", "normal") == "normal"] if "jour_type" in g else g
            for row in g.itertuples():
                i = r.seg_id.get((row.de, row.vers))
                if i is None or row.duree_libre_s <= 0:
                    continue
                ic = max(1.0, row.duree_trafic_s / row.duree_libre_s)
                calage[(i, minutes_vers_creneau(heure_vers_minutes(row.creneau)))] = ((ic - 1) / BPR_ALPHA) ** (1 / BPR_BETA)
        nav = np.array([0.0 if k.lower().startswith("navette") else 1.0 for k in r.tc_cles]) if r.tc_cles else np.zeros(0)
        jours = []
        for k in range(N_CRENEAUX):
            p = profil(H_DEBUT + k * PAS_MIN + PAS_MIN / 2)
            v = vc * p * r.cap
            for (i, kk), vci in calage.items():
                if kk == k:
                    v[i] = vci * r.cap[i]
            tc = OCC_FOND_POINTE * p * r.tc_cap * nav
            jours.append(dict(route=v, tc=tc))
        self.calage_google = len(calage)
        return jours

    # ------------------------------------------------------------ jour de match
    def demande(self, s):
        """Spectateurs par origine (zone ou point d'entrée)."""
        z = self.d.zones
        heb = z["capacite_hebergement"] / z["capacite_hebergement"].sum()
        pop = z["population_2024"] / z["population_2024"].sum()
        reste = 1 - sum(PART_ENTREES.values())
        poids = {zid: reste * (PART_HEBERGEMENT * h + (1 - PART_HEBERGEMENT) * p)
                 for zid, h, p in zip(z["id_zone"], heb, pop)}
        poids.update(PART_ENTREES)
        return {o: w * s["affluence"] for o, w in poids.items() if o in self.r.pos}

    def simuler_match(self, s, n_paquets=N_PAQUETS, methode="incrementale"):
        r = self.r
        H = heure_vers_minutes(s["heure_coup_envoi"])
        base = self._fond()
        charges = [dict(route=c["route"].copy(), tc=c["tc"].copy()) for c in base]
        # répartition des arrivées (loi normale tronquée) et des sorties (uniforme) par tranche de 30 min
        bornes = list(range(H - ARRIVEE_FENETRE_MIN, H, PAS_MIN))
        dens = [math.exp(-((b + PAS_MIN / 2 - (H + ARRIVEE_CENTRE_MIN)) / ARRIVEE_ECART_MIN) ** 2 / 2) for b in bornes]
        arrivees = [(b + PAS_MIN / 2, w / sum(dens)) for b, w in zip(bornes, dens)]
        n_sorties = max(1, SORTIE_DUREE_MIN // PAS_MIN)
        sorties = [(H + SORTIE_DEBUT_MIN + i * PAS_MIN + PAS_MIN / 2, 1 / n_sorties) for i in range(n_sorties)]
        dem = self.demande(s)
        flux = []   # (origine, destination, heure de référence, sens, couche, modes, personnes)
        for o, n in dem.items():
            for cat, part in s["parts_modales"].items():
                for sous_part, couche, modes in GROUPES[cat]:
                    for h, w in arrivees:
                        flux.append((o, r.stade, h, "aller", couche, frozenset(modes), n * part * sous_part * w))
                    for h, w in sorties:
                        couche_r = couche
                        flux.append((r.stade, o, h, "retour", couche_r, frozenset(modes), n * part * sous_part * w))
        # durée libre estimée de chaque flux (pour situer le départ des arrivées)
        G0 = r.graphe(match=True)
        t_libre = {}
        for modes in {f[5] for f in flux}:
            Hm = filtrer(G0, modes)
            cible = f"P|{r.stade}"
            if cible in Hm:
                dist = nx.single_source_dijkstra_path_length(Hm.reverse(copy=False), cible, weight="temps")
                for n_, t in dist.items():
                    t_libre[(modes, n_)] = t
        paquets = [1.0 / n_paquets] * n_paquets if methode == "incrementale" else [1.0]
        for frac in paquets:
            cache = {}
            ajouts = []
            for o, dst, h, sens, couche, modes, n in flux:
                src = f"{couche}|{o}"
                if sens == "aller":
                    t_est = t_libre.get((modes, src), 60)
                    depart = h - t_est
                else:
                    depart = h
                k = minutes_vers_creneau(depart)
                if (k, modes) not in cache:
                    G = r.graphe(charges[k]["route"], charges[k]["tc"], match=True)
                    cache[(k, modes)] = filtrer(G, modes)
                Gm = cache[(k, modes)]
                # aller : zone -> stade ; retour : stade -> zone (en voiture : départ du parking V|stade)
                s_, t_ = f"{couche}|{o}", f"P|{dst}"
                try:
                    p = nx.dijkstra_path(Gm, s_, t_, weight="c")
                except (nx.NetworkXNoPath, nx.NodeNotFound):
                    continue
                ajouts.append((Gm, p, depart, n * frac))
            for Gm, p, depart, n in ajouts:
                self._charger(charges, Gm, p, depart, n)
        return charges

    def _charger(self, charges, G, p, depart, personnes):
        """Ajoute un groupe d'usagers sur les arêtes du chemin, au créneau où il passe."""
        t = depart
        debit = personnes * 60 / PAS_MIN     # personnes par heure
        for u, v in zip(p, p[1:]):
            e = G[u][v]
            k = minutes_vers_creneau(t)
            if e["mode"] in ("taxi", "voiture") and e.get("route"):
                occ = OCCUPATION_TAXI if e["mode"] == "taxi" else OCCUPATION_VOITURE
                for i in e["route"]:
                    charges[k]["route"][i] += debit / occ
            for cle in e.get("tc", []) or []:
                charges[k]["tc"][self.r.tc_index[cle]] += debit
            t += e["temps"]

    # ------------------------------------------------------------ accès
    def graphe(self, jour, k):
        cle = (jour, k)
        if cle not in self._cache:
            c = self.jours[jour][k]
            self._cache[cle] = self.r.graphe(c["route"], c["tc"], match=(jour != "normal"))
        return self._cache[cle]

    def indices(self, jour, k):
        """Ic par tronçon routier et taux d'occupation par segment de ligne au créneau k."""
        c = self.jours[jour][k]
        ic = 1 + BPR_ALPHA * (c["route"] / self.r.cap) ** BPR_BETA
        occ = c["tc"] / np.maximum(self.r.tc_cap, 1)
        return ic, occ
