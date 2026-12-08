"""Tests du moteur :  python -m pytest -q"""
import sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import networkx as nx
import pytest
from src.service import Service
from src.aco import comparer_dijkstra
from src.chemins import vue, modes_autorises
from src.affectation import experience


@pytest.fixture(scope="module")
def S():
    return Service()


def test_aco_retrouve_dijkstra(S):
    G = nx.DiGraph(vue(S.r.graphe(match=True), modes_autorises("optimal"), "P|stade_tanger"))
    r = comparer_dijkstra(G, "P|tetouan", "P|stade_tanger")
    assert r["ecart_pct"] < 2


def test_anti_surcharge_baisse_la_charge_max(S):
    res = experience(S.r, S.sim, "S1")
    assert res["incrementale"]["vc_max"] <= res["tout_ou_rien"]["vc_max"]


def test_visiteur_trois_ecrans(S):
    L = S.visiteur_logements("stade_tanger", "2030-06-14", "18:30", 600)
    zone = next(z for z in L["zones"] if z["dans_budget"])
    t0 = time.time()
    T = S.visiteur_transport(zone["id"], "stade_tanger", "2030-06-14", "18:30", 60)
    assert time.time() - t0 < 2                      # NF-01
    assert T["recommande"] is not None
    for o in T["options"]:
        if o["statut"] != "indisponible":
            for champ in ("duree_min", "cout_mad", "indice_charge", "retard_min"):
                assert champ in o
    assert len(T["alternatives"]) >= 2               # V-25


def test_habitant_courbe_et_meilleur_creneau(S):
    H = S.habitant_creneaux("bni_makada", "aeroport_tanger", "2030-06-14", "17:00", "21:00", "18:30", "voiture")
    assert len(H["courbe"]) == 36
    assert H["meilleur_creneau"] is not None
    assert H["gain_min"] >= 0


def test_recherche_tolere_les_fautes(S):
    assert "tetouan" in S.lieux("tetwan")[0]["id"]
    assert S.lieux("grand stad tanjer")[0]["id"] == "stade_tanger"
