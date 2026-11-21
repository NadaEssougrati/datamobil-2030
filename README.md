# DataMobil-2030 · Modes de transport domicile-travail · Rabat-Salé-Témara

Jeu de données nettoyé sur les modes de transport utilisés par les actifs occupés pour aller au travail, restreint à la zone **Rabat-Salé-Témara**. Il a été préparé pour le projet DataMobil-2030 (Datathon Data-Territoires 2026).

**Source :** HCP, *Mode de transport domicile-lieu de travail des actifs occupés selon les résultats du RGPH 2024* (juin 2026, version française). Le PDF se trouve dans `data/raw/`.
**Population :** actifs occupés sédentaires âgés de 15 ans et plus.
**Unité :** % des actifs occupés du territoire. Chaque territoire totalise 100 % (±0,2, à cause des arrondis du HCP).

## ⚠️ Témara

La publication du HCP ne détaille que les 7 plus grandes villes. **Témara n'en fait pas partie.** Le jeu contient donc :

| territoire_id | Territoire | Rôle |
|---|---|---|
| `rabat` | Rabat (commune) | zone d'étude |
| `sale` | Salé (commune) | zone d'étude |
| `region_rsk` | Région Rabat-Salé-Kénitra | contexte régional, meilleure approximation disponible pour Témara |
| `maroc_urbain` | Maroc, milieu urbain | référence |
| `maroc` | Maroc, ensemble | référence |

## Aperçu

| | À pied | Voiture | Taxi | Bus | Tram | Employeur | Moto/vélo |
|---|---|---|---|---|---|---|---|
| Rabat | 25,2 | **30,4** | 16,7 | 7,1 | 1,6 | 5,9 | 4,7 |
| Salé | 27,5 | 20,1 | 16,6 | 6,5 | **4,3** | 11,6 | 6,9 |
| Région RSK | 31,1 | 18,0 | 11,5 | 7,8 | 1,1 | 10,8 | 7,6 |
| Maroc | 35,8 | 14,6 | 10,0 | 6,0 | 0,5 | 9,5 | 12,3 |

## Structure

```
data/
  raw/        PDF source du HCP
  interim/    segments extraits des graphiques + jeu complet Maroc (toutes régions et villes)
  processed/  ← fichiers à utiliser
    rst_modes_transport_long.csv      format long : 1 ligne = territoire × mode (60 lignes)
    rst_modes_transport_wide.csv      format large : 1 ligne par territoire
    rst_categories_transport.csv      modes regroupés en catégories
scripts/
  extract_bar_segments.py   PDF → segments des barres (JSON)
  build_full_dataset.py     JSON + tableau → jeu complet Maroc
  build_rst.py              jeu complet → fichiers RST
```

Format des fichiers : UTF-8, séparateur virgule, décimale point.

## Colonnes (`rst_modes_transport_long.csv`)

| Colonne | Description |
|---|---|
| `territoire_id` | identifiant stable (`rabat`, `sale`, `region_rsk`, `maroc_urbain`, `maroc`) |
| `territoire` | nom du territoire |
| `type_territoire` | `commune`, `region`, `national_urbain`, `national` |
| `role` | `zone_etude`, `contexte_regional`, `reference` |
| `mode_code` | `a_pied`, `moto_velo`, `voiture_privee`, `bus`, `taxi`, `transport_employeur`, `train`, `tram`, `transport_informel`, `animaux`, `autre`, `travail_domicile` |
| `mode_libelle` | libellé d'origine du HCP |
| `categorie_mode` | Marche · Deux-roues · Voiture privée · Transport public (bus, taxi, train, tram) · Transport organisé (employeur) · Transport informel · Autre · Aucun déplacement |
| `part_pct` | part en %, 1 décimale |
| `methode` | provenance de la valeur (voir ci-dessous) |
| `source` | Tableau 1, Figure 3 (régions) ou Figure 4 (villes) |

## Méthode d'extraction (`methode`)

Dans le PDF, seule la répartition urbain/rural/total est un vrai tableau. Les régions et les villes n'existent que sous forme de graphiques.

- `tableau` : valeur reprise du Tableau 1.
- `etiquette_figure` : valeur imprimée sur le graphique.
- `mesure_figure` : petit segment sans étiquette (train, tram, informel, animaux, autre). La valeur est calculée à partir de la **largeur exacte du segment vectoriel** dans le PDF. Cette méthode retrouve exactement la ligne nationale du Tableau 1 et toutes les étiquettes imprimées à ±0,1 près. À considérer comme une estimation (±0,1 point).
- `absent_figure` : aucun segment dessiné, donc 0.

## Reproduire

```bash
pip install -r requirements.txt
# (optionnel) ré-extraire les segments depuis le PDF :
python scripts/extract_bar_segments.py data/raw/hcp_rgph2024_mode_transport_domicile_travail.pdf 5 440 760 9 11 > data/interim/figure3_regions_segments.json
python scripts/extract_bar_segments.py data/raw/hcp_rgph2024_mode_transport_domicile_travail.pdf 6 440 590 6 12 > data/interim/figure4_villes_segments.json
python scripts/build_full_dataset.py
python scripts/build_rst.py
```

`build_rst.py` vérifie que chaque territoire totalise 100 % (±0,25).

## Limites

- Rabat et Salé sont des **communes**. Les effectifs par ville ne sont pas publiés, donc on ne peut pas calculer une moyenne pondérée Rabat+Salé.
- « Travail à domicile » = actifs qui ne se déplacent pas pour travailler.
- Les données datent du RGPH 2024 : elles ne reflètent pas les nouvelles lignes de transport ouvertes depuis.

## Licence et attribution

Données : © Haut-Commissariat au Plan (HCP), RGPH 2024. Citer la source en cas de réutilisation.
