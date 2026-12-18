import fs from 'node:fs'
const out={},sleep=ms=>new Promise(r=>setTimeout(r,ms))
async function get(path){
 await sleep(280)
 try{const r=await fetch('https://api.playmfl.com/'+path,{headers:{Accept:'application/json',Origin:'https://app.playmfl.com',Referer:'https://app.playmfl.com/'},signal:AbortSignal.timeout(13000)})
 console.log(path,r.status)
 if(r.ok)return await r.json()}catch{}
 return []
}
const rows=x=>Array.isArray(x)?x:x?.data||x?.matches||x?.players||x?.competitions||[]
const pick=(o,s)=>Object.fromEntries(s.split(' ').map(k=>[k,o?.[k]]).filter(([,v])=>typeof v==='number'||typeof v==='string'&&!v.startsWith('0x')))
const match=m=>({...pick(m,'id startDate homeTeamName awayTeamName homeScore awayScore status'),comp:m.competition?.name,cid:m.competition?.id})
for(const id of [7,5567]){
 let d=out[id]={},s=await get('clubs/'+id+'/players')
 d.players=rows(s).map(x=>{let p=x.player||x;return {id:p.id,...pick(p.metadata||p,'firstName lastName age overall pace shooting passing dribbling defense physical goalkeeping height preferredFoot'),number:x.number||p.number}})
 d.games={}
 for(const path of ['matches?clubId='+id+'&limit=50','clubs/'+id+'/matches','clubs/'+id+'/schedule','matches/feed?clubId='+id+'&limit=25','matches?competitionId=22384&limit=50','competitions/22384/matches']){
 let a=await get(path),b=rows(a);if(!Array.isArray(b))continue
 d.games[path]=b.filter(m=>m.competition?.id===22384||[m.homeSquad?.club?.id,m.awaySquad?.club?.id].includes(id)).map(match)
 console.log(Object.keys(a).slice(0,3),b.length)
 }
 d.stats={}
 for(const p of d.players){
 let a=rows(await get('players/'+p.id+'/competitions'))
 if(!Array.isArray(a))continue
 d.stats[p.id]=a.map(x=>({club:x.club?.name,comp:x.competition?.name,cid:x.competition?.id,date:x.competition?.startingDate,...pick(x,'season seasonId appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed'),...pick(x.stats,'appearances matches matchesPlayed goals assists saves cleanSheets rating averageRating minutesPlayed')}))
 if(p===d.players[0])console.log(Object.keys(a[0]||{}),Object.keys(a[0]?.stats||{}))
 }
}
fs.writeFileSync('network.json',JSON.stringify(out))