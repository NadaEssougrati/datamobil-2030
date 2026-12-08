"""Lecture et contrôle des fichiers de data/ + recherche de lieux (tolère les fautes de frappe)."""
import json, math, unicodedata, difflib
from dataclasses import dataclass, field
import pandas as pd
from .config import DATA


def km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def normaliser(txt: str) -> str:
    txt = unicodedata.normalize("NFKD", str(txt)).encode("ascii", "ignore").decode().lower()
    for c in "'-_()":
        txt = txt.replace(c, " ")
    return " ".join(txt.split())


def _lire(nom, obligatoire=True):
    chemin = DATA / nom
    if not chemin.exists():
        if obligatoire:
            raise FileNotFoundError(f"{chemin} manquant : vérifier que le dossier data/ du dépôt est complet")
        return pd.DataFrame()
    return pd.read_csv(chemin, encoding="utf-8")


@dataclass
class Donnees:
    zones: pd.DataFrame
    destinations: pd.DataFrame
    noeuds: pd.DataFrame
    aretes: pd.DataFrame
    villes: pd.DataFrame
    liaisons: pd.DataFrame
    tarifs: pd.DataFrame
    prix_zone: pd.DataFrame
    scenarios: list
    duree_google: pd.DataFrame
    avertissements: list = field(default_factory=list)

    # --------------------------------------------------------------- lieux
    def lieux(self):
        """Tous les lieux sélectionnables : id, nom, type, lat, lon."""
        out = []
        for _, n in self.noeuds.iterrows():
            out.append(dict(id=n["id"], nom=n["nom"], type=n["type"], lat=float(n["lat"]), lon=float(n["lon"])))
        for _, v in self.villes.iterrows():
            out.append(dict(id=v["ville_id"], nom=v["nom"], type="ville", lat=float(v["lat"]), lon=float(v["lon"])))
        return out

    def chercher(self, requete: str, n=6):
        """Recherche approximative : 'tanjer', 'tetwan', 'stad ibn batuta' fonctionnent."""
        q = normaliser(requete)
        if not q:
            return []
        scores = []
        for l in self.lieux():
            nom = normaliser(l["nom"]) + " " + normaliser(l["id"])
            s = difflib.SequenceMatcher(None, q, normaliser(l["nom"])).ratio()
            if q in nom:
                s += 1
            for mot in q.split():
                meilleur = max((difflib.SequenceMatcher(None, mot, m).ratio() for m in nom.split()), default=0)
                s += 0.5 * meilleur
            scores.append((s, l))
        scores.sort(key=lambda x: -x[0])
        return [dict(l, score=round(s, 2)) for s, l in scores[:n]]

    def resoudre(self, lieu):
        """Accepte un id, un nom approximatif ou {'lat':..,'lon':..}. Retourne un dict lieu."""
        if isinstance(lieu, dict) and "lat" in lieu:
            return dict(id=None, nom=lieu.get("nom", "Position"), type="point", lat=float(lieu["lat"]), lon=float(lieu["lon"]))
        ids = {l["id"]: l for l in self.lieux()}
        if lieu in ids:
            return ids[lieu]
        res = self.chercher(str(lieu), n=1)
        if not res:
            raise ValueError(f"Lieu inconnu : {lieu}")
        return res[0]

    def nom(self, id_):
        for l in self.lieux():
            if l["id"] == id_:
                return l["nom"]
        return id_

    def scenario_du_jour(self, date: str):
        for s in self.scenarios:
            if s["date"] == date:
                return s
        return None


def charger() -> Donnees:
    zones = _lire("zones.csv")
    dest = _lire("destinations.csv")
    noeuds = _lire("noeuds.csv")
    aretes = _lire("aretes.csv")
    villes = _lire("villes_maroc.csv", False)
    liaisons = _lire("liaisons_interurbaines.csv", False)
    tarifs = _lire("tarifs.csv")
    prix = _lire("prix_zone.csv")
    google = _lire("duree_google.csv", False)
    scen = json.load(open(DATA / "scenarios.json", encoding="utf-8")) if (DATA / "scenarios.json").exists() else []

    av = []
    # les centroïdes de zones et destinations doivent exister comme nœuds
    ids = set(noeuds["id"])
    for _, z in zones.iterrows():
        if z["id_zone"] not in ids:
            noeuds = pd.concat([noeuds, pd.DataFrame([dict(id=z["id_zone"], nom=z["nom"], type="centroide", lat=z["lat"], lon=z["lon"])])])
    for _, d in dest.iterrows():
        if d["id"] not in set(noeuds["id"]):
            noeuds = pd.concat([noeuds, pd.DataFrame([dict(id=d["id"], nom=d["nom"], type=d["type"], lat=d["lat"], lon=d["lon"])])])
    noeuds = noeuds.drop_duplicates("id").reset_index(drop=True)
    ids = set(noeuds["id"])
    inconnus = set(aretes["de"]).union(aretes["vers"]) - ids
    if inconnus:
        av.append(f"Arêtes ignorées (nœuds absents de noeuds.csv) : {sorted(inconnus)[:10]}")
        aretes = aretes[aretes["de"].isin(ids) & aretes["vers"].isin(ids)]
    aretes = aretes.copy()
    aretes["mode"] = aretes["mode"].str.strip().str.lower().replace({"voiture": "route", "taxi": "route", "petit_taxi": "route"})
    aretes["ligne"] = aretes["ligne"].fillna("").astype(str)
    if "distance_km" not in aretes:
        aretes["distance_km"] = float("nan")
    pos = noeuds.set_index("id")[["lat", "lon"]]
    manq = aretes["distance_km"].isna()
    aretes.loc[manq, "distance_km"] = [
        1.3 * km(pos.at[a, "lat"], pos.at[a, "lon"], pos.at[b, "lat"], pos.at[b, "lon"])
        for a, b in zip(aretes.loc[manq, "de"], aretes.loc[manq, "vers"])]
    if (prix["nb_annonces"].fillna(0) == 0).all():
        av.append("Prix logement : estimations provisoires (pas encore d'annonces scrapées).")
    return Donnees(zones, dest, noeuds, aretes, villes, liaisons, tarifs, prix, scen, google, av)
