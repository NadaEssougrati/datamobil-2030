"""
05 — Capacité d'hébergement (lits) par zone.

Méthode (à recopier dans le rapport) :
  1. Total connu : 37 000 lits classés dans la région (CRI Tanger-Tétouan-Al Hoceïma, interview FNH),
     dont 4 022 lits pour la province d'Al Hoceïma (HCP, « La région en chiffres », 2024).
  2. Le reste (32 978 lits) est réparti entre les villes selon leur NOMBRE TOTAL d'établissements sur Booking
     (le chiffre « X établissements trouvés » en haut de la recherche) : plus une ville a d'offre, plus elle a de lits.
  3. Dans une ville, les lits sont répartis entre ses zones au prorata de la population 2024 (HCP).
Résultat : colonne capacite_hebergement de data/zones.csv (+ data/capacite_villes.csv pour le rapport).

    python pipeline/05_capacite_hebergement.py            # lit Booking (7 pages, ~1 min) puis calcule
    python pipeline/05_capacite_hebergement.py --offre "Tanger=1200,Tétouan=350,Martil=300,M'diq=250,Fnideq=150,Assilah=400,Al Hoceïma=200"
        # si Booking bloque le robot : nombres lus à la main en haut de chaque recherche Booking
"""
import argparse, asyncio, re, sys
from datetime import date, timedelta
from pathlib import Path
import pandas as pd

DATA = Path(__file__).resolve().parents[1] / "data"
LITS_REGION, LITS_AL_HOCEIMA = 37000, 4022
VILLES = {"Tanger, Maroc": "Tanger", "Tétouan, Maroc": "Tétouan", "Martil, Maroc": "Martil", "M'diq, Maroc": "M'diq",
          "Fnideq, Maroc": "Fnideq", "Asilah, Maroc": "Assilah", "Al Hoceima, Maroc": "Al Hoceïma"}
VILLE_DE_ZONE = {"tanger_medina": "Tanger", "charf_souani": "Tanger", "charf_mghogha": "Tanger",
                 "bni_makada": "Tanger", "gueznaya": "Tanger", "ksar_sghir": "Tanger", "assilah": "Assilah",
                 "fnideq": "Fnideq", "mdiq": "M'diq", "martil": "Martil", "tetouan": "Tétouan",
                 "al_hoceima": "Al Hoceïma", "imzouren": "Al Hoceïma"}


async def compter_booking():
    from playwright.async_api import async_playwright
    arrivee = date.today() + timedelta(days=30)
    out = {}
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        page = await (await nav.new_context(locale="fr-FR")).new_page()
        for recherche, ville in VILLES.items():
            url = (f"https://www.booking.com/searchresults.fr.html?ss={recherche}&checkin={arrivee}"
                   f"&checkout={arrivee + timedelta(days=1)}&group_adults=2&no_rooms=1")
            out[ville], titre = None, ""
            for essai in range(3):                 # Booking est parfois lent : 3 essais par ville
                try:
                    # on n'attend pas la fin du chargement complet (images, pubs) : le titre suffit
                    await page.goto(url, timeout=90000, wait_until="domcontentloaded")
                    # le titre affiche d'abord « 0 établissement » : on attend que les annonces soient chargées
                    await page.wait_for_selector('[data-testid="property-card"]', timeout=60000)
                    await asyncio.sleep(3)
                    titre = await page.locator("h1").first.inner_text(timeout=30000)
                    nombre = re.search(r"([\d\s  .]+)\s*établissement", titre)
                    if nombre and int(re.sub(r"[^\d]", "", nombre.group(1)) or 0) > 0:
                        out[ville] = int(re.sub(r"[^\d]", "", nombre.group(1)))
                        break
                except Exception as e:
                    print(f"  {ville} : essai {essai + 1} échoué ({type(e).__name__}), on réessaie")
                await asyncio.sleep(5)
            print(f"{ville} : {titre.strip()}  ->  {out[ville]}")
            await asyncio.sleep(3)
        await nav.close()
    return out


def depuis_annonces():
    a = pd.read_csv(DATA / "annonces.csv")
    if "type_logement" in a:
        a = a[a["type_logement"] != "villa"]
    return a.groupby("ville").size().to_dict()


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--sans-booking", action="store_true")
    arg.add_argument("--offre", help='nombres relevés à la main sur Booking, ex. "Tanger=1200,Tétouan=350,..."')
    args = arg.parse_args()
    sans = args.sans_booking
    if args.offre:
        offre = {k.strip(): int(v) for k, v in (x.split("=") for x in args.offre.split(","))}
        manque = set(VILLES.values()) - set(offre)
        if manque:
            sys.exit(f"Il manque : {manque}")
    else:
        offre = depuis_annonces() if sans else asyncio.run(compter_booking())
    if any(not v for v in offre.values()):
        sys.exit("Nombre d'établissements non trouvé pour une ville : relancer, ou utiliser --sans-booking")
    source_offre = "annonces collectées" if sans else f"nombre d'établissements Booking ({date.today():%d/%m/%Y})"
    hors = {v: n for v, n in offre.items() if v != "Al Hoceïma"}
    lits_ville = {v: (LITS_REGION - LITS_AL_HOCEIMA) * n / sum(hors.values()) for v, n in hors.items()}
    lits_ville["Al Hoceïma"] = LITS_AL_HOCEIMA

    z = pd.read_csv(DATA / "zones.csv", dtype={"code_hcp": str})
    z["ville_tmp"] = z["id_zone"].map(VILLE_DE_ZONE)
    pop_ville = z.groupby("ville_tmp")["population_2024"].sum()
    z["capacite_hebergement"] = [int(round(lits_ville[r.ville_tmp] * r.population_2024 / pop_ville[r.ville_tmp], -1))
                                 for r in z.itertuples()]
    z["source_hebergement"] = (f"estimation : {LITS_REGION} lits classés région (CRI) dont {LITS_AL_HOCEIMA} Al Hoceïma (HCP 2024), "
                               f"répartis selon {source_offre} puis population 2024")
    z.drop(columns="ville_tmp").to_csv(DATA / "zones.csv", index=False)

    pz = pd.read_csv(DATA / "prix_zone.csv")      # la même capacité est copiée dans prix_zone.csv
    pz["capacite_estimee"] = pz["id_zone"].map(dict(zip(z["id_zone"], z["capacite_hebergement"])))
    pz.to_csv(DATA / "prix_zone.csv", index=False)

    pd.DataFrame([dict(ville=v, offre=offre.get(v), lits=round(l)) for v, l in lits_ville.items()]).to_csv(
        DATA / "capacite_villes.csv", index=False)
    print(z[["id_zone", "population_2024", "capacite_hebergement"]].to_string())
    print("Total :", z["capacite_hebergement"].sum(), "lits")
