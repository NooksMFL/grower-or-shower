import requests,json,datetime,time
from pathlib import Path
def get(path):
    r=requests.get('https://api.playmfl.com/'+path,headers={'Accept':'application/json','Origin':'https://app.playmfl.com','Referer':'https://app.playmfl.com/','User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0'},timeout=25)
    print(path,r.status_code,flush=True)
    r.raise_for_status()
    return r.json()
def unwrap(p):
    while isinstance(p,dict) and any(isinstance(p.get(k),dict) for k in ('data','player','item')):
        p=next(p[k] for k in ('data','player','item') if isinstance(p.get(k),dict))
    return p
def roster(d):
    while isinstance(d,dict):
        d=next(d[k] for k in ('data','players','items','results') if k in d)
    return d
def profile(p):
    p=unwrap(p)
    m=p.get('metadata') or {}
    out={k:m.get(k,p.get(k)) for k in 'firstName lastName age positions nationalities overall pace shooting passing dribbling defense physical goalkeeping height preferredFoot foot nationality'.split()}
    out['name']=m.get('name') or p.get('name') or ' '.join(str(out[k] or '') for k in ('firstName','lastName')).strip()
    out['id']=int(p.get('id') or p.get('playerId') or m['id'])
    return out
data=roster(get('clubs/7/players'))
assert data
rows=[]
for raw in data:
    p=profile(raw)
    if not p['name'] or not p['overall']:
        time.sleep(.5)
        p=profile(get('players/'+str(p['id'])))
    rows.append(p)
assert len({p['id'] for p in rows})==len(rows)
print(len(rows),'players')
Path('mercs.json').write_text(json.dumps(dict(clubId=7,checked=datetime.datetime.now(datetime.timezone.utc).isoformat(),players=rows),ensure_ascii=False,indent=2))
