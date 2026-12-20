"""Round-2 helper: add more reviewed utilities to a state's review file.
Fields not given are inherited from the state's first review where they are state-level
(water stress, farmland value, solar/wind climate). Patches pack zone loads as needed."""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent; sys.path.insert(0,str(ROOT))
import atlas_national as an
RV=ROOT/'site/data/reviews'; PK=ROOT/'site/data/packs'
KEYS=['headline','nerc','load','kpi','dc','policy','neighbors','ghi','ghi_label','lat','wind_cf','wind_note','notes','reviewed','ghi_note','water','land']
DATE=None
def add(st,uid,batch,**rv):
    rv.setdefault('reviewed',DATE)
    f=RV/f'{st}.json'; d=json.loads(f.read_text()); first=next(iter(d['utilities'].values()))
    for k in ['ghi','ghi_label','lat','wind_cf','wind_note','ghi_note']: rv.setdefault(k,first.get(k))
    W=rv.get('water',{}); W.setdefault('stress',first['water']['stress']); W.setdefault('rights',first['water']['rights']); rv['water']=W
    L=rv.get('land',{});
    if 'value' in first['land'] and 'value_note' not in L: L.setdefault('value',first['land']['value'])
    rv['land']=L
    d['utilities'][uid]={k:rv[k] for k in KEYS if k in rv and rv[k] is not None}
    f.write_text(json.dumps(d,indent=0)+'\n')
    z=rv.get('load')
    if z:
        p=json.loads((PK/f'{st}.json').read_text())
        if z not in p['loads']:
            prof=json.loads((ROOT/'data/eia930_profiles_2025.json').read_text()); h8=json.loads((ROOT/'data/h8760_stats.json').read_text())['areas']
            p['loads'][z]=an.clean_load(prof[z]); p['h8760'][z]=h8[z]
            (PK/f'{st}.json').write_text(json.dumps(p,separators=(',',':'),allow_nan=False)); print('patched',st,z)
    ix=json.loads((RV/'index.json').read_text())
    if uid not in ix['utilities'][st]: ix['utilities'][st].append(uid)
    ix['batches'].setdefault(str(batch),[])
    if f'{st}:{uid}' not in ix['batches'][str(batch)]: ix['batches'][str(batch)].append(f'{st}:{uid}')
    (RV/'index.json').write_text(json.dumps(ix))
