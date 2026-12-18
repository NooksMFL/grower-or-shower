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
 console.log(Object.keys(rows(s)[0]),Object.keys(rows(s)[0].metadata||{}));d.players=rows(s).map(x=>{let p=x.player||x;return {id:p.id,...pick(p.metadata||p,'firstName lastName age overall pace shooting passing dribbling defense physical goalkeeping height preferredFoot'),number:x.number||p.number}})
 d.games={}
 for(const path of ['matches?clubId='+id,'matches?clubId='+id+'&limit=50&page=2','matches?clubId='+id+'&limit=50&order=DESC','matches?clubId='+id+'&limit=50&sort=DESC','competitions/22384','competitions/22384/standings','matches?competitionId=22384','matches?competitionIds=22384&limit=50']){
 let a=await get(path),b=rows(a);console.log(path,a.errorText||Object.keys(a).slice(0,25),b.length)
 if(Array.isArray(b)&&b.length){d.games[path]=b.map(match);console.log(b[0].id,b.at(-1).id)}
 if(a.errorText===undefined&&path.includes('page=')&&b.length&&id===7)console.log('page',b[0].id)
 }
 d.stats={}
 for(const p of d.players){
 let a=rows(await get('players/'+p.id+'/competitions'))
 if(!Array.isArray(a))continue
 d.stats[p.id]=a.map(x=>({club:x.club?.name,comp:x.competition?.name,cid:x.competition?.id,date:x.competition?.startingDate,...pick(x,'season seasonId nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed'),...pick(x.stats,'nbMatches goalsConceded wins losses draws time appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed')}))
 if(p===d.players[0])console.log(Object.keys(a[0]||{}),Object.keys(a[0]?.stats||{}))
 }
}
if(!out[7].players.length||!out[5567].players.length)throw Error('No roster')
fs.writeFileSync('network.json',JSON.stringify(out))