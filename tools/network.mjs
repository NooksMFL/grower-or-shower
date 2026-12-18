import fs from 'node:fs'
const previous=JSON.parse(fs.readFileSync('network.json')),out={},sleep=ms=>new Promise(r=>setTimeout(r,ms))
import {execFileSync} from 'node:child_process'
async function get(path){
 await sleep(250)
 try{return JSON.parse(execFileSync('python',['-c',`import sys
exec(open('tools/mercs_scan.py').read().split('out={}')[0])
print(json.dumps(get(sys.argv[1])))`,path],{maxBuffer:8000000}).toString().split('\n')[1])}catch{return []}
}
const rows=x=>Array.isArray(x)?x:x?.data||x?.matches||x?.players||x?.competitions||[]
const pick=(o,s)=>Object.fromEntries(s.split(' ').map(k=>[k,o?.[k]]).filter(([,v])=>typeof v==='number'||typeof v==='string'&&!v.startsWith('0x')))
const competitions=await get('competitions')
console.log('Competition list',Object.keys(competitions).slice(0,5),competitions.errorText,rows(competitions).length)
const cups=rows(competitions).filter(x=>x.name==='Titans Cup'&&x.startingDate>=1797458400000).map(x=>x.id)
console.log('Cup',cups)
const match=m=>({...pick(m,'id startDate homeTeamName awayTeamName homeScore awayScore status'),comp:m.competition?.name,cid:m.competition?.id})
for(const id of [7,5567]){
 let d=out[id]={},s=await get('clubs/'+id+'/players')
 d.players=rows(s).map(x=>{let p=x.player||x;return {id:p.id,...pick(p.metadata||p,'firstName lastName age overall pace shooting passing dribbling defense physical goalkeeping height preferredFoot'),number:p.jerseyNumber,positions:p.metadata?.positions,nationalities:p.metadata?.nationalities}})
 d.games={}
 let table=await get('competitions/22384/standings?division=1')
 d.table=rows(table).map(x=>pick(x,'name rank points id'))
 let schedule=(await get('competitions/22384')).schedule
 const group=schedule.stages[0].groups[0]

 d.rounds=group.rounds.map(r=>r.matches.map(m=>pick(m,'id matchId homeClubId awayClubId homeId awayId home away startDate status homeScore awayScore')))
 d.updated=Date.now()
 d.archive=previous[id].archive||[]
 if(!d.archive.length){
 const seasons=Object.values(previous[id].stats).flat().filter(x=>x.club===previous[id].table.find(t=>t.clubId===id).name&&x.comp==='Diamond League'&&x.cid<22384)
 for(const cid of [...new Set(seasons.map(x=>x.cid))].sort((a,b)=>b-a).slice(0,18)){
 const comp=await get('competitions/'+cid)
 for(const gr of comp.schedule?.stages?.[0]?.groups||[])for(const r of gr.rounds||[])for(const m of r.matches||[])if([m.homeClubId,m.awayClubId].includes(id)&&m.status==='ENDED')d.archive.push(pick(m,'matchId homeClubId awayClubId startDate homeScore awayScore'))
 }
 }
 const club=await get('clubs/'+id)
 const detail=await get('matches/'+(id===7?3500792:3500810))
 console.log('detail',Object.keys(detail),Object.keys(detail.homeCoach||{}))
 d.cup=previous[id].cup||[]
 let cupId=cups[0]||Object.values(previous[id].stats).flat().find(x=>x.comp==='Titans Cup'&&x.date>=1797458400000)?.cid
 if(cupId){
 let comp=await get('competitions/'+cupId),games=[]
 for(let group of comp.schedule?.stages?.[0]?.groups||[])for(let round of group.rounds||[])for(let m of round.matches||[])if([m.homeClubId,m.awayClubId].includes(id)){
 let opp=await get('clubs/'+(m.homeClubId===id?m.awayClubId:m.homeClubId))
 if(opp.name)games.push({...pick(m,'matchId homeClubId awayClubId startDate status homeScore awayScore'),opponent:opp.name})
 }
 if(games.length)d.cup=games
 }
 const history=await get('clubs/'+id+'/history')
 d.record=history.record?pick(history.record,'wins draws losses cleanSheets goalsScored goalsConceded'):previous[id].record
 d.leaders=previous[id].leaders||{}
 for(const [k,v] of Object.entries({Goals:'topScorers',Assists:'topAssists',Saves:'topSaves',Appearances:'mostAppearances',Rating:'topRatings'}))if(history[v]?.allTime)d.leaders[k]=history[v].allTime.filter(x=>k!=='Rating'||x.appearances>=50).map(x=>[x.player.id,x.player.firstName+' '+x.player.lastName,x.value,x.appearances])
 d.games=JSON.parse(fs.readFileSync('network.json'))[id].games
 d.table=group.members.map(x=>({...pick(x,'clubId wins draws losses points goals goalsAgainst rank'),name:d.table.find(y=>y.id===x.clubId)?.name,form:x.lastMatches.map(m=>pick(m,'matchId homeScore awayScore opponentId startDate side'))}))
 if(!d.table.every(t=>t.name)||d.rounds.length!==22||d.players.length<11)throw Error('Incomplete snapshot')
 d.reports=previous[id].reports||{}
 d.moves=previous[id].moves||[]
 for(let [list,other,change] of [[d.players,previous[id].players,'Joined'],[previous[id].players,d.players,'Left']])for(let p of list)if(!other.some(q=>q.id===p.id))d.moves.push({at:d.updated,change,name:p.firstName+' '+p.lastName})
 d.growth=previous[id].growth||{}
 for(let p of d.players){let history=d.growth[p.id]??=[];if(history.at(-1)?.[1]!==p.overall)history.push([p.age,p.overall])}
 d.statsAt=previous[id].statsAt||0
 let update=d.updated-d.statsAt>86400000
 for(let m of [...d.table.find(x=>x.clubId===id).form,...d.cup.filter(m=>m.status==="ENDED")]){
 if(d.reports[m.matchId])continue;update=true;let r=await get('matches/'+m.matchId+'/report')
 if(r.home)d.reports[m.matchId]=['home','away'].map(side=>r[side].playersStats.map(x=>pick(x,'playerId position time goals assists rating shots shotsOnTarget saves passes goalsTimes yellowCards redCards xG')))
 }
 d.stats=JSON.parse(fs.readFileSync('network.json'))[id].stats
 if(update)d.statsAt=d.updated
 for(const p of update?d.players:[]){
 let a=rows(await get('players/'+p.id+'/competitions'))
 if(!Array.isArray(a)||!a.length)continue
 d.stats[p.id]=a.map(x=>({club:x.club?.name,comp:x.competition?.name,cid:x.competition?.id,date:x.competition?.startingDate,...pick(x,'season seasonId nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed'),...pick(x.stats,'nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed')}))

 }
}
if(!out[7].players.length||!out[5567].players.length)throw Error('No roster')
fs.writeFileSync('network.json',JSON.stringify(out))
// Snapshot request 2026-12-18T16Z
