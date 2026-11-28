import fs from "node:fs";
import assert from "node:assert/strict";
const read=p=>JSON.parse(fs.readFileSync(new URL(p,import.meta.url),"utf8"));
function build(rows,sources,infra,existing){
 const nodes={},flows=[],audit={},pairs=new Set(),airport=new Map(infra.airports.map(a=>[a.id,a]));
 const oldPairs=new Set(existing.flows.filter(f=>f.category==="aviation"&&f.origin.startsWith("airport:")&&f.destination.startsWith("airport:")).map(f=>[f.origin,f.destination].sort().join("|")));
 for(const [table,label,a,b,value] of rows){
  const s=sources[table];if(!s||s.period!=="2024"||s.unit_scale!==1||typeof label!=="string"||!label||a===b||!Number.isSafeInteger(value)||value<=0)throw Error("Invalid source row");
  const ids=[a,b].map(x=>"airport:"+x),key=ids.slice().sort().join("|");
  if(pairs.has(key)||oldPairs.has(key))throw Error("Duplicate airport pair "+key);pairs.add(key);
  for(const c of [a,b]){
   const n=airport.get(c);if(!n||!["NO","SE","DK"].includes(n.country)||!Number.isFinite(n.x)||!Number.isFinite(n.y))throw Error("Unknown airport "+c);
   nodes["airport:"+c]=existing.nodes["airport:"+c]??{name:n.name,kind:"airport",city:n.cbsa,x:n.x,y:n.y,country:n.country};
  }
  if(table.includes("T3.1")&&[a,b].some(c=>airport.get(c).country!=="SE"))throw Error("Swedish domestic scope");
  if(table.includes("T6")&&([a,b].some(c=>airport.get(c).country!=="NO")||value<=250000))throw Error("Norwegian domestic threshold");
  if(table.includes("T3.3")&&airport.get(a).country===airport.get(b).country)throw Error("International scope");
  flows.push({id:`${table}:${a}:${b}:2024`,origin:ids[0],destination:ids[1],value,unit:s.unit,directed:false,category:"aviation",table});
  audit[table]=(audit[table]??0)+1;
 }
 if(Object.values(audit).reduce((a,b)=>a+b,0)!==rows.length||audit["TRAFIKANALYS-2025-6-T3.1"]!==10||audit["TRAFIKANALYS-2025-6-T3.3"]!==2||audit["AVINOR-SAMFUNNSNYTTE-T6"]!==11)throw Error("Unexpected coverage");
 return {schema:1,period:"2024",nodes,flows,tables:Object.fromEntries(Object.entries(sources).map(([k,v])=>[k,{...v,note:v.note+" "+v.direction_note}])),audit,files:[]};
}
const rows=read("./source-rows.json"), manifest=read("./manifest.json"), infra=read("../../web/data/infrastructure.json"), existing=read("../../web/data/transport.json");
const packet=build(rows,manifest.sources,infra,existing);
if(process.argv.includes("--write")) fs.writeFileSync(new URL("./observations.json",import.meta.url),JSON.stringify(packet,null,2)+"\n");
else assert.deepEqual(packet,read("./observations.json"));
for(const bad of [[...rows,rows[0]],rows.slice(1),rows.map((r,i)=>i===0?[...r.slice(0,4),-1]:r),rows.map((r,i)=>i===0?[r[0],r[1],"FAKE",r[3],r[4]]:r)]) assert.throws(()=>build(bad,manifest.sources,infra,existing));
assert.equal(packet.flows.find(f=>f.origin==="airport:ESSA"&&f.destination==="airport:ESPA").value,902338);
assert.equal(packet.flows.find(f=>f.origin==="airport:ENGM"&&f.destination==="airport:ENBR").value,1798341);
assert.equal(packet.flows.find(f=>f.origin==="airport:ESSA"&&f.destination==="airport:EKCH").value,1299382);
console.log("Verified "+packet.flows.length+" observations, "+Object.keys(packet.nodes).length+" airports and four rejection fixtures");
