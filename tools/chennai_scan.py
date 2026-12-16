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
def clean(x):
    if isinstance(x,list):return [clean(i) for i in x]
    if isinstance(x,dict):return {k:clean(v) for k,v in x.items() if not any(y in k.lower() for y in ('wallet','address','owned','manager','staff','user','owner','email','contract','lineup','tactics','events','simulation','transactions','account','agent','license','token'))}
    if isinstance(x,str) and x.startswith('0x'):return None
    return x
def read(path):
    time.sleep(.5)
    try:return clean(get(path))
    except requests.HTTPError as e:return {'http':e.response.status_code}
c=read('clubs/5567')
h=read('clubs/5567/history')
a=[profile(p) for p in roster(get('clubs/5567/players'))]
t=read('trophies?clubId=5567')
out={'club':{k:c.get(k) for k in ('id','name','foundationDate','stadium','city','country','mainColor','secondaryColor','division')},'history':h,'players':a,'trophies':[dict(name=p.get('name'),rank=p.get('rank'),season=((p.get('competition') or {}).get('season') or {}).get('name')) for p in t if isinstance(p,dict) and p.get('type')=='CLUB' and (p.get('club') or {}).get('id')==5567]}
Path('chennai.json').write_text(json.dumps(out,ensure_ascii=False))
