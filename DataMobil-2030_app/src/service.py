"""
Logique métier appelée par l'API (une fonction par endpoint).
Toutes les durées viennent de graphes précalculés par créneau => réponse < 2 s (NF-01).
"""
import hashlib, json, math, pickle, time
from collections import defaultdict
import numpy as np
import networkx as nx

from .config import (DATA, N_CRENEAUX, PAS_MIN, LAMBDA, LAMBDA_HABITANT, POIDS_LOGEMENT, OCCUPATION_NORMALE, NOMS_MODES,
                     MODES_AFFICHES, SEUIL_CHARGE, PART_ENTREES, heure_vers_minutes, minutes_vers_creneau,
                     minutes_vers_heure, creneau_vers_heure, H_DEBUT, SORTIE_DEBUT_MIN, VITESSE_MARCHE_KMH,
                     DETOUR_MARCHE)
from .donnees import charger, km
from .reseau import Reseau
from .simulation import Simulation, filtrer
from .chemins import modes_autorises, vue, source_cible, dijkstra, yen, evaluer, classe_ic, classe_occ
from .aco import ColonieFourmis

SOURCES = {
    "reseau": "OSM + relevés équipe (données de départ estimées, déc. 2026)",
    "trafic_normal": "profil type calé sur Google Routes API si disponible",
    "trafic_match": "SIMULATION (affectation incrémentale) — pas une prédiction",
    "prix": "annonces Booking.com (médianes des 30 derniers jours, relevé de l'équipe) ou estimation provisoire",
    "population": "HCP RGPH 2024",
}


def _empreinte():
    h = hashlib.md5()
    for f in sorted(DATA.glob("*.csv")) + sorted(DATA.glob("*.json")):
        h.update(f.name.encode()); h.update(f.read_bytes())
    return h.hexdigest()[:12]


class Service:
    def __init__(self, utiliser_cache=True):
        t0 = time.time()
        self.d = charger()
        self.r = Reseau(self.d)
        cache = DATA / "cache" / f"simulation_{_empreinte()}.pkl"
        if utiliser_cache and cache.exists():
            self.sim = Simulation.__new__(Simulation)
            self.sim.r, self.sim.d, self.sim._cache = self.r, self.d, {}
            self.sim.jours, self.sim.calage_google = pickle.load(open(cache, "rb"))
        else:
            self.sim = Simulation(self.r, self.d)
            try:
                cache.parent.mkdir(exist_ok=True)
                for f in cache.parent.glob("simulation_*.pkl"):
                    f.unlink()
                pickle.dump((self.sim.jours, self.sim.calage_google), open(cache, "wb"))
            except OSError:      # disque en lecture seule (Vercel) : on continue sans cache
                pass
        self.compteur_logement = defaultdict(float)   # visiteurs déjà orientés par l'appli (θ augmente)
        self.temps_demarrage = round(time.time() - t0, 1)

    # ------------------------------------------------------------ utilitaires
    def jour(self, date):
        s = self.d.scenario_du_jour(date) if date else None
        return (s["id"] if s else "normal"), s

    def _lieu(self, lieu):
        """Retourne (id_noeud, nom, minutes_de_marche_avant) ; une adresse est rattachée au nœud le plus proche."""
        l = self.d.resoudre(lieu)
        if l["id"] is not None:
            return l["id"], l["nom"], 0.0
        n = self.r.noeud_proche(l["lat"], l["lon"])
        dk = km(l["lat"], l["lon"], *self.r.pos[n]) * DETOUR_MARCHE
        return n, l["nom"], dk / VITESSE_MARCHE_KMH * 60

    def _chemin(self, jour, k, o, dst, option, voiture=True):
        G = self.sim.graphe(jour, k)
        if option == "voiture" and f"V|{o}" not in G:
            return None, G
        s, t = source_cible(G, o, dst, option)
        p = dijkstra(vue(G, modes_autorises(option, voiture), t), s, t)
        return p, G

    def _option(self, jour, o, dst, option, arrivee_min, avant=0.0, voiture=True):
        """Calcule une option en recalant le créneau de départ (2 itérations)."""
        dep = arrivee_min - 60
        res = None
        for _ in range(3):
            k = minutes_vers_creneau(dep)
            p, G = self._chemin(jour, k, o, dst, option, voiture)
            if p is None:
                return None
            res = evaluer(G, p, self.r, self.d.nom)
            res["_chemin"], res["_k"] = p, k
            dep = arrivee_min - res["duree_min"] - avant
        res["duree_min"] = round(res["duree_min"] + avant, 1)
        res["heure_depart"] = minutes_vers_heure(dep)
        res["creneau"] = creneau_vers_heure(res["_k"])
        return res

    @staticmethod
    def _propre(o):
        return {k: v for k, v in o.items() if not k.startswith("_")} if o else o

    # ------------------------------------------------------------ GET /zones
    def zones(self, date=None):
        jour, s = self.jour(date)
        theta = self._tension(jour, s, "stade_tanger")
        prix = self.d.prix_zone.set_index("id_zone")
        feats = []
        for z in self.d.zones.itertuples():
            pz = prix.loc[z.id_zone] if z.id_zone in prix.index else None
            feats.append(dict(type="Feature", geometry=dict(type="Point", coordinates=[z.lon, z.lat]),
                              properties=dict(id=z.id_zone, nom=z.nom, province=z.province,
                                              population_2024=int(z.population_2024),
                                              prix_median_nuit=None if pz is None else float(pz.prix_median_nuit),
                                              nb_annonces=None if pz is None else int(pz.nb_annonces),
                                              prix_niveau=self._niveau_prix(pz),
                                              tension=round(theta[z.id_zone], 2),
                                              niveau_tension=self._niveau(theta[z.id_zone]))))
        return dict(type="FeatureCollection", features=feats, sources=SOURCES)

    # ------------------------------------------------------------ logement (§7.6)
    @staticmethod
    def _niveau_prix(pz):
        """'ville' si la zone n'a pas assez d'annonces géolocalisées et reprend la médiane de sa ville."""
        return "ville" if pz is not None and "médiane ville" in str(pz.source) else "zone"

    @staticmethod
    def _niveau(th):
        return "fort" if th >= 0.8 else ("moyen" if th >= 0.5 else "faible")

    def _temps_zones(self, jour, k, dst):
        """Coût généralisé et durée de chaque zone vers la destination, par famille de moyens."""
        G = self.sim.graphe(jour, k)
        out = {}
        for fam, modes in (("transport_collectif", modes_autorises("transport_collectif") | {"navette"}),
                           ("taxi", {"taxi", "marche"}), ("voiture", {"voiture", "marche"}),
                           ("optimal", modes_autorises("optimal"))):
            H = filtrer(G, modes).reverse(copy=False)
            if f"P|{dst}" not in H:
                out[fam] = ({}, {})
                continue
            c = nx.single_source_dijkstra_path_length(H, f"P|{dst}", weight="c")
            t = nx.single_source_dijkstra_path_length(H, f"P|{dst}", weight="temps")
            out[fam] = (c, t)
        return out

    def _tension(self, jour, s, dst, temps=None):
        """θ(z) = (occupation de base + visiteurs du match + visiteurs déjà orientés) / capacité, borné à 1."""
        z = self.d.zones.set_index("id_zone")
        cap = z["capacite_hebergement"].astype(float)
        theta = {i: OCCUPATION_NORMALE for i in z.index}
        if s is not None:
            visiteurs = 0.5 * s["affluence"]          # hypothèse : la moitié des spectateurs dorment dans la région
            t = temps or {i: 60 for i in z.index}
            w = {i: cap[i] * math.exp(-t.get(i, 300) / 60) for i in z.index}   # on loge plutôt près du stade
            tot = sum(w.values())
            for i in z.index:
                theta[i] += visiteurs * w[i] / tot / cap[i]
        for i in z.index:
            theta[i] = min(1.0, theta[i] + self.compteur_logement[i] / cap[i])
        return theta

    def visiteur_logements(self, destination, date=None, heure_arrivee="18:30", budget_nuit=600,
                           poids=None, personnes=1, nuits=1, enregistrer=True):
        w = {**POIDS_LOGEMENT, **(poids or {})}
        jour, s = self.jour(date)
        dst, nom_dst, _ = self._lieu(destination)
        k = minutes_vers_creneau(heure_vers_minutes(heure_arrivee) - 60)
        tz = self._temps_zones(jour, k, dst)
        t_opt = {zid: tz["optimal"][1].get(f"P|{zid}", np.inf) for zid in self.d.zones["id_zone"]}
        theta = self._tension(jour, s, dst, t_opt)
        prix = self.d.prix_zone.set_index("id_zone")
        c_opt = {zid: tz["optimal"][0].get(f"P|{zid}", np.inf) for zid in self.d.zones["id_zone"]}
        tmax = max(v for v in c_opt.values() if np.isfinite(v)) or 1
        res = []
        for z in self.d.zones.itertuples():
            P = float(prix.at[z.id_zone, "prix_median_nuit"]) if z.id_zone in prix.index else np.nan
            T = c_opt[z.id_zone]
            th = theta[z.id_zone]
            dans_budget = bool(P == P and P <= budget_nuit and np.isfinite(T))
            score = (w["prix"] * (1 - P / budget_nuit) + w["temps"] * (1 - T / tmax) + w["tension"] * (1 - th)) if dans_budget else None
            score_sans_tension = (w["prix"] * (1 - P / budget_nuit) + w["temps"] * (1 - T / tmax)) if dans_budget else None
            temps_modes = {fam: (round(tz[fam][1][f"{'V' if fam == 'voiture' else 'P'}|{z.id_zone}"])
                                 if f"{'V' if fam == 'voiture' else 'P'}|{z.id_zone}" in tz[fam][1] else None)
                           for fam in ("transport_collectif", "taxi", "voiture")}
            res.append(dict(id=z.id_zone, nom=z.nom, province=z.province, lat=z.lat, lon=z.lon,
                            prix_median_nuit=None if P != P else P,
                            prix_sejour=None if P != P else round(P * nuits * math.ceil(personnes / 2)),
                            nb_annonces=int(prix.at[z.id_zone, "nb_annonces"]) if z.id_zone in prix.index else 0,
                            prix_niveau=self._niveau_prix(prix.loc[z.id_zone] if z.id_zone in prix.index else None),
                            temps_min=temps_modes, tension=round(th, 2), niveau_tension=self._niveau(th),
                            dans_budget=dans_budget, score=None if score is None else round(score, 3),
                            _s0=score_sans_tension))
        res.sort(key=lambda r: (r["score"] is None, -(r["score"] or 0)))
        alerte = None
        candidats = [r for r in res if r["dans_budget"]]
        if candidats:
            naive = max(candidats, key=lambda r: r["_s0"])
            if naive["niveau_tension"] == "fort":
                voisine = next((r for r in candidats if r["niveau_tension"] != "fort"), None)
                if voisine:
                    alerte = dict(zone_saturee=naive["nom"], proposition=voisine["nom"],
                                  message=f"{naive['nom']} est déjà très demandée : {voisine['nom']} est la meilleure zone voisine "
                                          f"({voisine['temps_min']['transport_collectif']} min en transport collectif).")
            if enregistrer:
                self.compteur_logement[candidats[0]["id"]] += personnes
        for r in res:
            r.pop("_s0")
        return dict(destination=nom_dst, jour=jour, simulation=jour != "normal", zones=res, alerte=alerte,
                    poids=w, budget_nuit=budget_nuit, sources=SOURCES,
                    message=None if candidats else "Aucune zone dans ce budget : augmentez le budget ou réduisez la durée.")

    # ------------------------------------------------------------ transport visiteur (§8.3)
    def visiteur_transport(self, origine, destination, date=None, heure_arrivee="18:30",
                           budget_transport=50, voiture=False, personnes=1, aco=True):
        jour, s = self.jour(date)
        o, nom_o, avant = self._lieu(origine)
        dst, nom_dst, _ = self._lieu(destination)
        A = heure_vers_minutes(heure_arrivee)
        options = []
        for opt in MODES_AFFICHES:
            if opt == "voiture" and not voiture:
                continue
            r = self._option(jour, o, dst, opt, A, avant, voiture)
            if r is None:
                options.append(dict(mode=opt, nom=NOMS_MODES[opt], statut="indisponible",
                                    raison=self._raison_absent(opt, o, dst, jour)))
                continue
            r.update(mode=opt, nom=NOMS_MODES[opt])
            # une option « bus » qui n'utilise aucun bus n'est pas une vraie option bus
            if opt not in ("marche",) and opt not in r["modes"]:
                options.append(dict(mode=opt, nom=NOMS_MODES[opt], statut="indisponible",
                                    raison=self._raison_absent(opt, o, dst, jour)))
                continue
            options.append(self._statut(r, budget_transport))
        # itinéraire optimal multimodal + alternatives Yen
        k = minutes_vers_creneau(A - 60)
        best = self._option(jour, o, dst, "optimal", A, avant, voiture)
        candidats = [x for x in options if x["statut"] != "indisponible"]
        if best:
            best.update(mode="optimal", nom=NOMS_MODES["optimal"])
            candidats.append(self._statut(best, budget_transport))
        cle = lambda x: x["cout_generalise"] + (40 if x["classe"] == "chargé" else 0) + (1e6 if x["statut"] == "hors_budget" else 0)
        candidats.sort(key=cle)
        recommande = candidats[0] if candidats else None
        alternatives = self._alternatives(jour, o, dst, A, avant, recommande, candidats, budget_transport, voiture)
        horaire = self._meilleur_depart(jour, o, dst, A, avant, recommande, voiture) if recommande else None
        validation = None
        if aco and recommande:
            G = self.sim.graphe(jour, recommande["_k"])
            src, tgt = recommande["_chemin"][0], recommande["_chemin"][-1]
            Gv = nx.DiGraph(vue(G, modes_autorises(recommande["mode"], voiture), tgt))
            pa, ca = ColonieFourmis(Gv, src, tgt, fourmis=20, iterations=25).resoudre()
            cd = nx.path_weight(Gv, recommande["_chemin"], weight="c")
            validation = dict(cout_dijkstra=round(cd, 1), cout_aco=round(ca, 1), ecart_pct=round(100 * (ca - cd) / cd, 2))
        retour = self._retour(jour, s, o, dst, voiture) if s and dst == self.r.stade else None
        return dict(origine=nom_o, destination=nom_dst, jour=jour, simulation=jour != "normal",
                    heure_arrivee=heure_arrivee, budget_transport=budget_transport,
                    recommande=self._propre(recommande), options=[self._propre(x) for x in options],
                    alternatives=alternatives, meilleur_horaire=horaire, validation_aco=validation,
                    retour=retour, sources=SOURCES)

    def _statut(self, r, budget):
        if r["cout_mad"] > budget:
            r["statut"] = "hors_budget"
        elif r["classe"] == "chargé":
            r["statut"] = "chargé"
        else:
            r["statut"] = "ok"
        return r

    def _raison_absent(self, opt, o, dst, jour):
        if opt == "train":
            return "Pas de train vers cette destination dans la région (seule la gare Tanger Ville est desservie)."
        if opt == "navette":
            return "Navettes uniquement les jours de match, depuis les pôles de Tanger." if jour == "normal" else \
                "Pas de navette depuis ce point : rejoindre une gare ou la fan zone de Tanger."
        if opt == "voiture":
            return "Trajet en voiture non calculé depuis l'extérieur de la région."
        return f"Pas de {NOMS_MODES.get(opt, opt).lower()} entre ces deux points."

    def _alternatives(self, jour, o, dst, A, avant, reco, candidats, budget, voiture):
        """Moteur d'alternatives (§7.7) : au moins deux propositions classées."""
        alts = []
        if reco is None:
            return alts
        G = self.sim.graphe(jour, reco["_k"])
        s, t = reco["_chemin"][0], reco["_chemin"][-1]
        # 1) autres itinéraires (Yen, k = 3)
        for p in yen(vue(G, modes_autorises("optimal", voiture), t), s, t, k=3)[1:]:
            e = evaluer(G, p, self.r, self.d.nom)
            e["heure_depart"] = minutes_vers_heure(A - e["duree_min"] - avant)
            e = self._statut(e, budget)
            if e["statut"] != "hors_budget":
                titre = " + ".join(g["ligne"] or g["nom_mode"] for g in e["segments"] if g["mode"] != "marche")
                alts.append(dict(type="autre_itineraire", titre=f"Autre itinéraire : {titre}", **e))
        # 2) autres moyens acceptables, classés
        for c in candidats[1:]:
            if c["statut"] == "ok" and c["mode"] != "optimal":
                alts.append(dict(type="autre_moyen", titre=f"{c['nom']}", **self._propre(c)))
        # 3) moins cher si hors budget
        if reco["statut"] == "hors_budget":
            for c in sorted([c for c in candidats if c["cout_mad"] <= budget], key=lambda c: c["duree_min"]):
                alts.append(dict(type="moins_cher", titre=f"Moins cher : {c['nom']}", **self._propre(c)))
        # 4) décalage horaire minimal si l'option est chargée
        if reco["classe"] == "chargé":
            for d in range(30, 181, 30):
                r = self._option(jour, o, dst, reco["mode"], A - d, avant, voiture)
                if r and r["classe"] != "chargé":
                    r = self._statut(r, budget)
                    alts.append(dict(type="decalage", titre=f"Arriver {d} min plus tôt", decalage_min=-d, **self._propre(r)))
                    break
        # 5) au moins deux alternatives : compléter avec les options restantes, même chargées
        for c in candidats[1:]:
            if c["statut"] in ("chargé", "hors_budget"):
                alts.append(dict(type="dernier_recours", titre=f"{c['nom']} ({c['statut'].replace('_', ' ')})", **self._propre(c)))
        sig = lambda x: tuple((g["mode"], g["ligne"]) for g in x["segments"] if g["mode"] != "marche")
        vus, out = {(sig(reco), 0)}, []
        for a in alts:
            cle = (sig(a), a.get("decalage_min", 0))
            if cle in vus:
                continue
            vus.add(cle)
            out.append(a)
        out.sort(key=lambda a: (a["classe"] == "chargé" or a.get("statut") == "hors_budget", a.get("cout_generalise", 0)))
        return out[:4]

    def _duree_depart(self, jour, o, dst, option, depart_min, voiture=True):
        p, G = self._chemin(jour, minutes_vers_creneau(depart_min), o, dst, option, voiture)
        return None if p is None else evaluer(G, p, self.r, self.d.nom)["duree_min"]

    def _meilleur_depart(self, jour, o, dst, A, avant, reco, voiture):
        """h** = argmin t(h) + λ·(attente à l'arrivée) parmi les départs qui arrivent à l'heure."""
        option = reco["mode"]
        libre = reco["duree_libre_min"] + avant
        naif = A - libre                      # départ « sans tenir compte du trafic »
        t_naif = (self._duree_depart(jour, o, dst, option, naif, voiture) or libre) + avant
        best = None
        for h in range(int(A - 240), int(A), 15):
            if h < H_DEBUT:
                continue
            t = self._duree_depart(jour, o, dst, option, h, voiture)
            if t is None or h + t + avant > A:
                continue
            crit = t + avant + LAMBDA * (A - (h + t + avant))
            if best is None or crit < best[0]:
                best = (crit, h, t + avant)
        if best is None:
            return None
        _, h, t = best
        return dict(heure_depart=minutes_vers_heure(h), duree_min=round(t, 1),
                    heure_arrivee_prevue=minutes_vers_heure(h + t),
                    gain_min=round(max(0.0, t_naif - t), 1),
                    depart_naif=minutes_vers_heure(naif), duree_naive_min=round(t_naif, 1))

    def _retour(self, jour, s, o, dst, voiture):
        """Retour après le match (V-26) : comparer quitter le stade tout de suite ou attendre."""
        H = heure_vers_minutes(s["heure_coup_envoi"]) + SORTIE_DEBUT_MIN
        out = []
        for attente in (10, 40, 70, 100):
            p, G = self._chemin(jour, minutes_vers_creneau(H + attente), dst, o, "optimal", voiture)
            if p:
                e = evaluer(G, p, self.r, self.d.nom)
                out.append(dict(depart=minutes_vers_heure(H + attente), duree_min=e["duree_min"], classe=e["classe"],
                                modes=e["modes"]))
        if not out:
            return None
        best = min(out, key=lambda x: x["duree_min"] + LAMBDA * (heure_vers_minutes(x["depart"]) - H))
        return dict(options=out, conseil=f"Quitter le stade vers {best['depart']} ({best['duree_min']:.0f} min de trajet).")

    # ------------------------------------------------------------ habitant (§4)
    def habitant_creneaux(self, origine, destination, date=None, fenetre_debut="07:00", fenetre_fin="09:00",
                          heure_souhaitee=None, mode="voiture", scenario=None):
        jour, s = self.jour(date)
        if s is None:
            s = next((x for x in self.d.scenarios if x["id"] == scenario), None) or (self.d.scenarios[0] if self.d.scenarios else None)
        jour_match = s["id"] if s else "normal"
        o, nom_o, avant = self._lieu(origine)
        dst, nom_dst, _ = self._lieu(destination)
        option = mode if mode in MODES_AFFICHES else "optimal"
        courbe = []
        for k in range(N_CRENEAUX):
            h = H_DEBUT + k * PAS_MIN
            tn = self._duree_depart("normal", o, dst, option, h)
            tm = self._duree_depart(jour_match, o, dst, option, h)
            courbe.append(dict(creneau=creneau_vers_heure(k), normal=None if tn is None else round(tn + avant, 1),
                               match=None if tm is None else round(tm + avant, 1)))
        cle_jour = "match" if jour != "normal" else "normal"
        f1, f2 = heure_vers_minutes(fenetre_debut), heure_vers_minutes(fenetre_fin)
        h_star = heure_vers_minutes(heure_souhaitee) if heure_souhaitee else f1
        cands = [(c[cle_jour] + LAMBDA_HABITANT * abs(heure_vers_minutes(c["creneau"]) - h_star), c) for c in courbe
                 if c[cle_jour] is not None and f1 <= heure_vers_minutes(c["creneau"]) <= f2]
        meilleur = min(cands, key=lambda x: x[0])[1] if cands else None
        ref = next((c for c in courbe if c["creneau"] == creneau_vers_heure(minutes_vers_creneau(h_star))), None)
        gain = round(ref[cle_jour] - meilleur[cle_jour], 1) if (meilleur and ref and ref[cle_jour]) else 0
        # alternatives au créneau souhaité
        jour_calc = jour if jour != "normal" else jour_match
        k = minutes_vers_creneau(h_star)
        alts = []
        for opt in MODES_AFFICHES:
            if opt == option:
                continue
            p, G = self._chemin(jour_calc, k, o, dst, opt)
            if p:
                e = evaluer(G, p, self.r, self.d.nom)
                if opt == "marche" or opt in e["modes"]:
                    alts.append(dict(type="autre_moyen", titre=NOMS_MODES[opt], mode=opt, duree_min=e["duree_min"],
                                     cout_mad=e["cout_mad"], classe=e["classe"], modes=e["modes"]))
        G = self.sim.graphe(jour_calc, k)
        if option in ("voiture", "taxi"):
            sct = source_cible(G, o, dst, option)
            for p in yen(vue(G, modes_autorises(option), sct[1]), *sct, k=3)[1:]:
                e = evaluer(G, p, self.r, self.d.nom)
                alts.append(dict(type="autre_itineraire", titre="Autre itinéraire routier : via " +
                                 ", ".join(self.d.nom(x["id"]) for x in e["trace"][1:-1][:3]), mode=option, duree_min=e["duree_min"],
                                 cout_mad=e["cout_mad"], classe=e["classe"], modes=e["modes"],
                                 trace=e["trace"]))
        if jour_calc != "normal":
            alts.append(dict(type="teletravail", titre="Télétravail ou décalage de la journée",
                             detail="Les jours de match, éviter 2 h avant le coup d'envoi et 1 h après la fin."))
        alts.sort(key=lambda a: a.get("duree_min", 1e9))
        p, G = self._chemin(jour_calc, k, o, dst, option)
        itin = evaluer(G, p, self.r, self.d.nom) if p else None
        return dict(origine=nom_o, destination=nom_dst, mode=option, jour=jour, scenario_compare=s,
                    courbe=courbe, meilleur_creneau=meilleur, heure_souhaitee=minutes_vers_heure(h_star),
                    gain_min=gain, alternatives=alts[:5], itineraire=itin,
                    axes_a_eviter=self.axes_a_eviter(jour_calc, k), simulation=True, sources=SOURCES)

    # ------------------------------------------------------------ charge (§H-06, H-07)
    def axes_a_eviter(self, jour, k, n=8):
        ic, occ = self.sim.indices(jour, k)
        out = []
        for i in np.argsort(-ic)[:n]:
            if ic[i] >= SEUIL_CHARGE:
                sg = self.r.seg[i]
                out.append(dict(de=self.d.nom(sg["de"]), vers=self.d.nom(sg["vers"]), indice_charge=round(float(ic[i]), 2)))
        for j in np.argsort(-occ)[:n]:
            if occ[j] > 0.9:
                ligne, a, b = self.r.tc_cles[j].split("|")
                out.append(dict(de=self.d.nom(a), vers=self.d.nom(b), ligne=ligne, occupation=round(float(occ[j]), 2)))
        return out

    def charge(self, date=None, creneau="18:00", jour=None):
        if jour is None:
            jour, _ = self.jour(date)
        k = minutes_vers_creneau(heure_vers_minutes(creneau))
        ic, occ = self.sim.indices(jour, k)
        feats = []
        for i, sg in enumerate(self.r.seg):
            a, b = self.r.pos[sg["de"]], self.r.pos[sg["vers"]]
            feats.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[[a[1], a[0]], [b[1], b[0]]]),
                              properties=dict(type="route", de=sg["de"], vers=sg["vers"], indice_charge=round(float(ic[i]), 2),
                                              classe=classe_ic(ic[i]))))
        for j, cle in enumerate(self.r.tc_cles):
            ligne, a_, b_ = cle.split("|")
            if jour == "normal" and ligne.lower().startswith("navette"):
                continue
            a, b = self.r.pos[a_], self.r.pos[b_]
            feats.append(dict(type="Feature", geometry=dict(type="LineString", coordinates=[[a[1], a[0]], [b[1], b[0]]]),
                              properties=dict(type="ligne", ligne=ligne, de=a_, vers=b_, occupation=round(float(occ[j]), 2),
                                              classe=classe_occ(occ[j]))))
        return dict(type="FeatureCollection", features=feats, jour=jour, creneau=creneau_vers_heure(k),
                    simulation=jour != "normal", axes_a_eviter=self.axes_a_eviter(jour, k), sources=SOURCES)

    # ------------------------------------------------------------ calendrier (§H-02)
    def scenarios(self):
        out = []
        for s in self.d.scenarios:
            H = heure_vers_minutes(s["heure_coup_envoi"])
            out.append(dict(**s, evenements=[
                dict(heure=minutes_vers_heure(H - 360), titre="Ouverture de la fan zone (hypothèse)"),
                dict(heure=minutes_vers_heure(H - 300), titre="Pic d'arrivées aéroport et port Tanger Med (hypothèse)"),
                dict(heure=minutes_vers_heure(H - 180), titre="Début des arrivées au Grand Stade"),
                dict(heure=s["heure_coup_envoi"], titre="Coup d'envoi"),
                dict(heure=minutes_vers_heure(H + SORTIE_DEBUT_MIN), titre="Sortie du stade (pic retour)")]))
        return dict(scenarios=out, avertissement="Calendrier hypothétique : à remplacer par le calendrier officiel FIFA.")

    def lieux(self, q=None):
        if q:
            return self.d.chercher(q, n=8)
        return self.d.lieux()

    def etat(self):
        return dict(noeuds=len(self.d.noeuds), troncons=self.r.n_seg, lignes=len(set(r["ligne"] for r in self.r.rides)),
                    scenarios=len(self.d.scenarios), calage_google=self.sim.calage_google,
                    avertissements=self.d.avertissements, demarrage_s=self.temps_demarrage)


    # ------------------------------------------------------------ annonces d'une zone (lien vers Booking, pas de photo copiée)
    def annonces(self, zone, type_logement=None, limite=20):
        """Annonces d'une zone : type, prix par nuit et lien vers l'annonce d'origine.
        On ne garde ni photo ni nom : l'utilisateur voit les photos sur le site source."""
        import pandas as pd
        f = DATA / "annonces.csv"
        if not f.exists():
            return dict(zone=zone, total=0, annonces=[])
        a = pd.read_csv(f)
        a = a[(a["id_zone"] == zone) & a["prix_nuit_mad"].notna()]
        a = a[a["url"].astype(str).str.startswith("https://www.booking.com/")]
        types = sorted(a["type_logement"].dropna().unique().tolist())
        if type_logement:
            a = a[a["type_logement"] == type_logement]
        a = a.sort_values("prix_nuit_mad")
        lignes = [dict(type_logement=r.type_logement, prix_nuit_mad=int(r.prix_nuit_mad), url=r.url,
                       date_collecte=r.date_collecte) for r in a.head(int(limite)).itertuples()]
        return dict(zone=zone, total=int(len(a)), types=types, annonces=lignes,
                    source="Booking.com, relevé de l'équipe (prix par nuit, sans photo ni donnée personnelle)")

    def zones_polygones(self):
        """Polygones des 13 zones (data/zones_tta.geojson) pour la carte."""
        f = DATA / "zones_tta.geojson"
        return json.load(open(f, encoding="utf-8")) if f.exists() else dict(type="FeatureCollection", features=[])

def nettoyer(x):
    """Convertit les types NumPy en types Python (pour le JSON de l'API)."""
    if isinstance(x, dict):
        return {k: nettoyer(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [nettoyer(v) for v in x]
    if isinstance(x, np.generic):
        x = x.item()
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x
