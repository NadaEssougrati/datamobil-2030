"""Construit le jeu complet (Maroc) a partir du Tableau 1, des etiquettes et des segments vectoriels des figures."""
import json, csv, sys, os
B=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..')+'/'
MODES=[('a_pied','À pied','Marche'),('moto_velo','Motocycle / Bicyclette','Deux-roues'),
('voiture_privee','Voiture privée','Voiture privée'),('bus','Bus','Transport public'),
('taxi','Taxi','Transport public'),('transport_employeur',"Transport de l'employeur",'Transport organisé (employeur)'),
('train','Train','Transport public'),('tram','Tram','Transport public'),
('transport_informel','Transport informel','Transport informel'),('animaux','Animaux','Autre'),
('autre','Autre','Autre'),('travail_domicile','Travail à domicile','Aucun déplacement')]
codes=[m[0] for m in MODES]
rows=[]
def add(dim,grp,code_reg,vals,meth,src,eff=None):
    for (c,lib,cat),v in zip(MODES,vals):
        m=meth[c] if isinstance(meth,dict) else meth
        rows.append(dict(dimension=dim,groupe=grp,code_region=code_reg,mode_code=c,mode_libelle=lib,
            categorie_mode=cat,part_pct=v,effectif_milliers_est=(round(v*eff/100,1) if eff else ''),
            methode=m,source=src))
# Tableau 1
T1={'Urbain':[32.7,11.1,18.8,6.6,11.7,11.4,0.5,0.8,0.9,0.1,0.8,4.7],
    'Rural':[42.4,14.8,5.9,4.6,6.4,5.5,0.1,0.0,5.7,2.4,1.0,11.1],
    'Total':[35.8,12.3,14.6,6.0,10.0,9.5,0.4,0.5,2.5,0.9,0.8,6.8]}
EFF={'Urbain':5938,'Rural':2822,'Total':8760}
add('national','Maroc','',T1['Total'],'tableau','Tableau 1',EFF['Total'])
for g in ('Urbain','Rural'): add('milieu',g,'',T1[g],'tableau','Tableau 1',EFF[g])
# Figure 2 (all values printed on the chart)
F2={'Hommes':[37.4,14.8,13.9,5.4,8.3,8.1,0.3,0.4,2.8,1.0,0.9,6.8],
    'Femmes':[29.5,1.9,17.6,8.4,17.1,15.0,0.6,1.3,1.1,0.3,0.8,6.5]}
for g,v in F2.items(): add('sexe',g,'',v,'etiquette_figure','Figure 2')
# geometry-based figures: segment order = legend order; absent segment = 0
def geo(path,colmap):
    out=[]
    for r in json.load(open(path)):
        cols=set(tuple(c) for c,_ in r)
        if not any(tuple(c) in colmap for c,_ in r) or len(r)<8: continue
        d={k:0.0 for k in codes}
        for c,v in r: d[colmap[tuple(c)]]=v
        out.append(d)
    return out
F3COL={(0.075,0.435,0.718):'a_pied',(0.122,0.231,0.373):'moto_velo',(0.82,0.82,0.816):'voiture_privee',
(0.996,0.824,0.427):'bus',(0.514,0.592,0.804):'taxi',(0.643,0.773,0.494):'transport_employeur',
(0.431,0.529,0.69):'train',(0.725,0.478,0.298):'tram',(0.675,0.675,0.675):'transport_informel',
(0.714,0.592,0.329):'animaux',(0.396,0.439,0.608):'autre',(0.482,0.549,0.353):'travail_domicile'}
f3=geo(B+'data/interim/figure3_regions_segments.json',F3COL)
REG=[('12','Dakhla-Oued Ed-Dahab'),('11','Laâyoune-Sakia El Hamra'),('10','Guelmim-Oued Noun'),
('09','Souss-Massa'),('08','Drâa-Tafilalet'),('07','Marrakech-Safi'),('06','Casablanca-Settat'),
('05','Béni Mellal-Khénifra'),('04','Rabat-Salé-Kénitra'),('03','Fès-Meknès'),('02','Oriental'),
('01','Tanger-Tétouan-Al Hoceïma'),('00','National')]
assert len(f3)==13, len(f3)
nat=f3[12]; assert all(abs(round(nat[c],1)-v)<0.051 for c,v in zip(codes,T1['Total'])), nat
ALWAYS={'a_pied','moto_velo','voiture_privee','bus','taxi','transport_employeur','travail_domicile'}
OVR={('03','a_pied'):48.5,('11','a_pied'):42.8,('10','a_pied'):44.3,('06','a_pied'):29.0}   # printed label differs from drawn width by 0.1
reg_rows=[]
for (code,name),d in sorted(zip(REG[:12],f3[:12])):
    vals=[];meth={}
    for c in codes:
        v=OVR.get((code,c),round(d[c],1))
        lab=(c in ALWAYS and d[c]>0) or (c=='transport_informel' and code!='06') or (c=='tram' and code=='06')
        meth[c]='etiquette_figure' if lab else ('absent_figure' if d[c]==0 else 'mesure_figure')
        vals.append(v)
    add('region',name,code,vals,meth,'Figure 3'); reg_rows.append((code,name,vals))
F4COL={(0.8,0.32,0.18,0.03):'a_pied',(0.96,0.76,0.36,0.28):'moto_velo',(0.35,0.04,1.0,0.0):'voiture_privee',
(0.0,0.27,0.93,0.0):'bus',(0.77,0.53,0.0,0.0):'taxi',(0.62,0.08,0.88,0.0):'transport_employeur',
(0.88,0.59,0.2,0.05):'train',(0.27,0.75,1.0,0.23):'tram',(0.0,0.0,0.0,0.612):'transport_informel',
(0.31,0.45,1.0,0.26):'animaux',(0.95,0.76,0.25,0.11):'autre',(0.75,0.36,0.98,0.28):'travail_domicile'}
f4=geo(B+'data/interim/figure4_villes_segments.json',F4COL)
CITY=['National','Rabat','Meknès','Salé','Marrakech','Fès','Tanger','Casablanca']
assert len(f4)==8, len(f4)
assert all(abs(round(f4[0][c],1)-v)<0.051 for c,v in zip(codes,T1['Total']))
city_rows=[]
for name,d in sorted(zip(CITY[1:],f4[1:])):
    vals=[({('Fès','a_pied'):44.3}.get((name,c),round(d[c],1))) for c in codes]
    meth={c:('etiquette_figure' if (c in ALWAYS and d[c]>0) else ('absent_figure' if d[c]==0 else 'mesure_figure')) for c in codes}
    add('ville',name,'',vals,meth,'Figure 4'); city_rows.append((name,vals))
# ---- write long file
F=['dimension','groupe','code_region','mode_code','mode_libelle','categorie_mode','part_pct','effectif_milliers_est','methode','source']
with open(B+'data/interim/modes_transport_rgph2024_maroc_long.csv','w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,F); w.writeheader(); w.writerows(rows)
