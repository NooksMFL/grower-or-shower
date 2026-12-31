"""Season 19 data and transport. Never reads or writes Season 18 data."""
from __future__ import annotations
import base64
import copy
import json
import os
import re
import time
from datetime import datetime, timezone
import requests

FIELDS = ('overall', 'pace', 'shooting', 'passing', 'dribbling', 'defense', 'physical')
ATTRS = FIELDS[1:]
LABELS = ('Overall', 'Pace', 'Shooting', 'Passing', 'Dribbling', 'Defence', 'Physical')
REPO = 'NooksMFL/grower-or-shower'
BRANCH = 'season19-live'
PATH = 'season19/live/grower.json'
API = 'https://api.github.com/repos/' + REPO
HEADERS = {'Accept':'application/json', 'Origin':'https://app.playmfl.com', 'Referer':'https://app.playmfl.com/', 'User-Agent':'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36'}

class SavedDataError(RuntimeError): pass
class MFLError(RuntimeError): pass

def now(): return datetime.now(timezone.utc).isoformat()
def empty(): return {'version':1,'season':19,'players':{},'errors':[], 'last_complete_at':None}
def validate(value):
    if not isinstance(value,dict) or value.get('season')!=19 or value.get('version')!=1 or not isinstance(value.get('players'),dict):
        raise SavedDataError('Saved Season 19 data could not be verified. Nothing has been overwritten.')
    for pid,row in value['players'].items():
        if str(row.get('player_id'))!=pid or not row.get('entrant') or not complete(row.get('baseline',{})):
            raise SavedDataError('An entry has invalid starting values. Restore a verified backup before editing.')
    return value

def complete(p):
    return all(isinstance(p.get(f),(int,float)) and not isinstance(p[f],bool) and 0<=p[f]<=100 for f in FIELDS)

def player_id(value):
    text=str(value).strip()
    m=re.fullmatch(r'(?:https://app\.playmfl\.com/players/)?([1-9]\d*)(?:/history)?/?',text)
    if not m: raise ValueError('Enter a player number or an MFL player link.')
    return int(m.group(1))

def profile(payload,pid):
    for _ in range(4):
        if not isinstance(payload,dict): break
        child=next((payload[k] for k in ('data','player','item') if isinstance(payload.get(k),dict)),None)
        if child is None: break
        payload=child
    if not isinstance(payload,dict): raise MFLError('MFL returned an unreadable player.')
    m=payload.get('metadata') or {}; sources=[m,payload]
    sources += [x[k] for x in (m,payload) for k in ('attributes','stats') if isinstance(x.get(k),dict)]
    values={}
    aliases={'overall':('overall','overallRating','ovr','OVR'),'defense':('defense','defending','DEF'),'physical':('physical','physicality','PHY')}
    for f in FIELDS:
        values[f]=next((s[k] for s in sources for k in aliases.get(f,(f,{'pace':'PAC','shooting':'SHO','passing':'PAS','dribbling':'DRI'}.get(f,''))) if isinstance(s.get(k),(int,float)) and not isinstance(s[k],bool) and 0<=s[k]<=100),None)
    if not complete(values): raise MFLError('MFL returned incomplete attributes. Saved values have been kept.')
    name=m.get('name') or payload.get('name') or ' '.join(str(m.get(k) or payload.get(k) or '') for k in ('firstName','lastName')).strip()
    if not name: raise MFLError('MFL returned no player name.')
    pos=m.get('positions') or payload.get('positions') or m.get('position') or payload.get('position') or ''
    if isinstance(pos,list): pos=' / '.join(map(str,pos))
    club=payload.get('currentClub') or payload.get('club') or (payload.get('activeContract') or {}).get('club') or {}
    age=m.get('age',payload.get('age'))
    age=int(age) if isinstance(age,(int,float)) and not isinstance(age,bool) and 0<age<100 else None
    return {'player_id':pid,'player':name,'age':age,'positions':str(pos),'club':club.get('name','') if isinstance(club,dict) else str(club),**values}

def fetch_player(pid):
    try:
        r=requests.get('https://api.playmfl.com/players/'+str(pid),headers=HEADERS,timeout=(8,25))
        if r.status_code==429: raise MFLError('MFL is busy. Please wait before trying again; saved players are safe.')
        if not r.ok: raise MFLError('MFL could not load this player (HTTP '+str(r.status_code)+'). Saved data is safe.')
        return profile(r.json(),pid)
    except (requests.RequestException,ValueError): raise MFLError('MFL could not be reached. Saved data is safe.') from None

def fetch_records(pid):
    try:
        r=requests.get('https://api.playmfl.com/players/'+str(pid)+'/competitions',headers=HEADERS,timeout=(8,25))
        if not r.ok:raise MFLError('Match stats could not load (HTTP '+str(r.status_code)+'). Previous stats are retained.')
        data=r.json()
        for _ in range(4):
            if isinstance(data,list):return data
            if not isinstance(data,dict):break
            data=next((data[k] for k in ('data','items','results','competitions','playerCompetitions') if k in data),None)
        raise MFLError('MFL returned unreadable match stats. Previous stats are retained.')
    except (requests.RequestException,ValueError):raise MFLError('Match stats could not be reached. Previous stats are retained.') from None

def performance(records):
    if records is None:return dict.fromkeys(('appearances','goals','assists','minutes','average_rating'))
    totals={'appearances':0,'goals':0,'assists':0,'minutes':0,'average_rating':None}
    rating=0; rated=0
    for row in records:
        c=row.get('competition') or {}; season=c.get('season') or {}
        season=season.get('name',season.get('number')) if isinstance(season,dict) else season
        if str(season).strip().lower() not in ('19','season 19'):continue
        if c.get('type') not in ('LEAGUE','CUP') or re.search(r'friendly|pre.?season|arena',str(c.get('name','')),re.I):continue
        a=row.get('stats') or {};apps=a.get('nbMatches')
        if not isinstance(apps,(int,float)) or apps<0 or int(apps)!=apps:raise MFLError('MFL returned incomplete appearances. Previous stats are retained.')
        totals['appearances']+=int(apps)
        for field in ('goals','assists'):
            value=a.get(field)
            if value is None or not isinstance(value,(int,float)) or value<0:totals[field]=None
            elif totals[field] is not None:totals[field]+=value
        value=a.get('time')
        # MFL competition time is seconds, not minutes.
        if not isinstance(value,(int,float)) or value<0:totals['minutes']=None
        elif totals['minutes'] is not None:totals['minutes']+=value/60
        avg=a.get('averageRating',a.get('avgRating'))
        total_rating=a.get('rating')
        if apps and isinstance(avg,(int,float)) and 0<=avg<=10:rating+=avg*apps;rated+=apps
        elif apps and isinstance(total_rating,(int,float)) and 0<=total_rating<=10*apps:rating+=total_rating;rated+=apps
    if rated and rated==totals['appearances']:totals['average_rating']=round(rating/rated,2)
    if totals['minutes'] is not None:totals['minutes']=round(totals['minutes'])
    return totals

def add_entry(state,entrant,pid,p):
    result=copy.deepcopy(validate(state)); entrant=entrant.strip()
    if not entrant or len(entrant)>60: raise ValueError('Use an entrant name between 1 and 60 characters.')
    if str(pid) in result['players']: raise ValueError('That player is already entered.')
    if any(r['entrant'].casefold()==entrant.casefold() for r in result['players'].values()): raise ValueError('That entrant already has a player.')
    if p.get('player_id')!=pid or not complete(p): raise ValueError('A complete matching player profile is required.')
    at=now();result['players'][str(pid)]={'player_id':pid,'entrant':entrant,'profile':p,'profile_at':at,'baseline':{f:p[f] for f in FIELDS},'baseline_at':at}
    return result

def gains(row):
    p,b=row.get('profile',{}),row['baseline']
    return {f:p[f]-b[f] if isinstance(p.get(f),(int,float)) else None for f in FIELDS}

def leaderboard(state):
    rows=[]
    for row in state['players'].values():
        d=gains(row);total=sum(d[f] for f in ATTRS) if all(d[f] is not None for f in ATTRS) else None
        rows.append({**row,'gains':d,'total':total})
    rows.sort(key=lambda r:(r['gains']['overall'] is None, -(r['gains']['overall'] or 0), r['total'] is None, -(r['total'] or 0), r['entrant'].casefold()))
    previous=None;rank=0
    for i,r in enumerate(rows,1):
        if r['gains']['overall'] is None or r['total'] is None:r['rank']=None;continue
        score=(r['gains']['overall'],r['total'])
        if score!=previous:rank=i
        r['rank']=rank;previous=score
    return rows

def collect(state,fetch=fetch_player,delay=.6,fetch_matches=None):
    result=copy.deepcopy(validate(state));result['attempted_at']=now();result['errors']=[]
    for pid,row in result['players'].items():
        try:
            p=fetch(int(pid))
            if not complete(p) or p.get('player_id')!=int(pid):raise MFLError('Incomplete player response; previous values retained.')
            row['profile']=p;row['profile_at']=now()
            if fetch_matches:
                if delay:time.sleep(delay)
                records=fetch_matches(int(pid)); performance(records)
                row['records']=records;row['records_at']=now()
        except MFLError as exc:
            result['errors'].append({'entrant':row['entrant'],'message':str(exc)})
            # Stop on any public API failure, avoiding rate-limit retry storms.
            break
        if delay:time.sleep(delay)
    if not result['errors']:result['last_complete_at']=now()
    return result

class Repository:
    def __init__(self,token=''):
        self.session=requests.Session();self.session.headers['Accept']='application/vnd.github+json'
        if token:self.session.headers['Authorization']='Bearer '+token
    def load(self,public_fallback=True):
        # Keep writes on the authoritative API; display may use the public CDN
        # when a Streamlit token expires or the shared API quota is exhausted.
        try:
            r=self.session.get(API+'/contents/'+PATH,params={'ref':BRANCH},headers={'Accept':'application/vnd.github.raw+json'},timeout=(6,12))
            if r.ok:return validate(r.json())
        except (requests.RequestException,ValueError,SavedDataError):
            pass
        if public_fallback:
            sources=[
                (API+'/contents/'+PATH,{'ref':BRANCH},{'Accept':'application/vnd.github.raw+json'}),
                ('https://raw.githubusercontent.com/'+REPO+'/'+BRANCH+'/'+PATH,None,{'Cache-Control':'no-cache'}),
            ]
            for url,params,headers in sources:
                try:
                    # Never forward organiser credentials to public fallbacks.
                    r=requests.get(url,params=params,headers=headers,timeout=(6,12))
                    if r.ok:return validate(r.json())
                except (requests.RequestException,ValueError,SavedDataError):
                    continue
        raise SavedDataError('Saved results could not be reached. Please retry shortly; entries and starting values are safe.')
    def revision(self):
        r=self.session.get(API+'/git/ref/heads/'+BRANCH,timeout=30)
        if not r.ok:raise SavedDataError('Could not check the latest saved revision.')
        return r.json()['object']['sha']
    def save(self,state,expected):
        validate(state)
        # Commit and compare-and-swap the branch: a concurrent sync cannot erase an entry.
        r=self.session.get(API+'/git/commits/'+expected,timeout=30);self.check(r)
        tree=r.json()['tree']['sha']
        r=self.session.post(API+'/git/trees',json={'base_tree':tree,'tree':[{'path':PATH,'mode':'100644','type':'blob','content':json.dumps(state,ensure_ascii=False,separators=(',',':'))}]},timeout=30);self.check(r)
        r=self.session.post(API+'/git/commits',json={'message':'Save Season 19 Grower or Shower','tree':r.json()['sha'],'parents':[expected]},timeout=30);self.check(r)
        # Non-force update rejects a concurrent non-descendant head.
        r=self.session.patch(API+'/git/refs/heads/'+BRANCH,json={'sha':r.json()['sha'],'force':False},timeout=30)
        if r.status_code in (409,422):raise SavedDataError('Another update finished first. Refresh and try again; your changes were not saved.')
        self.check(r)
    @staticmethod
    def check(r):
        if not r.ok:raise SavedDataError('Could not save to GitHub (HTTP '+str(r.status_code)+'). Please retry. No credentials are shown.')
    def read_for_edit(self):
        before=self.revision();state=self.load(public_fallback=False);after=self.revision()
        if before!=after:raise SavedDataError('An update is running. Please retry in a moment.')
        return state,after
    def request_sync(self):
        r=self.session.post(API+'/actions/workflows/grower19.yml/dispatches',json={'ref':'main'},timeout=30)
        self.check(r)

def main():
    repo=Repository(os.environ['GITHUB_TOKEN']);state,rev=repo.read_for_edit()
    if not state['players']:
        print('Season 19 is ready for new entrants. No players imported from previous seasons.');return
    result=collect(state,fetch_matches=fetch_records);repo.save(result,rev)
    print('Season 19 saved:',len(result['players']),'players;',len(result['errors']),'notices.')

if __name__=='__main__':main()










# Requested refresh: 2026-12-31 09:20:13 UTC
