"""Read-only public roster and market snapshot; no listings or messages are created."""
import json,time,os
from datetime import datetime,timezone
from pathlib import Path
import requests
BASE='https://api.playmfl.com'
HEADERS={'Accept':'application/json','Origin':'https://app.playmfl.com','Referer':'https://app.playmfl.com/','User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36 Edg/152.0.0.0'}
SESSION=requests.Session();SESSION.headers.update(HEADERS)
OUT=Path('agency-market-snapshot.json')

def now():return datetime.now(timezone.utc).isoformat()
def get(path,params=None):
    for attempt in range(5):
        r=SESSION.get(BASE+path,params=params,timeout=(10,35))
        if r.status_code in (429,500,502,503,504):
            delay=max(15,min(120,int(r.headers.get('Retry-After','30'))))
            print('Waiting for MFL',r.status_code,delay,'seconds',flush=True);time.sleep(delay);continue
        if r.status_code==403:
            raise RuntimeError('MFL HTTP 403: '+('HTML security block' if 'html' in r.headers.get('content-type','') else 'API permission denial'))
        if r.status_code==400:
            try:detail=json.dumps(r.json())[:350]
            except ValueError:detail='Non-JSON validation error'
            raise RuntimeError('MFL invalid query: '+detail)
        r.raise_for_status();return r.json()
    raise RuntimeError('MFL read failed after retries')
def rows(payload):
    if isinstance(payload,list):return payload
    if isinstance(payload,dict):
        for key in ('data','players','listings','items','results'):
            if key in payload and isinstance(payload[key],(dict,list)):return rows(payload[key])
    raise ValueError('Unexpected list response')
def unwrap(p):
    for key in ('data','player','item'):
        if isinstance(p,dict) and isinstance(p.get(key),dict):return unwrap(p[key])
    return p

def player(p):
    p=unwrap(p);m=p.get('metadata') or {}
    name=p.get('name') or m.get('name') or ' '.join(str(m.get(k) or p.get(k) or '') for k in ('firstName','lastName')).strip()
    result={'player_id':p.get('id') or p.get('playerId') or m.get('id'),'player':name,
            'age':m.get('age',p.get('age')),'overall':m.get('overall',p.get('overall')),
            'positions':m.get('positions') or p.get('positions') or [],'checked_at':now()}
    for field in ('pace','shooting','passing','dribbling','defense','physical','goalkeeping','potential','height','foot','nationality'):
        result[field]=m.get(field,p.get(field))
    for key in ('status','retired','retirementDate','retirementSeason','retiredAt','positionRatings','traits'):
        if key in p or key in m:result[key]=p.get(key,m.get(key))
    club=None;known=False
    for key in ('currentClub','activeContract','club','contract'):
        for source in (p,m):
            if key not in source:continue
            value=source[key]
            if key in ('activeContract','contract') and isinstance(value,dict):value=value.get('club')
            if value is None:known=True;continue
            if isinstance(value,dict) and value.get('name'):club=value['name'];known=True
            if isinstance(value,str):club=value;known=True
        if club:break
    result.update(club=club,club_known=known)
    return result

def main():
    wallet=os.environ['AGENCY_WALLET']
    out={'captured_at':now(),'wallet':wallet,'clubs':[],'players':[],'errors':[]}
    OUT=Path('agency-market-snapshot.json')
    def save():OUT.write_text(json.dumps(out,ensure_ascii=False))
    try:
        payload=get('/clubs',{'walletAddress':wallet})
        # Club ownership list is wrapped as contracts, not bare club objects.
        def clubs_rows(payload):
            if isinstance(payload,list):return payload
            if isinstance(payload,dict):
                for k in ('data','clubs','items','results'):
                    if k in payload:return clubs_rows(payload[k])
            raise ValueError('Unknown clubs response')
        rawclubs=clubs_rows(payload);out['club_response']=rawclubs
        for raw in rawclubs:
            if str(raw.get('title','')).upper()!='MFL_OWNER':continue
            club=raw.get('club') or raw
            if not str(club.get('name','')).upper().startswith('FCN'):continue
            entry={'id':club['id'],'name':club['name'],'roster':[],'complete':False}
            out['clubs'].append(entry);save()
            # Save the public club detail to verify squad membership and schema.
            try:entry['detail']=get('/clubs/'+str(club['id']))
            except Exception as exc:entry['detail_notice']=str(exc)[:150]
            if len(out['clubs'])==1:
                for route,params in [('/clubs/'+str(club['id'])+'/players',None),('/players',{'clubId':club['id'],'limit':25})]:
                    try:entry.setdefault('probes',[]).append({'route':route,'payload':get(route,params)})
                    except Exception as exc:entry.setdefault('probes',[]).append({'route':route,'error':str(exc)[:180]})
            save();time.sleep(.3)
        # Fresh agency-owned roster, never infer club membership from old CSVs.
        seen={};before=None
        for page in range(100):
            params={'ownerWalletAddress':wallet,'limit':25}
            if before is not None:params['beforePlayerId']=before
            batch=rows(get('/players',params))
            if not batch:out['agency_complete']=True;break
            fresh=[]
            for raw in batch:
                row=player(raw);pid=int(row['player_id'])
                if pid not in seen:seen[pid]=row;fresh.append(pid)
            if not fresh:raise ValueError('Roster pagination stalled')
            before=min(fresh);out['players']=list(seen.values());save();time.sleep(.3)
        out['completed_at']=now()
    except Exception as exc:out['errors'].append(str(exc)[:200])
    save()
    print(json.dumps({'clubs':len(out['clubs']),'agency_players':len(out['players']),'errors':out['errors'],'at':out.get('completed_at')}))
    if out['errors']:raise SystemExit(1)
if __name__=='__main__':main()
