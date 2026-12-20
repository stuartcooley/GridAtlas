"""Add a bubble layout (state-clustered, sized by customers) to site/data/re300.json."""
import json,re,math
S=json.load(open('site/data/us_states.json'))
NAME2AB=json.load(open('tools/state_abbr.json'))
cen={}
for s in S:
    ab=NAME2AB.get(s['n']); 
    if not ab: continue
    best=None
    for sub in re.findall(r'M[^M]+',s['d']):
        pts=[tuple(map(float,p.split(','))) for p in re.findall(r'-?[\d.]+,-?[\d.]+',sub)]
        if len(pts)<3: continue
        A=cx=cy=0
        for (x1,y1),(x2,y2) in zip(pts,pts[1:]+pts[:1]):
            c=x1*y2-x2*y1;A+=c;cx+=(x1+x2)*c;cy+=(y1+y2)*c
        if abs(A)<1e-9: continue
        if not best or abs(A)>best[0]: best=(abs(A),cx/(3*A),cy/(3*A))
    cen[ab]=[best[1],best[2]]
# visual nudges for odd shapes
for ab,(dx,dy) in {'FL':(22,8),'MI':(14,22),'LA':(-12,0),'MD':(4,-4),'CA':(-14,0),'ID':(0,22),'KY':(10,0),'VA':(10,0),'NY':(14,4),'TX':(0,6)}.items():
    if ab in cen: cen[ab][0]+=dx;cen[ab][1]+=dy
d=json.load(open('site/data/re300.json'))
U=d['utils'];mx=max(u['cust'] for u in U)
for u in U:
    u['rad']=round(4+14*math.sqrt(u['cust']/mx),1)
    cx,cy=cen[u['st']];u['x'],u['y']=cx,cy
# spread within state on a golden spiral, then relax collisions globally
from collections import defaultdict
by=defaultdict(list)
for u in U: by[u['st']].append(u)
for st,L in by.items():
    L.sort(key=lambda u:-u['cust'])
    for i,u in enumerate(L):
        r=0 if i==0 else 6*math.sqrt(i)*1.6; t=i*2.39996
        u['x']+=r*math.cos(t);u['y']+=r*math.sin(t)
for it in range(400):
    for i,a in enumerate(U):
        for b in U[i+1:]:
            dx=b['x']-a['x'];dy=b['y']-a['y'];dd=math.hypot(dx,dy) or .01;m=a['rad']+b['rad']+1.5
            if dd<m:
                k=(m-dd)/2/dd;a['x']-=dx*k;a['y']-=dy*k;b['x']+=dx*k;b['y']+=dy*k
    for u in U:
        cx,cy=cen[u['st']];u['x']+=(cx-u['x'])*0.02;u['y']+=(cy-u['y'])*0.02
for u in U: u['x']=round(u['x'],1);u['y']=round(u['y'],1)
d['state_xy']={k:[round(v[0],1),round(v[1],1)] for k,v in cen.items()}
json.dump(d,open('site/data/re300.json','w'),separators=(',',':'))
print(len(U))
