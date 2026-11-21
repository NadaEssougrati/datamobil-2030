import pdfplumber, sys, collections, json
pdf=pdfplumber.open(sys.argv[1]); pi=int(sys.argv[2]); ymin=float(sys.argv[3]); ymax=float(sys.argv[4]); minh=float(sys.argv[5]); maxh=float(sys.argv[6])
p=pdf.pages[pi]
segs=collections.defaultdict(list)
for kind in ('rects','curves'):
    for o in getattr(p,kind):
        if not o.get('fill') or not (ymin<o['top']<ymax): continue
        c=tuple(round(v,3) for v in o['non_stroking_color'])
        h=o['bottom']-o['top']
        if not (minh<h<maxh): continue
        if c in ((0.114,0.114,0.106),(1.0,1.0,1.0)): continue
        segs[round(o['top'])].append((o['x0'],o['x1'],c))
rows=[]
for k in sorted(segs):
    s=sorted(segs[k]); tot=sum(x1-x0 for x0,x1,c in s)
    rows.append([(c,round(100*(x1-x0)/tot,2)) for x0,x1,c in s])
json.dump(rows,sys.stdout)
