import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {validate,evaluate} from "../web/js/ext/simulation/reference.mjs";
import {session,save,load,digest} from "../web/js/ext/simulation/session.mjs";
import {sourceRecord,edgeSources} from "../web/js/ext/simulation/experiments.mjs";
import {webcrypto} from "node:crypto";
globalThis.crypto??=webcrypto;
const base=new URL("../web/js/ext/simulation/",import.meta.url);
for(const [id,normal,closed,limited] of [["s04-hirtshals-ferries",[225,195],[null,195],[285,195]],["s04-frederikshavn-gothenburg",[210],[null],[270]],["s04-oresund-ferry",[20],[null],[80]]]){
 const raw=readFileSync(new URL(id+".json",base),"utf8"),s=JSON.parse(raw),before=JSON.stringify(s);
 validate(s);
 for(const [phase,costs] of [["baseline",normal],["closed",closed],["limited",limited],["restored",normal]])assert.deepEqual(evaluate(s,phase).destinations.map(d=>d.cost_min),costs);
 for(const n of s.nodes)assert.equal(sourceRecord(s,n).municipality,n.municipality_id);
 for(const e of s.edges){const refs=edgeSources(s,e);assert.equal(refs[0].id,e.source_flow_id);assert.match(refs[1].url,/^https:/);}
 const actions=[{type:"close"},{type:"limited_service"},{type:"restore"}],hash=await digest(raw);
 assert.deepEqual(await load(s,hash,await save(s,hash,actions)),session(s,actions));
 assert.equal(JSON.stringify(s),before);
}
console.log("S04: three additional source-linked scenarios validated.");
