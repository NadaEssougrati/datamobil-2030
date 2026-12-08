"""
03b — Prix par nuit sur Booking.com, région Tanger-Tétouan-Al Hoceïma.

À relancer régulièrement (à la main ou chaque jour avec GitHub Actions) : chaque passage AJOUTE les
nouvelles annonces à data/annonces.csv (sans doublon le même jour), puis 04_prix_zone.py recalcule les médianes.

Installation (une fois) :
    pip install playwright pandas
    playwright install chromium
Lancer :
    python pipeline/03b_scraping_booking.py                    # tous les types, 1 nuit dans 30 jours, 2 pages
    python pipeline/03b_scraping_booking.py --types appartement,maison_vacances,villa   # seulement les locations
    python pipeline/03b_scraping_booking.py --pages 3 --coords  # + coordonnées exactes (plus lent)
    python pipeline/04_prix_zone.py

Règles (cahier des charges NF-06 / NF-07) :
- on ne garde QUE : prix par nuit, ville, zone, coordonnées, date ; aucun nom de personne, aucun avis ;
- 2 à 4 s entre deux pages, petit volume (quelques centaines d'annonces), usage d'étude ;
- seules les MÉDIANES par zone sont affichées dans l'application.
Booking change ses pages : si 0 annonce est trouvée, ouvrir la page dans Chrome (clic droit > Inspecter)
et adapter les sélecteurs SEL ci-dessous.
"""
import argparse, asyncio, json, random, re
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from playwright.async_api import async_playwright

DATA = Path(__file__).resolve().parents[1] / "data"
VILLES = {          # texte de recherche Booking -> ville (et zone par défaut hors Tanger)
    "Tanger, Maroc": ("Tanger", None),
    "Tétouan, Maroc": ("Tétouan", "tetouan"),
    "Martil, Maroc": ("Martil", "martil"),
    "M'diq, Maroc": ("M'diq", "mdiq"),
    "Fnideq, Maroc": ("Fnideq", "fnideq"),
    "Asilah, Maroc": ("Assilah", "assilah"),
    "Al Hoceima, Maroc": ("Al Hoceïma", "al_hoceima"),
}
# Types de logement Booking (filtre « nflt=ht_id=... ») : on cherche CHAQUE type séparément.
# Si un code ne filtre plus rien, vérifier dans l'URL après avoir coché le type sur Booking.
TYPES = {
    "appartement": "ht_id%3D201",
    "maison_vacances": "ht_id%3D220",
    "villa": "ht_id%3D213",
    "maison_hotes": "ht_id%3D216",
    "riad_chambre_hotes": "ht_id%3D208",
    "hotel": "ht_id%3D204",
}
SEL = {
    "carte": '[data-testid="property-card"]',
    "prix": '[data-testid="price-and-discounted-price"]',
    "lien": 'a[data-testid="title-link"]',
    "adresse": '[data-testid="address"]',
}
COLONNES = ["id", "source", "type_logement", "url", "prix_nuit_mad", "prix_mois_mad", "surface_m2", "ville",
            "lat", "lon", "id_zone", "date_collecte", "date_sejour"]


# ------------------------------------------------------------------ zone d'une annonce (point dans polygone)
ZONES = json.load(open(DATA / "zones_tta.geojson", encoding="utf-8"))["features"]


def _dans_anneau(x, y, r):
    dedans = False
    for i in range(len(r)):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % len(r)]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            dedans = not dedans
    return dedans


def zone_du_point(lat, lon):
    for f in ZONES:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for p in polys:
            if _dans_anneau(lon, lat, p[0]) and not any(_dans_anneau(lon, lat, h) for h in p[1:]):
                return f["properties"]["id_zone"]
    return None


def nombre(txt):
    chiffres = re.sub(r"[^\d]", "", txt or "")
    return float(chiffres) if chiffres else None


# ------------------------------------------------------------------ scraping
async def coords_annonce(page, url):
    """Coordonnées exactes : attribut data-atlas-latlng de la page de l'établissement."""
    try:
        await page.goto(url, timeout=45000)
        el = page.locator("[data-atlas-latlng]").first
        latlng = await el.get_attribute("data-atlas-latlng", timeout=5000)
        lat, lon = map(float, latlng.split(","))
        return lat, lon
    except Exception:
        return None, None
    finally:
        await asyncio.sleep(random.uniform(2, 4))


async def scraper(pages_par_ville, nuits, dans_jours, avec_coords, types):
    arrivee = date.today() + timedelta(days=dans_jours)
    depart = arrivee + timedelta(days=nuits)
    lignes = []
    async with async_playwright() as p:
        nav = await p.chromium.launch(headless=True)
        ctx = await nav.new_context(locale="fr-FR", viewport={"width": 1366, "height": 900},
                                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                               "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")
        page = await ctx.new_page()
        page2 = await ctx.new_page() if avec_coords else None
        for recherche, (ville, zone_defaut) in VILLES.items():
          for type_logement in types:
            filtre = TYPES[type_logement]
            for n in range(pages_par_ville):
                url = ("https://www.booking.com/searchresults.fr.html?"
                       f"ss={recherche}&checkin={arrivee}&checkout={depart}&nflt={filtre}"
                       f"&group_adults=2&no_rooms=1&group_children=0&selected_currency=MAD&offset={25 * n}")
                await page.goto(url, timeout=60000)
                await asyncio.sleep(random.uniform(2, 4))
                for _ in range(4):          # Booking n'affiche que ~20 cartes avant de défiler : on descend la page
                    await page.mouse.wheel(0, 3000)
                    await asyncio.sleep(1)
                cartes = page.locator(SEL["carte"])
                nb = await cartes.count()
                print(f"{ville} / {type_logement} page {n + 1} : {nb} annonces")
                if nb == 0:
                    break
                for i in range(nb):
                    c = cartes.nth(i)
                    try:
                        prix_txt = await c.locator(SEL["prix"]).first.inner_text(timeout=3000)
                        lien = await c.locator(SEL["lien"]).first.get_attribute("href", timeout=3000)
                    except Exception:
                        continue
                    prix = nombre(prix_txt)
                    if not prix or not lien:
                        continue
                    lien = lien.split("?")[0]
                    ident = "booking_" + lien.rstrip("/").split("/")[-1].split(".")[0]
                    lat = lon = None
                    if avec_coords:
                        lat, lon = await coords_annonce(page2, lien)
                    zone = zone_du_point(lat, lon) if lat else zone_defaut
                    lignes.append(dict(id=ident, source="booking", type_logement=type_logement, url=lien, prix_nuit_mad=round(prix / nuits),
                                       prix_mois_mad="", surface_m2="", ville=ville, lat=lat, lon=lon,
                                       id_zone=zone or "", date_collecte=date.today().isoformat(),
                                       date_sejour=arrivee.isoformat()))
        await nav.close()
    return lignes


def enregistrer(lignes):
    """Ajoute à data/annonces.csv sans doublon (même annonce, même jour de collecte)."""
    chemin = DATA / "annonces.csv"
    nouv = pd.DataFrame(lignes, columns=COLONNES)
    if chemin.exists() and chemin.stat().st_size > 0:
        ancien = pd.read_csv(chemin, dtype=str)
        for c in COLONNES:
            if c not in ancien:
                ancien[c] = ""
        tout = pd.concat([ancien[COLONNES], nouv.astype(str)], ignore_index=True)
    else:
        tout = nouv
    # une annonce trouvée par plusieurs recherches garde le PREMIER type trouvé (le plus précis, « hôtel » en dernier)
    tout = tout.drop_duplicates(subset=["id", "date_collecte"], keep="first")
    tout.to_csv(chemin, index=False, encoding="utf-8")
    print(f"{len(nouv)} annonces collectées ; {len(tout)} lignes au total dans {chemin.name}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--pages", type=int, default=2, help="pages de 25 annonces par ville")
    a.add_argument("--nuits", type=int, default=1)
    a.add_argument("--dans-jours", type=int, default=30, help="date d'arrivée = aujourd'hui + N jours")
    a.add_argument("--coords", action="store_true", help="ouvrir chaque annonce pour ses coordonnées (lent)")
    a.add_argument("--types", default=",".join(TYPES), help="ex. appartement,maison_vacances,villa")
    args = a.parse_args()
    types = [t.strip() for t in args.types.split(",") if t.strip() in TYPES]
    enregistrer(asyncio.run(scraper(args.pages, args.nuits, args.dans_jours, args.coords, types)))
