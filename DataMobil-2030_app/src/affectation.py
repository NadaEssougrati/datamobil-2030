"""
Répartition des usagers (§7.4) et preuve de l'anti-surcharge.

Trois méthodes sur les mêmes flux voiture vers le stade :
  - tout_ou_rien  : tout le monde prend le plus court chemin à vide (ce que ferait Google Maps pour chacun)
  - incrementale  : paquets de 10 %, la charge renchérit les arêtes (BPR) avant le paquet suivant
  - aco           : chaque paquet est routé par la colonie de fourmis sur le graphe chargé
Indicateurs : v/c maximal (axe le plus chargé) et temps total passé par les véhicules.
Limites à citer : le flux est celui d'UNE heure de pointe (part PART_FLUX_VOITURE_POINTE, hypothèse) ;
la méthode réduit surtout le PIC de surcharge ; le temps total des véhicules varie très peu.
"""
import numpy as np
import networkx as nx
from .aco import ColonieFourmis
from .simulation import filtrer
from .config import OCCUPATION_VOITURE, PART_FLUX_VOITURE_POINTE


def affecter(reseau, flux, v_fond, methode="incrementale", n_paquets=10, params_aco=None):
    """flux : liste (origine, destination, personnes_par_heure). Retourne v (véh/h) par tronçon."""
    v = v_fond.copy()
    paquets = [1.0] if methode == "tout_ou_rien" else [1.0 / n_paquets] * n_paquets
    G_vide = filtrer(reseau.graphe(v_fond), {"voiture", "marche"})
    for frac in paquets:
        G = G_vide if methode == "tout_ou_rien" else filtrer(reseau.graphe(v), {"voiture", "marche"})
        ajouts = []
        for o, d, n in flux:
            s, t = f"V|{o}", f"P|{d}"
            if methode == "aco":
                p, _ = ColonieFourmis(G, s, t, **(params_aco or dict(fourmis=15, iterations=15))).resoudre()
            else:
                p = nx.dijkstra_path(G, s, t, weight="c")
            if p:
                ajouts.append((G, p, n * frac / OCCUPATION_VOITURE))
        for G_, p, veh in ajouts:
            for a, b in zip(p, p[1:]):
                for i in G_[a][b].get("route", []):
                    v[i] += veh
    return v


def indicateurs(reseau, v, flux):
    vc = v / reseau.cap
    t = reseau.temps_routes(v)
    i = int(np.argmax(vc))
    return dict(vc_max=round(float(vc.max()), 2), axe_plus_charge=f"{reseau.seg[i]['de']} -> {reseau.seg[i]['vers']}",
                ic_max=round(float(t[i] / reseau.t0[i]), 2),
                temps_total_vehicules_h=round(float((v * t).sum() / 60), 1))


def experience(reseau, sim, scenario_id="S1", creneau=None, personnes_par_heure=None):
    """Compare les 3 méthodes au créneau de pointe d'arrivée du scénario."""
    from .config import heure_vers_minutes, minutes_vers_creneau
    s = next(x for x in sim.d.scenarios if x["id"] == scenario_id)
    k = creneau if creneau is not None else minutes_vers_creneau(heure_vers_minutes(s["heure_coup_envoi"]) - 90)
    v_fond = sim.jours["normal"][k]["route"]
    dem = sim.demande(s)
    part_voiture = s["parts_modales"]["voiture_taxi"] * 0.7
    origines = [o for o in dem if f"V|{o}" in reseau.graphe() and o != reseau.stade]
    flux = [(o, reseau.stade, (personnes_par_heure or 1.0) * dem[o] * part_voiture * PART_FLUX_VOITURE_POINTE) for o in origines]
    res = {}
    for m in ("tout_ou_rien", "incrementale", "aco"):
        v = affecter(reseau, flux, v_fond, m)
        res[m] = indicateurs(reseau, v, flux)
    base = res["tout_ou_rien"]["vc_max"]
    base_t = res["tout_ou_rien"]["temps_total_vehicules_h"]
    for m in res:
        res[m]["baisse_vc_max_pct"] = round(100 * (base - res[m]["vc_max"]) / base, 1)
        res[m]["baisse_temps_total_pct"] = round(100 * (base_t - res[m]["temps_total_vehicules_h"]) / base_t, 2)
    return res
