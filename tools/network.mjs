import fs from 'node:fs'
const out={},sleep=ms=>new Promise(r=>setTimeout(r,ms))
import {execFileSync} from 'node:child_process'
async function get(path){
 await sleep(250)
 try{return JSON.parse(execFileSync('python',['-c',`import sys
exec(open('tools/mercs_scan.py').read().split('out={}')[0])
print(json.dumps(get(sys.argv[1])))`,path],{maxBuffer:8000000}).toString().split('\n')[1])}catch{return []}
}
const rows=x=>Array.isArray(x)?x:x?.data||x?.matches||x?.players||x?.competitions||[]
const pick=(o,s)=>Object.fromEntries(s.split(' ').map(k=>[k,o?.[k]]).filter(([,v])=>typeof v==='number'||typeof v==='string'&&!v.startsWith('0x')))
const match=m=>({...pick(m,'id startDate homeTeamName awayTeamName homeScore awayScore status'),comp:m.competition?.name,cid:m.competition?.id})
for(const id of [7,5567]){
 let d=out[id]={},s=await get('clubs/'+id+'/players')
 console.log(Object.keys(rows(s)[0]),Object.keys(rows(s)[0].metadata||{}));d.players=rows(s).map(x=>{let p=x.player||x;return {id:p.id,...pick(p.metadata||p,'firstName lastName age overall pace shooting passing dribbling defense physical goalkeeping height preferredFoot'),number:p.jerseyNumber,positions:p.metadata?.positions,nationalities:p.metadata?.nationalities}})
 d.games={}
 let table=await get('competitions/22384/standings?division=1')
 d.table=rows(table).map(x=>pick(x,'name rank points id'))
 let schedule=(await get('competitions/22384')).schedule
 const group=schedule.stages[0].groups[0]
 console.log('round',JSON.stringify(group.rounds[0].matches[0]).slice(0,550))
 d.rounds=group.rounds.map(r=>r.matches.map(m=>pick(m,'id matchId homeClubId awayClubId homeId awayId home away startDate status homeScore awayScore')))
 d.updated=Date.now()
 d.games=JSON.parse(fs.readFileSync('network.json'))[id].games
 d.table=group.members.map(x=>({...pick(x,'clubId wins draws losses points goals goalsAgainst rank'),name:d.table.find(y=>y.id===x.clubId)?.name,form:x.lastMatches.map(m=>pick(m,'matchId homeScore awayScore opponentId startDate side'))}))
 d.reports={}
 for(let m of d.table.find(x=>x.clubId===id).form){
 let r=await get('matches/'+m.matchId+'/report')
 if(r.home)d.reports[m.matchId]=['home','away'].map(side=>r[side].playersStats.map(x=>pick(x,'playerId position time goals assists rating shots shotsOnTarget saves passes goalsTimes yellowCards redCards xG')))
 }
 d.stats=JSON.parse(fs.readFileSync('network.json'))[id].stats
 for(const p of []){
 let a=rows(await get('players/'+p.id+'/competitions'))
 if(!Array.isArray(a))continue
 d.stats[p.id]=a.map(x=>({club:x.club?.name,comp:x.competition?.name,cid:x.competition?.id,date:x.competition?.startingDate,...pick(x,'season seasonId nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed'),...pick(x.stats,'nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed')}))
 if(p===d.players[0])console.log(Object.keys(a[0]||{}),Object.keys(a[0]?.stats||{}))
 }
}
if(!out[7].players.length||!out[5567].players.length)throw Error('No roster')
fs.writeFileSync('network.json',JSON.stringify(out))
