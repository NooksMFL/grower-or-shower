"""Streamlit Season 19 competition, isolated from all previous seasons."""
from pathlib import Path
import base64
import csv
import hmac
import html
import io
import json
import os
import sys
import requests
import streamlit as st
sys.path.insert(0,str(Path(__file__).resolve().parent))
import grower19 as g
import importlib
# Streamlit reruns the page but caches imported modules across GitHub deploys.
# Reload the small data module so updated UI and helpers stay in step.
importlib.reload(g)

st.set_page_config(page_title='Grower or Shower · Season 19',page_icon='🌱',layout='wide')
def setting(k):
    try:return str(st.secrets.get(k,os.getenv(k,'')))
    except (FileNotFoundError,st.errors.StreamlitSecretNotFoundError):return os.getenv(k,'')
def esc(x):return html.escape(str(x))
def stamp(x):
    if not x:return 'Waiting for first update'
    from datetime import datetime
    return datetime.fromisoformat(x).strftime('%d %b %Y · %H:%M GMT')
def delta(n):return '—' if n is None else ('+'+str(n) if n>0 else '±0' if n==0 else str(n))
def shown(n):return '—' if n is None else str(n)
def attribute(value,gain):return '<b>'+esc(shown(value))+'</b> '+badge(gain)
def matchline(r):
    stats=g.performance(r.get('records'))
    return ' · '.join(esc(shown(stats[k]))+' '+label for k,label in [('appearances','apps'),('goals','goals'),('assists','assists'),('average_rating','rating')])
def badge(n):
    cls='up' if n and n>0 else 'down' if n and n<0 else 'flat'
    return f'<span class="{cls}">{esc(delta(n))}</span>'
def download(label,name,text,mime):
    data=base64.b64encode(text.encode()).decode()
    st.markdown(f'<a class="save" href="data:{mime};base64,{data}" download="{name}">{esc(label)} ↓</a>',unsafe_allow_html=True)

st.html('''<style>
@import url('https://fonts.googleapis.com/css2?family=Barlow+Condensed:wght@600;700;800&family=Inter:wght@400;500;600;700&display=swap');
:root{color-scheme:dark} .stApp{background:#101216;color:#eef2f4;font-family:Inter,sans-serif}
[data-testid="stHeader"]{background:transparent} [data-testid="stSidebar"]{background:#181c23}
.block-container{padding-top:2rem;max-width:1500px} h1,h2,h3{font-family:'Barlow Condensed',sans-serif!important}
.hero{border:1px solid #343c45;border-radius:22px;padding:26px 30px;background:linear-gradient(110deg,#222033,#122d2c);margin-bottom:20px}
.eyebrow{font-size:12px;letter-spacing:3px;color:#5bf1d2;font-weight:700}.hero h1{font-size:clamp(38px,6vw,76px);line-height:1;margin:10px 0}.pink{color:#ff459b}.muted{color:#a6b2c2;font-size:13px}
.summary{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:22px}.pill{background:#1b2028;border:1px solid #303946;border-radius:12px;padding:12px 18px}.pill strong{color:#5bf1d2}
.scroll{overflow:auto;border:1px solid #303946;border-radius:14px;margin-bottom:20px}table{border-collapse:collapse;width:100%;white-space:nowrap;font-size:15px}th,td{padding:13px 15px;text-align:center;border-bottom:1px solid #2b333e}th{background:#242b35;color:#a8bbcc;font-size:12px;text-transform:uppercase}td:nth-child(2),td:nth-child(3),th:nth-child(2),th:nth-child(3){text-align:left}tbody tr:hover{background:#202831}a{color:#5bf1d2!important}
.up{color:#5bf1d2;font-weight:700}.down{color:#ff7c9f}.flat{color:#8e9baa}.face{width:52px;height:62px;object-fit:contain;vertical-align:middle;margin-right:12px}.identity{display:flex;align-items:center}.matchline{font-size:12px;color:#a6b2c2;line-height:1.8}.attr small{display:block;font-size:11px}.ovr-gain{font-size:34px;font-weight:800;line-height:1.1;color:#ff65ad}.score{font-size:18px;font-weight:800;color:#ff65ad}
.card{border:1px solid #343c45;border-radius:18px;background:#1b2028;padding:20px;margin-bottom:18px}.player{display:flex;align-items:center;gap:16px}.player img{width:80px;height:94px;object-fit:contain}.player h3{font-size:27px;margin:0}.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-top:16px}.stat{border-radius:9px;background:#11161e;padding:10px;text-align:center}.stat small{display:block;color:#a6b2c2;font-size:11px}.stat b{font-size:20px;margin-right:7px}.save{display:inline-block;padding:11px 16px;background:#232c38;border:1px solid #3d4c60;border-radius:9px;text-decoration:none;margin-bottom:12px}
[data-baseweb="tab"]{color:#b8c5d5!important}[data-baseweb="tab"][aria-selected="true"]{color:#ff459b!important}.stButton button,.stFormSubmitButton button{border-radius:10px} .empty{padding:40px 20px;background:#1b2028;border-radius:16px;text-align:center;border:1px dashed #4c596a}
</style>''')
st.html('<div class="hero"><div class="eyebrow">SEASON 19 · PLAYER DEVELOPMENT</div><h1>GROWER <span class="pink">OR</span> SHOWER</h1><p>Small gains. Big bragging rights.</p></div>')
repo=g.Repository(setting('GITHUB_TOKEN'))
@st.cache_data(ttl=60,show_spinner=False)
def saved(_token):return g.Repository(_token).load()
if st.button('Refresh results',icon='🔄'):saved.clear()
def freshness(snapshot):
    return max([snapshot.get('attempted_at') or '',snapshot.get('last_complete_at') or '']+[p.get('profile_at') or '' for p in snapshot.get('players',{}).values()])
previous=st.session_state.get('grower19_last_good')
try:
    state=saved(setting('GITHUB_TOKEN'))
    if previous and freshness(previous)>freshness(state):
        state=previous
        st.caption('Showing the newest results saved in this session while the feed catches up.')
    st.session_state.grower19_last_good=state
except (g.SavedDataError,requests.RequestException):
    if previous:
        state=previous
        st.warning('The latest refresh could not connect. Showing your last saved results with their original check times.')
    else:
        st.warning('Saved results are temporarily unavailable. Please refresh shortly; entries and starting values are safe.')
        st.stop()
rows=g.leaderboard(state)
latest=min((r.get('profile_at','') for r in rows),default=None)
st.html(f'<div class="summary"><div class="pill"><strong>{len(rows)}</strong> entrants</div><div class="pill">Player data: <strong>{esc(stamp(latest))}</strong></div><div class="pill">Six attributes · overall shown separately</div></div>')
if state.get('errors'):st.warning('The latest update did not finish. Previous values are retained for players still waiting; see each card’s check time.')
table,cards,rules,organise=st.tabs(['Leaderboard','Player cards','How it works','Organiser'])
with table:
    st.caption('Attributes show the current value followed by the gain. Match stats cover Season 19 league and cup only; a dash means not yet checked.')
    st.caption('Ranked by total change across pace, shooting, passing, dribbling, defence and physical. Equal totals share a place. Prize rules are awaiting confirmation.')
    if not rows:st.html('<div class="empty"><h2>A fresh start for Season 19</h2><p>Entries will appear here once the organiser adds the players.</p></div>')
    else:
        heads=['Place','Entrant','Player / match stats','Position','Age','OVR','OVR gain','Total gain','PAC','SHO','PAS','DRI','DEF','PHY']
        body=''
        for r in rows:
            p=r['profile'];d=r['gains']
            pid=r['player_id']
            identity=f'<div class="identity"><img class="face" src="https://d13e14gtps4iwl.cloudfront.net/players/v2/{pid}/photo.webp" alt="{esc(p["player"])}"><div><a target="_blank" rel="noopener" href="https://app.playmfl.com/players/{pid}">{esc(p["player"])}</a><div class="matchline">{matchline(r)}</div></div></div>'
            cells=[str(r['rank'] or '—'),esc(r['entrant']),identity,esc(p.get('positions') or '—'),esc(shown(p.get('age'))),str(p['overall']),f'<span class="ovr-gain">{esc(delta(d["overall"]))}</span>',f'<span class="score">{esc(delta(r["total"]))}</span>']+[attribute(p.get(f),d[f]) for f in g.ATTRS]
            body+='<tr>'+''.join('<td>'+x+'</td>' for x in cells)+'</tr>'
        st.html('<div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in heads)+'</tr></thead><tbody>'+body+'</tbody></table></div>')
        output=io.StringIO();w=csv.writer(output);w.writerow(['Place','Entrant','Player','Position','Age','OVR','OVR gain','Total gain']+[f.upper()+' current' for f in g.ATTRS]+[f.upper()+' gain' for f in g.ATTRS]+['Appearances','Goals','Assists','Minutes','Average rating'])
        for r in rows:
            match=g.performance(r.get('records'))
            w.writerow([r['rank'],r['entrant'],r['profile']['player'],r['profile'].get('positions'),r['profile'].get('age'),r['profile']['overall'],r['gains']['overall'],r['total']]+[r['profile'].get(f) for f in g.ATTRS]+[r['gains'][f] for f in g.ATTRS]+[match[k] for k in ('appearances','goals','assists','minutes','average_rating')])
        download('Download leaderboard','grower-or-shower-season19.csv',output.getvalue(),'text/csv')
with cards:
    if not rows:st.info('Player cards will appear when entries are added.')
    cols=st.columns(3)
    for i,r in enumerate(rows):
        p=r['profile'];d=r['gains'];pid=r['player_id']
        stats=''.join(f'<div class="stat"><small>{esc(label)}</small><b>{esc(p.get(f,"—"))}</b>{badge(d[f])}</div>' for f,label in zip(g.FIELDS,g.LABELS))
        with cols[i%3]:
            st.html(f'<div class="card"><div class="eyebrow">{esc(r["entrant"])}</div><div class="player"><img src="https://d13e14gtps4iwl.cloudfront.net/players/v2/{pid}/photo.webp" alt=""><div><h3>{esc(p["player"])}</h3><div class="muted">{esc(p.get("positions",""))} · {esc(shown(p.get("age")))} years · {esc(p.get("club", ""))}</div><div class="ovr-gain">{esc(delta(d["overall"]))} <small style="font-size:13px">OVR</small></div><span class="score">{esc(delta(r["total"]))} total attributes</span></div></div><div class="stats">{stats}</div><div class="matchline">Season 19 league + cup<br>{matchline(r)}<br>{esc(shown(g.performance(r.get("records"))["minutes"]))} minutes · Checked {esc(stamp(r.get("records_at")))}</div><p class="muted">Starting values saved: {esc(stamp(r["baseline_at"]))}<br>Player checked: {esc(stamp(r.get("profile_at")))}</p></div>')
with rules:
    st.markdown('''### Follow the growth
Each player starts with a saved set of attributes. The leaderboard adds their changes in **pace, shooting, passing, dribbling, defence and physical**. Overall rating is shown separately and is not counted again.

Players with the same total share a place. Negative changes are included. Starting values stay fixed during updates.

### Season 19 entries
This is a new competition. Season 18 entrants and results have not been carried across. Starting values are captured when the organiser adds an entry; the exact time appears on its card.

**Entry deadline, final scoring date, eligibility and prizes still need to be confirmed.** Until then, this is a live growth table, with no automatic prize awards.

### Updates
Updates are requested hourly. Hosting and MFL delays can affect the actual time; always use the check time shown on the page. Saved results remain available if MFL is busy.''')
with organise:
    password=setting('ORGANISER_PASSWORD') or setting('ADMIN_PASSWORD')
    if not password:
        st.info('Organiser access is not configured yet. Add ORGANISER_PASSWORD and GITHUB_TOKEN in Streamlit’s Secrets settings. Public results remain available.')
    else:
        if not st.session_state.get('grower19_admin'):
            with st.form('login19'):
                typed=st.text_input('Organiser password',type='password')
                if st.form_submit_button('Unlock'):
                    if hmac.compare_digest(typed,password):st.session_state.grower19_admin=True;st.rerun()
                    else:st.error('Password not recognised.')
        else:
            if st.button('Lock organiser area'):st.session_state.grower19_admin=False;st.rerun()
            st.subheader('Add an entry')
            st.caption('This saves the player’s current attributes as their fixed starting values. Check the player carefully before adding.')
            with st.form('entry19'):
                entrant=st.text_input('Entrant name',max_chars=60)
                link=st.text_input('MFL player link or number')
                submit=st.form_submit_button('Add entry & save starting values')
            if submit:
                try:
                    with st.spinner('Checking player and saving entry…'):
                        pid=g.player_id(link);fresh,rev=repo.read_for_edit();p=g.fetch_player(pid)
                        updated=g.add_entry(fresh,entrant,pid,p);repo.save(updated,rev)
                    saved.clear();st.success('Entry saved. Refresh results to see it in the table.')
                except (g.SavedDataError,g.MFLError,ValueError,requests.RequestException) as exc:
                    st.error(str(exc) if not isinstance(exc,requests.RequestException) else 'Connection failed. Please retry; saved entries are safe.')
            st.subheader('Update players')
            if st.button('Scan all players now'):
                try:
                    repo.request_sync();st.success('Update requested. Allow a few minutes, then refresh results. Check the saved time to confirm completion.')
                except (g.SavedDataError,requests.RequestException) as exc:st.error(str(exc) if isinstance(exc,g.SavedDataError) else 'Could not request the update.')
            st.subheader('Keep a backup')
            download('Download Season 19 backup','grower-season19-backup.json',json.dumps(state,ensure_ascii=False,indent=2),'application/json')
            st.caption('GitHub also keeps every saved version. Starting values cannot be edited or reset from this page.')

