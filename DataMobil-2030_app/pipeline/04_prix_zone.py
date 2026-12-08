"""
04 — Annonces -> prix_zone.csv (médiane du prix par nuit, par zone).

- Ne garde que les annonces des JOURS_RECENTS derniers jours : les prix suivent les nouvelles annonces.
- Prix par nuit : annonce à la nuit (Booking) ; sinon loyer mensuel / 30 × COEF_COURT_SEJOUR.
- Zone sans assez d'annonces : médiane de sa ville (ex. annonces « Tanger » sans coordonnées),
  sinon l'ancienne valeur est gardée.
    python pipeline/04_prix_zone.py
"""
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
COEF_COURT_SEJOUR = 2.2
MIN_ANNONCES = 5
JOURS_RECENTS = 30
PRIX_MAX_NUIT = 5000            # au-delà : grandes villas pour groupes, hors sujet pour un visiteur
TYPES_EXCLUS_MEDIANE = {"villa"}  # gardées dans prix_par_type.csv, mais pas dans le prix de la zone
VILLE_DE_ZONE = {"tanger_medina": "Tanger", "charf_souani": "Tanger", "charf_mghogha": "Tanger",
                 "bni_makada": "Tanger", "gueznaya": "Tanger", "assilah": "Assilah", "ksar_sghir": "Tanger",
                 "fnideq": "Fnideq", "mdiq": "M'diq", "martil": "Martil", "tetouan": "Tétouan",
                 "al_hoceima": "Al Hoceïma", "imzouren": "Al Hoceïma"}

a = pd.read_csv(DATA / "annonces.csv")
a["date_collecte"] = pd.to_datetime(a["date_collecte"], errors="coerce")
a = a[a["date_collecte"] >= pd.Timestamp(date.today() - timedelta(days=JOURS_RECENTS))]
a["prix_nuit"] = pd.to_numeric(a["prix_nuit_mad"], errors="coerce").fillna(
    pd.to_numeric(a["prix_mois_mad"], errors="coerce") / 30 * COEF_COURT_SEJOUR)
a = a[(a["prix_nuit"] > 80) & (a["prix_nuit"] <= PRIX_MAX_NUIT)]
a = a.sort_values("date_collecte").drop_duplicates("id", keep="last")      # une annonce = une fois
toutes = a.copy()
if "type_logement" in a:
    a = a[~a["type_logement"].isin(TYPES_EXCLUS_MEDIANE)]

par_zone = a.dropna(subset=["id_zone"]).groupby("id_zone")["prix_nuit"].agg(["median", "size"])
par_ville = a.groupby("ville")["prix_nuit"].agg(["median", "size"])
z = pd.read_csv(DATA / "zones.csv")
ancien = pd.read_csv(DATA / "prix_zone.csv").set_index("id_zone")
lignes = []
for r in z.itertuples():
    ville = VILLE_DE_ZONE.get(r.id_zone)
    if r.id_zone in par_zone.index and par_zone.at[r.id_zone, "size"] >= MIN_ANNONCES:
        med, n, src = par_zone.at[r.id_zone, "median"], par_zone.at[r.id_zone, "size"], "annonces de la zone"
    elif ville in par_ville.index and par_ville.at[ville, "size"] >= MIN_ANNONCES:
        med, n, src = par_ville.at[ville, "median"], par_ville.at[ville, "size"], f"annonces de {ville} (médiane ville)"
    else:
        o = ancien.loc[r.id_zone]
        lignes.append(dict(id_zone=r.id_zone, prix_median_nuit=o.prix_median_nuit, prix_median_mois=o.prix_median_mois,
                           nb_annonces=0, capacite_estimee=r.capacite_hebergement, source=o.source, date=o.date))
        continue
    lignes.append(dict(id_zone=r.id_zone, prix_median_nuit=round(med), prix_median_mois="", nb_annonces=int(n),
                       capacite_estimee=r.capacite_hebergement,
                       source=f"Booking.com, {src}, {JOURS_RECENTS} derniers jours",
                       date=date.today().isoformat()))
out = pd.DataFrame(lignes)
a_types = toutes
if "type_logement" in a_types:   # médiane par type (hôtel vs location) : utile pour le rapport et pour filtrer dans l'appli
    a_types["type_logement"] = a_types["type_logement"].fillna("location_longue")
    par_type = a_types.groupby(["ville", "type_logement"])["prix_nuit"].agg(prix_median_nuit="median", nb_annonces="size").round()
    par_type.reset_index().to_csv(DATA / "prix_par_type.csv", index=False)
    print(par_type.to_string())
out.to_csv(DATA / "prix_zone.csv", index=False)
print(out[["id_zone", "prix_median_nuit", "nb_annonces", "source"]].to_string())
