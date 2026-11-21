"""Filtre le jeu complet sur la zone Rabat-Salé-Témara et écrit data/processed/."""
import csv, os
B = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(B, 'data/interim/modes_transport_rgph2024_maroc_long.csv')
OUT = os.path.join(B, 'data/processed')

# Unités retenues pour la zone RST, + références de comparaison
KEEP = [  # (dimension, groupe, territoire_id, type_territoire, role)
    ('ville', 'Rabat', 'rabat', 'commune', 'zone_etude'),
    ('ville', 'Salé', 'sale', 'commune', 'zone_etude'),
    ('region', 'Rabat-Salé-Kénitra', 'region_rsk', 'region', 'contexte_regional'),
    ('milieu', 'Urbain', 'maroc_urbain', 'national_urbain', 'reference'),
    ('national', 'Maroc', 'maroc', 'national', 'reference'),
]
rows = list(csv.DictReader(open(SRC, encoding='utf-8')))
out = []
for dim, grp, tid, ttype, role in KEEP:
    sel = [r for r in rows if r['dimension'] == dim and r['groupe'] == grp]
    assert len(sel) == 12, (dim, grp, len(sel))
    for r in sel:
        out.append({'territoire_id': tid, 'territoire': grp, 'type_territoire': ttype, 'role': role,
                    'mode_code': r['mode_code'], 'mode_libelle': r['mode_libelle'],
                    'categorie_mode': r['categorie_mode'], 'part_pct': float(r['part_pct']),
                    'methode': r['methode'], 'source': r['source']})
os.makedirs(OUT, exist_ok=True)
F = list(out[0].keys())
with open(os.path.join(OUT, 'rst_modes_transport_long.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.DictWriter(f, F); w.writeheader(); w.writerows(out)

modes = [r['mode_code'] for r in out[:12]]
with open(os.path.join(OUT, 'rst_modes_transport_wide.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['territoire_id', 'territoire', 'type_territoire', 'role'] + modes + ['somme_pct'])
    for k in range(0, len(out), 12):
        b = out[k:k+12]
        w.writerow([b[0]['territoire_id'], b[0]['territoire'], b[0]['type_territoire'], b[0]['role']]
                   + [x['part_pct'] for x in b] + [round(sum(x['part_pct'] for x in b), 1)])

cats = {}
for r in out:
    key = (r['territoire_id'], r['territoire'], r['categorie_mode'])
    cats[key] = round(cats.get(key, 0) + r['part_pct'], 1)
with open(os.path.join(OUT, 'rst_categories_transport.csv'), 'w', newline='', encoding='utf-8') as f:
    w = csv.writer(f); w.writerow(['territoire_id', 'territoire', 'categorie_mode', 'part_pct'])
    for (tid, t, c), v in cats.items(): w.writerow([tid, t, c, v])

# Contrôles
for k in range(0, len(out), 12):
    s = sum(x['part_pct'] for x in out[k:k+12])
    assert abs(s - 100) <= 0.25, (out[k]['territoire'], s)
print(f'OK: {len(out)} lignes -> {OUT}')
