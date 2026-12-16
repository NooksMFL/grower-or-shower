import requests,json,datetime,time
from pathlib import Path
def get(path):
    r=requests.get('https://api.playmfl.com/'+path,headers={'Accept':'application/json','Origin':'https://app.playmfl.com','Referer':'https://app.playmfl.com/','User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0'},timeout=25)
    print(path,r.status_code,flush=True)
    if r.status_code==400:return {'errorText':r.text[:220]}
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
out={}
cid=339
for path in ['matches?clubId=339&offset=750&limit=50','matches?clubId=339&skip=750&limit=50','matches?clubId=339&startDateMin=1797458399000','matches?clubId=339&afterDate=1797458399000','matches?clubId=339&startDateFrom=1797458399000','matches?clubId=339&fromDate=1797458399000','matches?clubId=339&limit=100','matches?clubId=339&limit=500','matches?clubId=339&limit=50&afterId=3500000','matches?clubId=339&limit=50&cursor=3500000']:



 try:x=read(path)
 except Exception:continue
 out[path]=(list(x.keys()) if 'errorText' not in x else x) if isinstance(x,dict) else [len(x),[x[0].get('id'),x[-1].get('id')] if x else []]
 def visit(y):
  global cid
  if isinstance(y,list):
   for j in y:visit(j)
  if not isinstance(y,dict):return
  if False:pass
  if y.get('homeTeamName') and 'biscione' in str(y).lower() and (y.get('startDate') or 0)>=1797458400000:
   out[str(y.get('id'))]={k:y.get(k) for k in 'id homeTeamName awayTeamName startDate status homeScore awayScore'.split()}
   out[str(y.get('id'))]['comp']=(y.get('competition') or {}).get('id')
  for j in y.values():visit(j)
 visit(x)
 if len([k for k in out if k.isdigit()])>=2 and cid and any(v.get('startDate')==1797458400000 for v in out.values() if isinstance(v,dict)):break
if cid:
 out['id']=cid;out['name']=read(f'clubs/{cid}').get('name')
 try:out['players']=[profile(p) for p in roster(get(f'clubs/{cid}/players'))]
 except Exception:pass
 h=read(f'clubs/{cid}/history')
 out['record']=h.get('record')
 out['titles']=h.get('trophies')
 for k,v in list(out.items()):
  if k.isdigit() and v['startDate']==1797458400000:out['report']=read(f'matches/{k}/report')
out['venue']=read('clubs/7').get('stadium')
Path('milan.json').write_text(json.dumps(out,ensure_ascii=False))
