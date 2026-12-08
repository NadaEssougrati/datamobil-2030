# DataMobil-2030 — Tanger-Tétouan-Al Hoceïma

Application web qui répartit les flux de **logement** et de **transport** pendant la Coupe du monde 2030
dans la région Tanger-Tétouan-Al Hoceïma (ville hôte : Tanger, Grand Stade Ibn Batouta).
Datathon Data-Territoires 2026.

- **Vue Visiteur** : où loger dans son budget (score logement), comment aller au stade (durée, coût, indice de charge, retard), meilleur horaire, alternatives, retour après le match.
- **Vue Habitant** : trajets habituels, courbe jour normal vs jour de match, meilleur créneau, axes à éviter, carte de charge.

## Installation en 5 commandes

```bash
git clone <URL_DU_DEPOT> && cd datamobil-2030
python -m venv .venv && source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn api.main:app --reload                          # puis http://127.0.0.1:8000
```

Sans FastAPI (secours) : `python tests/serveur_sans_fastapi.py`.
Documentation interactive de l'API : http://127.0.0.1:8000/docs

## Structure

```
data/         tables CSV/JSON (modèle de données ci-dessous)
pipeline/     collecte hors ligne : 03b scraping Booking, 04 prix médians par zone, 05 capacité d'hébergement
src/          moteur : reseau (graphe multimodal), chemins (Dijkstra, Yen), aco (fourmis),
              simulation (charge, jour de match), affectation (anti-surcharge), service (logique des écrans)
api/main.py   API FastAPI
web/          front-end (écrans E0 à E6) : Leaflet/OSM, ou Google Maps + TrafficLayer si clé
tests/        pytest + serveur de secours
experiences/  validation ACO vs Dijkstra et gain anti-surcharge (chiffres pour le rapport)
```

## Modèle de données (dossier `data/`)

| Fichier | Clé | Colonnes |
|---|---|---|
| zones.csv | id_zone | code_hcp, nom, province, lat, lon, population_2024, capacite_hebergement, source |
| destinations.csv | id | nom, type, lat, lon, id_zone, source |
| noeuds.csv | id | nom, type, lat, lon |
| aretes.csv | (de, vers, mode, ligne) | duree_min, cout_mad, frequence_min, capacite (places/h ou véh/h), distance_km |
| villes_maroc.csv | ville_id | nom, lat, lon |
| liaisons_interurbaines.csv | (ville_id, gare_id, ligne) | mode, duree_min, cout_mad, frequence_min, source |
| tarifs.csv | mode | prise_en_charge, prix_km, prix_min_mad, prix_max_mad, regle, source, date |
| annonces.csv | id | source, url, prix_nuit_mad, prix_mois_mad, surface_m2, ville, lat, lon, id_zone, date_collecte |
| prix_zone.csv | id_zone | prix_median_nuit, prix_median_mois, nb_annonces, capacite_estimee, source, date |
| scenarios.json | id | nom, date, heure_coup_envoi, affluence, stade, parts_modales |
| duree_google.csv (option) | (de, vers, creneau) | jour_type, duree_trafic_s, duree_libre_s, distance_m |

`aretes.csv` : **une ligne par sens**. `mode` = `route` (axe utilisé par voiture et petit taxi), `bus`, `navette`
(uniquement jours de match), `car`, `train`, `grand_taxi`, `marche`. Les correspondances à pied (< 1,5 km) sont créées
automatiquement. Après toute modification des données, le cache de simulation se recalcule tout seul au démarrage (~6 s).

## Comptes utilisateurs (SQLite)
Les données du moteur restent en CSV et GeoJSON. Les comptes, les trajets des habitants et les préférences des visiteurs sont dans une base SQLite `data/users.db`, créée automatiquement au premier lancement.
Tables : `utilisateurs` (mot de passe haché avec scrypt), `trajets_habitant` et `preferences_visiteur`, liées à `utilisateurs.id`. Variables optionnelles en local : `DB_PATH`, `SECRET_KEY`.
Si `DATABASE_URL` (ou `POSTGRES_URL`) est définie, les comptes sont stockés dans PostgreSQL au lieu de SQLite ; les tables sont créées automatiquement.
**Sur Vercel**, `DATABASE_URL` et `SECRET_KEY` sont obligatoires : le disque y est en lecture seule, SQLite ne peut pas fonctionner.
Sur Render gratuit sans `DATABASE_URL`, le disque est effacé à chaque déploiement : les comptes sont alors à recréer.

## Tests et validation

```bash
python -m pytest -q                # 5 tests : ACO < 2 %, anti-surcharge, 3 écrans < 2 s, habitant, fautes de frappe
python experiences/validation.py   # tableau ACO vs Dijkstra + baisse de charge max -> experiences/resultats.json
```

## Déploiement (Render)

Pousser sur GitHub, puis sur render.com : *New > Blueprint* > choisir le dépôt (fichier `render.yaml`).
Variable d'environnement facultative `GOOGLE_MAPS_BROWSER_KEY` (clé restreinte au domaine `*.onrender.com`).

## Licences et sources

© OpenStreetMap contributors (ODbL) · Google · HCP, direction régionale Tanger-Tétouan-Al Hoceïma · ONCF · CTM.
Les chiffres des jours de match sont des **simulations**, jamais des prédictions.
