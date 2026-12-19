import json
idx=json.load(open('reviews/index.json'))
rows=[]
for s in idx['states']:
    r=json.load(open(f'reviews/{s}.json')); p=json.load(open(f'packs/{s}.json'))
    byid={u['id']:u for u in p['utilities']}
    for uid,rv in r['utilities'].items():
        u=byid.get(uid); issues=[]
        if not u: issues.append('UTILITY MISSING FROM PACK'); rows.append((s,uid,'?',issues)); continue
        la=rv.get('load',u.get('load'))
        sales=u.get('sales') or {}
        if not sales.get('tot_mwh'): issues.append('no EIA-861 sales')
        if not u.get('custs'): issues.append('no customer counts')
        if not u.get('peak'): issues.append('no HIFLD peak')
        if la not in p['loads']: issues.append(f'load area {la} NOT in pack loads')
        if la not in p.get('h8760',{}): issues.append(f'8760 missing for {la}')
        if la and ':' not in la and u.get('ba') in ('PJM','MISO','SWPP','ERCO','CISO','NYIS','ISNE'): issues.append(f'load shape = whole RTO {la}')
        dc=rv['dc']
        nourl=[d[0] for d in dc if not d[4] and d[3]!='same']
        nodate=[d[0] for d in dc if not d[2]]
        if len(dc)<2: issues.append(f'only {len(dc)} DC figure(s)')
        if nourl: issues.append(f'DC rows w/o link: {nourl}')
        if nodate: issues.append(f'DC rows w/o date: {nodate}')
        if len(rv['neighbors'])<2: issues.append('few neighbors')
        if len(rv['policy'])<1: issues.append('no policy')
        if 'interties' not in rv: issues.append('no intertie ratings')
        if rv['wind_cf']==0: issues.append('wind_cf=0')
        rows.append((s,uid,u['name'],la,issues))
for r in rows: print(r[0],r[1],r[2],'|',r[3],'\n   ',r[4])
