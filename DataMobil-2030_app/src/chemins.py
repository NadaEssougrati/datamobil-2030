"""Recherche de chemins (§7.3) : Dijkstra (référence exacte) et Yen (k plus courts chemins)."""
from itertools import islice
import networkx as nx
from .config import SEUIL_MOYEN, SEUIL_CHARGE, OCC_MOYEN, OCC_CHARGE, NOMS_MODES

TOUS_TC = {"bus", "car", "train", "navette", "grand_taxi", "ferry"}


def modes_autorises(option, voiture=False):
    if option == "optimal":
        m = TOUS_TC | {"taxi", "marche"}
        return m | {"voiture"} if voiture else m
    if option == "transport_collectif":
        return TOUS_TC | {"marche"}
    if option in ("bus", "navette"):
        # moyen urbain ; on peut arriver en ville par un moyen interurbain collectif
        return {option, "marche", "car", "grand_taxi", "train", "ferry"}
    if option in ("car", "grand_taxi", "train", "ferry"):
        # moyen interurbain ; dernier kilomètre en bus, navette ou petit taxi
        return {option, "marche", "bus", "navette", "taxi"}
    return {option, "marche"}


def vue(G, modes, cible=None):
    """Sous-graphe limité aux modes autorisés (les liaisons interurbaines restent toujours possibles).
    On n'entre dans une ville hors région que si c'est la destination (pas de détour par Fès)."""
    def ok(u, v):
        e = G[u][v]
        if e.get("vers_ville") and v != cible:
            return False
        return e["mode"] in modes or e.get("interurbain", False)
    return nx.subgraph_view(G, filter_edge=ok)


def source_cible(G, origine, destination, option):
    s = f"V|{origine}" if option == "voiture" else f"P|{origine}"
    t = f"P|{destination}"
    return s, t


def dijkstra(G, s, t):
    try:
        return nx.dijkstra_path(G, s, t, weight="c")
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return None


def yen(G, s, t, k=3, max_essais=40):
    """k chemins distincts (au sens des moyens et lignes utilisés)."""
    out, vus = [], set()
    try:
        for p in islice(nx.shortest_simple_paths(G, s, t, weight="c"), max_essais):
            sig = tuple((G[u][v]["mode"], G[u][v]["ligne"]) for u, v in zip(p, p[1:])
                        if G[u][v]["mode"] != "marche" and G[u][v]["ligne"] not in ("descente",))
            sig_route = tuple(p) if all(m in ("taxi", "voiture") for m, _ in sig) else None
            cle = sig_route or sig
            if cle in vus:
                continue
            vus.add(cle)
            out.append(p)
            if len(out) == k:
                break
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        pass
    return out


def cout_chemin(G, p):
    return sum(G[u][v]["c"] for u, v in zip(p, p[1:]))


def classe_ic(ic):
    return "chargé" if ic >= SEUIL_CHARGE else ("moyen" if ic >= SEUIL_MOYEN else "fluide")


def classe_occ(o):
    return "chargé" if o > OCC_CHARGE else ("moyen" if o >= OCC_MOYEN else "fluide")


ORDRE = {"fluide": 0, "moyen": 1, "chargé": 2}


def evaluer(G, p, reseau, nom_lieu=lambda x: x):
    """Transforme une liste de nœuds en itinéraire lisible : segments, durée, coût, Ic, retard, tracé."""
    segs = []
    for u, v in zip(p, p[1:]):
        e = G[u][v]
        if e["ligne"] == "descente":
            continue
        mode = e["mode"]
        cle = mode if mode in ("taxi", "voiture", "marche") else (mode, e["ligne"])
        arrets = e.get("arrets") or [e["de"], e["vers"]]
        if segs and segs[-1]["_cle"] == cle:
            s = segs[-1]
            s["vers"] = e["vers"]
            s["arrets"] += arrets[1:]
        else:
            s = dict(_cle=cle, mode=mode, ligne=e["ligne"] if e["ligne"] not in ("prise en charge", "stationnement") else "",
                     de=e["de"], vers=e["vers"], arrets=list(arrets), temps=0.0, temps_libre=0.0, cout=0.0,
                     attente=0.0, occ=0.0, route_t=0.0, route_t0=0.0)
            segs.append(s)
        s["temps"] += e["temps"]
        s["temps_libre"] += e["temps_libre"]
        s["cout"] += e["cout"]
        s["attente"] += e.get("attente", 0.0)
        s["occ"] = max(s["occ"], e.get("occ", 0.0))
    for s in segs:   # course minimum du petit taxi (tarifs.csv)
        if s["mode"] == "taxi":
            s["cout"] = max(s["cout"], getattr(reseau, "taxi_min", 0))
    temps = sum(s["temps"] for s in segs)
    libre = sum(s["temps_libre"] for s in segs)
    cout = sum(s["cout"] for s in segs)
    occ = max([s["occ"] for s in segs] + [0])
    ic = temps / libre if libre > 0 else 1.0
    classe = max(classe_ic(ic), classe_occ(occ), key=lambda c: ORDRE[c])
    trace = []
    for s in segs:
        for a in s["arrets"]:
            if a in reseau.pos and (not trace or trace[-1]["id"] != a):
                trace.append(dict(id=a, lat=reseau.pos[a][0], lon=reseau.pos[a][1]))
    sortie = []
    for s in segs:
        s.pop("_cle")
        s["nom_de"], s["nom_vers"] = nom_lieu(s["de"]), nom_lieu(s["vers"])
        s["nom_mode"] = NOMS_MODES.get(s["mode"], s["mode"])
        s["arrets"] = [nom_lieu(a) for a in s["arrets"]]
        for k in ("temps", "temps_libre", "cout", "attente"):
            s[k] = round(s[k], 1)
        s["occ"] = round(s["occ"], 2)
        s.pop("route_t"), s.pop("route_t0")
        sortie.append(s)
    modes = [s["mode"] for s in sortie if s["mode"] != "marche"]
    return dict(duree_min=round(temps, 1), duree_libre_min=round(libre, 1), retard_min=round(temps - libre, 1),
                cout_mad=round(cout, 1), indice_charge=round(ic, 2), occupation_max=round(occ, 2), classe=classe,
                modes=modes or ["marche"], segments=sortie, trace=trace, cout_generalise=round(cout_chemin(G, p), 1))
