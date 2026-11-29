import {readFileSync} from "node:fs";
import {webcrypto} from "node:crypto";
globalThis.crypto ??= webcrypto;
import {runFixtures} from "../web/js/ext/simulation/reference.mjs";
import {session,save,load,canonical,digest} from "../web/js/ext/simulation/session.mjs";
import assert from "node:assert/strict";
const cases=[];
const fixtures=JSON.parse(readFileSync(new URL("./fixtures/s02-transport.json",import.meta.url),"utf8"));
let total=0;
for(const f of fixtures){
 const raw=readFileSync(new URL("../web/js/ext/simulation/"+f.scenario_id+".json",import.meta.url),"utf8"),s=JSON.parse(raw),hash=await digest(raw);
 total+=runFixtures(s,f);
 for(const c of f.cases){
  const commands=c.actions.map(type=>({type})),live=session(s,commands),document=await save(s,hash,commands);
  assert.equal(live.state.phase,c.phase);
  assert.deepEqual(await load(s,hash,document),live);
  cases.push({scenario:s.id,document,live:{state:live.state,commands:live.commands,events:live.events},result:live.result});
  await assert.rejects(load(s,hash,{...document,state_sha256:"0".repeat(64)}));
  await assert.rejects(load(s,"f".repeat(64),document));
 }
}
if(process.argv.includes("--json"))console.log(JSON.stringify(cases));
else console.log("Passed "+total+" reference assertions; transport session round trips and rejected corrupt/incompatible saves.");
