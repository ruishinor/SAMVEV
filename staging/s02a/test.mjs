import {readFileSync} from "node:fs";
import {runFixtures,evaluate,replay} from "./reference.mjs";
const load=name=>JSON.parse(readFileSync(new URL(name,import.meta.url),"utf8"));
const scenario=load("scenario.json"),fixtures=load("fixtures.json");
console.log("Passed "+runFixtures(scenario,fixtures)+" assertions");
for(const c of fixtures.cases.slice(0,5))console.log(JSON.stringify(evaluate(scenario,replay(scenario,c.actions))));
