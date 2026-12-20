"""Build site/data/screen.json for the screening table: state-level water/land facts
and a short summary of each reviewed utility. Rerun after every review batch."""
import json
from pathlib import Path
R=Path('site/data/reviews'); ix=json.loads((R/'index.json').read_text())
states,rev={},{}
# Texas wires companies report no customers to EIA-861 (retail providers do); fill from filings.
CUST={'8901':[2900000,'CenterPoint Houston, ~2.9M metered customers (company, Mar 2026)','https://www.centerpointenergy.com/en-us/corporate/about-us/news/1475'],
      '3278':[1122118,'AEP Texas total, Central and North combined (2024 fact sheet)','https://www.aeptexas.com/lib/docs/company/about/2024_AEP_Texas_Fact_Sheet.pdf'],
      '20404':[0,'Counted under AEP Texas Central (company reports one total)','https://www.aeptexas.com/lib/docs/company/about/2024_AEP_Texas_Fact_Sheet.pdf']}
for st in ix['states']:
    d=json.loads((R/f'{st}.json').read_text())
    for uid,rv in d['utilities'].items():
        W,L=rv.get('water') or {},rv.get('land') or {}
        s=states.setdefault(st,{})
        if W and 'water' not in s: s['water']=W['stress'][0]
        if L.get('value') and 'farm' not in s: s['farm']=L['value'][1:3]
        k=rv.get('kpi') or {}
        if k.get('cust') and uid not in CUST: CUST[uid]=[k['cust'],'From the review (wires-only utility)',None]
        dc=(rv.get('dc') or [[None,None,None]])[0]
        rev[uid]={'st':st,'date':rv.get('reviewed') or d.get('reviewed'),'nerc':(rv.get('nerc') or ['',''])[1],
                  'nerc_area':(rv.get('nerc') or ['',''])[0],'dc':[dc[0],dc[1]],'policy':(rv.get('policy') or [''])[0],
                  'headline':rv.get('headline','')}
Path('site/data/screen.json').write_text(json.dumps({'built':ix.get('reviewed'),'states':states,'rev':rev,'cust':CUST,'grid':{u:'ERCOT' for u in ['44372','8901','3278','40051']}},separators=(',',':')))
print(len(states),'states',len(rev),'reviewed utilities')
