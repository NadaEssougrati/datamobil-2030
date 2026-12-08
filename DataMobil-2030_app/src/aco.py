"""
Colonie de fourmis (§7.3) — implémentation maison NumPy sur le graphe networkx.

    p_ij = tau_ij^alpha * eta_ij^beta / somme_l(tau_il^alpha * eta_il^beta),   eta_ij = 1 / C(i,j)
    tau_ij <- (1 - rho) * tau_ij + somme_k Q / L_k

Option `heuristique_destination` (activée par défaut) : eta_ij = 1 / (C(i,j) + h(j)) où h(j) est une
borne inférieure du coût restant (Dijkstra inverse sur le temps libre). Elle accélère la convergence
sans changer l'optimum ; on peut la couper pour coller exactement à la formule du cahier des charges.

Variante anti-surcharge : `repartition_aco` — chaque fourmi = un groupe d'usagers ; la charge
qu'elle ajoute renchérit les arêtes pour les fourmis suivantes.
"""
import numpy as np
import networkx as nx
from .config import ACO


class ColonieFourmis:
    def __init__(self, G, s, t, poids="c", heuristique_destination=True, graine=0, **params):
        self.p = {**ACO, **params}
        self.G, self.s, self.t = G, s, t
        self.noeuds = list(G.nodes)
        self.idx = {n: i for i, n in enumerate(self.noeuds)}
        self.voisins = [np.array([self.idx[v] for v in G.successors(n)], dtype=int) for n in self.noeuds]
        self.cout = [np.array([G[n][v][poids] for v in G.successors(n)], dtype=float) for n in self.noeuds]
        if heuristique_destination:
            dist = nx.single_source_dijkstra_path_length(G.reverse(copy=False), t, weight=poids)
            self.h = np.array([dist.get(n, np.inf) for n in self.noeuds])
        else:
            self.h = np.zeros(len(self.noeuds))
        self.tau = [np.ones(len(v)) for v in self.voisins]
        self.rng = np.random.default_rng(graine)
        self.meilleur, self.meilleur_cout, self.historique = None, np.inf, []

    def _fourmi(self):
        a, b = self.p["alpha"], self.p["beta"]
        i, cible = self.idx[self.s], self.idx[self.t]
        chemin, vus, total = [i], {i}, 0.0
        for _ in range(len(self.noeuds)):
            if i == cible:
                return chemin, total
            vois = self.voisins[i]
            ok = np.array([v not in vus and np.isfinite(self.h[v]) for v in vois], dtype=bool)
            if not ok.any():
                return None, np.inf
            eta = 1.0 / (self.cout[i] + self.h[vois] + 1e-6)
            w = np.where(ok, self.tau[i] ** a * eta ** b, 0.0)
            j = self.rng.choice(len(vois), p=w / w.sum())
            total += self.cout[i][j]
            i = int(vois[j])
            chemin.append(i)
            vus.add(i)
        return None, np.inf

    def resoudre(self):
        for _ in range(self.p["iterations"]):
            sols = [self._fourmi() for _ in range(self.p["fourmis"])]
            for k in range(len(self.tau)):
                self.tau[k] *= (1 - self.p["rho"])
            for chemin, L in sols:
                if chemin is None:
                    continue
                if L < self.meilleur_cout:
                    self.meilleur, self.meilleur_cout = chemin, L
                for u, v in zip(chemin, chemin[1:]):
                    j = int(np.where(self.voisins[u] == v)[0][0])
                    self.tau[u][j] += self.p["Q"] / L
            self.historique.append(self.meilleur_cout)
        if self.meilleur is None:
            return None, np.inf
        return [self.noeuds[i] for i in self.meilleur], self.meilleur_cout


def comparer_dijkstra(G, s, t, **params):
    """Validation (§7.3) : écart de coût ACO vs Dijkstra sur le même graphe."""
    p_d = nx.dijkstra_path(G, s, t, weight="c")
    c_d = nx.path_weight(G, p_d, weight="c")
    p_a, c_a = ColonieFourmis(G, s, t, **params).resoudre()
    return dict(cout_dijkstra=round(c_d, 2), cout_aco=round(c_a, 2),
                ecart_pct=round(100 * (c_a - c_d) / c_d, 2), meme_chemin=(p_a == p_d))
