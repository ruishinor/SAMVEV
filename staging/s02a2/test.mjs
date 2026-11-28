import {readFileSync} from "node:fs";
import {runFixtures,evaluate} from "../s02a/reference.mjs";
const load=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),"utf8"));
const {scenarios}=load("scenarios.json"),{fixtures}=load("fixtures.json");
if(scenarios.length!==fixtures.length) throw Error("fixture count mismatch");
let total=0;
for(const s of scenarios){const f=fixtures.find(f=>f.scenario_id===s.id);if(!f)throw Error("missing fixture "+s.id);const count=runFixtures(s,f);total+=count;console.log(s.id+": passed "+count+" assertions");for(const phase of ["baseline","closed","limited","restored"])console.log(JSON.stringify(evaluate(s,phase)));}
console.log("Passed "+total+" assertions across "+scenarios.length+" scenarios");
