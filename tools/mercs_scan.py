import requests,json,datetime,time
from pathlib import Path
def get(path):
    r=requests.get('https://api.playmfl.com/'+path,headers={'Accept':'application/json','Origin':'https://app.playmfl.com','Referer':'https://app.playmfl.com/','User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0'},timeout=25)
    print(path,r.status_code,flush=True)
    r.raise_for_status()
    return r.json()
def safe(x):
 if isinstance(x,list):return [safe(i) for i in x]
 if isinstance(x,dict):return {k:safe(v) for k,v in x.items() if not any(t in k.lower() for t in 'wallet owner username user manager staff address contract tactics simulation email token license account agent transaction secret strategy'.split())}
 if isinstance(x,str) and (x.startswith('0x') or len(x)>160):return None
 return x
a=get('matches/feed?clubId=7&limit=25')
while isinstance(a,dict):a=next(a[k] for k in ['matches','data','items','results','content'] if k in a)
out={'feed':[{k:p.get(k) for k in ['id','startDate','status','homeScore','awayScore']} for p in a]}
for p in a:
 if 'London Mercenary' in str(p) or str(p.get('startDate','')).startswith(('2026-12-16','1797458400')):
  out['match']=safe(p)
  i=p['id']
  for suffix in ['','/stats','/events','/report']:
   try:out['detail'+suffix]=safe(get(f'matches/{i}'+suffix))
   except requests.HTTPError:pass
  break
Path('ft16.json').write_text(json.dumps(out,ensure_ascii=False))
