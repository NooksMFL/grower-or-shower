"""Responsive results: compact expandable rows on phones, full desktop table."""
from html import escape
import grower19 as g

def esc(value):return escape(str(value))
def shown(value):return '—' if value is None else str(value)
def delta(value):return '—' if value is None else f'+{value}' if value>0 else '±0' if value==0 else str(value)
def badge(value):
    cls='up' if value and value>0 else 'down' if value and value<0 else 'flat'
    return f'<span class="{cls}">{esc(delta(value))}</span>'
def matches(row):
    stats=g.performance(row.get('records'))
    return ' · '.join(esc(shown(stats[k]))+' '+label for k,label in [('appearances','apps'),('goals','goals'),('assists','assists'),('average_rating','rating')])

CSS='''<style>
.desktop-results .scroll{max-width:100%}.mobile-results{display:none}
.mobile-results details{border:1px solid #343e4d;border-radius:12px;margin:8px 0;background:#19212b;overflow:hidden}
.mobile-results summary{display:grid;grid-template-columns:24px 42px minmax(0,1fr) 58px;gap:9px;align-items:center;list-style:none;padding:13px 10px;cursor:pointer}
.mobile-results summary::-webkit-details-marker{display:none}.mobile-results .rank{font-size:16px;font-weight:800;color:#abb9cc}
.mobile-results .portrait{width:42px;height:52px;object-fit:contain}.mobile-results .who{min-width:0}.mobile-results .entrant{font-weight:750;font-size:15px;overflow-wrap:anywhere}.mobile-results .name{font-size:12px;color:#becbdc;overflow-wrap:anywhere;line-height:1.3;margin:3px 0}.mobile-results .meta{font-size:10px;color:#a9b9c9;line-height:1.4;overflow-wrap:anywhere}.mobile-results .gain{text-align:right;color:#ff65ad;font-size:29px;font-weight:800;line-height:1}.mobile-results .gain small{display:block;font-size:9px;color:#adbbce;font-weight:600;margin-top:5px}.mobile-results .gain em{display:block;font-size:11px;font-weight:500;color:#acb9ca;font-style:normal;margin-top:7px}
.mobile-results .expanded{padding:0 12px 13px;border-top:1px solid #343e4d}.mobile-results .mini-stats{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px;margin-top:10px}.mobile-results .mini{background:#101720;border-radius:7px;padding:8px 4px;text-align:center;font-size:12px}.mobile-results .mini small{display:block;font-size:9px;color:#a5b3c6;margin-bottom:4px}.mobile-results .match-info{font-size:11px;color:#b7c5d5;line-height:1.6;margin-top:9px;overflow-wrap:anywhere}
@media(max-width:760px){.desktop-results{display:none!important}.mobile-results{display:block}.block-container{padding:1rem .65rem!important}.hero{padding:17px!important;border-radius:14px}.hero h1{font-size:37px!important}.hero p{font-size:12px;margin-bottom:0}.eyebrow{font-size:10px;letter-spacing:2px}.summary{gap:6px;margin-bottom:12px}.pill{font-size:10px;padding:8px!important}.card{padding:12px}.player h3{font-size:23px} [data-baseweb="tab"]{font-size:11px;padding-left:4px;padding-right:4px}[data-baseweb="tab-list"]{gap:10px!important} }
</style>'''

def leaderboard_html(rows):
    heads=['Place','Entrant','Player / match stats','Position','Age','OVR','OVR gain','Total gain','PAC','SHO','PAS','DRI','DEF','PHY']
    desktop=[];mobile=[]
    for row in rows:
        p=row['profile'];d=row['gains'];pid=row['player_id'];rank=shown(row['rank']);name=esc(p['player']);entrant=esc(row['entrant']);photo=f'https://d13e14gtps4iwl.cloudfront.net/players/v2/{pid}/photo.webp';link=f'https://app.playmfl.com/players/{pid}'
        identity=f'<div class="identity"><img class="face" src="{photo}" alt=""><div><a target="_blank" rel="noopener" href="{link}">{name}</a><div class="matchline">{matches(row)}</div></div></div>'
        cells=[rank,entrant,identity,esc(p.get('positions') or '—'),esc(shown(p.get('age'))),esc(shown(p.get('overall'))),f'<span class="ovr-gain">{esc(delta(d["overall"]))}</span>',f'<span class="score">{esc(delta(row["total"]))}</span>']+[f'<b>{esc(shown(p.get(f)))}</b> '+badge(d[f]) for f in g.ATTRS]
        desktop.append('<tr>'+''.join('<td>'+x+'</td>' for x in cells)+'</tr>')
        attrs=''.join(f'<div class="mini"><small>{label}</small><b>{esc(shown(p.get(f)))}</b> {badge(d[f])}</div>' for f,label in zip(g.ATTRS,g.LABELS[1:]))
        mobile.append(f'<details><summary><span class="rank">{rank}</span><img class="portrait" src="{photo}" alt=""><div class="who"><div class="entrant">{entrant}</div><div class="name">{name}</div><div class="meta">{esc(p.get("positions") or "—")} · {esc(shown(p.get("age")))}y · {esc(shown(p.get("overall")))} OVR</div></div><div class="gain">{esc(delta(d["overall"]))}<small>OVR GAIN</small><em>{esc(delta(row["total"]))} attrs</em></div></summary><div class="expanded"><div class="mini-stats">{attrs}</div><div class="match-info">Season 19 · {matches(row)}<br><a target="_blank" rel="noopener" href="{link}">View player ↗</a></div></div></details>')
    return CSS+'<div class="desktop-results"><div class="scroll"><table><thead><tr>'+''.join('<th>'+x+'</th>' for x in heads)+'</tr></thead><tbody>'+''.join(desktop)+'</tbody></table></div></div><div class="mobile-results">'+''.join(mobile)+'</div>'
