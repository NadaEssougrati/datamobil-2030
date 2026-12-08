"""
Expériences à présenter au jury (à copier dans le rapport) :
  1. ACO vs Dijkstra sur graphe NON chargé : écart de coût < 2 % (critère de validation §12).
     Deux variantes : AVEC l'heuristique (guidée par le coût restant exact de Dijkstra : confirmation, pas test
     indépendant) et SANS heuristique (formule du cahier des charges seule : seule vraie validation indépendante).
  2. Anti-surcharge : v/c max « tout le monde au plus court chemin » vs affectation incrémentale vs ACO
Lancer :  python experiences/validation.py
"""
import sys, time, json
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import networkx as nx
from src.service import Service, nettoyer
from src.aco import comparer_dijkstra
from src.chemins import vue, modes_autorises
from src.affectation import experience

S = Service()
G = S.r.graphe(match=True)          # graphe sans charge
print("1) ACO vs Dijkstra (graphe non chargé)")
couples = [("tetouan", "stade_tanger"), ("assilah", "stade_tanger"), ("fnideq", "gare_tanger_ville"),
           ("tanger_medina", "aeroport_tanger"), ("martil", "stade_tanger"), ("al_hoceima", "stade_tanger"),
           ("ksar_sghir", "medina_tanger"), ("gueznaya", "fan_zone_tanger")]
def banc(titre, **params):
    print(titre)
    lignes = []
    for o, d in couples:
        Gv = nx.DiGraph(vue(G, modes_autorises("optimal"), f"P|{d}"))
        t = time.time()
        r = comparer_dijkstra(Gv, f"P|{o}", f"P|{d}", **params)
        r.update(origine=o, destination=d, secondes=round(time.time() - t, 2))
        lignes.append(r)
        print(f"   {o:>15} -> {d:<18} Dijkstra {r['cout_dijkstra']:7.1f}  ACO {r['cout_aco']:7.1f}  écart {r['ecart_pct']:5.2f} %  ({r['secondes']} s)")
    print("   => critère < 2 % :", "VALIDÉ" if all(r["ecart_pct"] < 2 for r in lignes) else "NON VALIDÉ")
    return lignes


lignes = banc("   a) AVEC heuristique destination (défaut du moteur)")
lignes_sans = banc("   b) SANS heuristique (formule du cahier des charges, 50 fourmis, 300 itérations)",
                   heuristique_destination=False, iterations=300)
print("\n2) Anti-surcharge (flux voiture vers le Grand Stade, heure de pointe des arrivées, scénario S1)")
res = experience(S.r, S.sim, "S1")
for m, r in res.items():
    print(f"   {m:>13} : v/c max {r['vc_max']:.2f} (Ic {r['ic_max']:.2f}) sur {r['axe_plus_charge']} ; "
          f"baisse v/c max {r['baisse_vc_max_pct']} % ; temps total {r['temps_total_vehicules_h']} véh.h (baisse {r['baisse_temps_total_pct']} %)")
json.dump(nettoyer(dict(aco_vs_dijkstra=lignes, aco_vs_dijkstra_sans_heuristique=lignes_sans, anti_surcharge=res)), open(Path(__file__).parent / "resultats.json", "w"),
          ensure_ascii=False, indent=2)
print("\nRésultats écrits dans experiences/resultats.json")
