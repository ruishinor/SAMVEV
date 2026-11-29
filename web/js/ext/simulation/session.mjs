import {validate, applyAction, evaluate} from "./reference.mjs";
export const MAX_ACTIONS = 256;
const exact = (v, keys) => v && typeof v === "object" && !Array.isArray(v) && Object.keys(v).length===keys.length && keys.every(k=>Object.hasOwn(v,k));
export function canonical(v) {
  if (Array.isArray(v)) return "["+v.map(canonical).join(",")+"]";
  if (v && typeof v === "object") return "{"+Object.keys(v).sort().map(k=>JSON.stringify(k)+":"+canonical(v[k])).join(",")+"}";
  return JSON.stringify(v).replace(/[\u007f-\uffff]/g,c=>"\\u"+c.charCodeAt(0).toString(16).padStart(4,"0"));
}
export async function digest(text) {
  return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",new TextEncoder().encode(text))), b=>b.toString(16).padStart(2,"0")).join("");
}
export function session(s, commands=[]) {
  validate(s);
  if (!Array.isArray(commands)||commands.length>MAX_ACTIONS||commands.some(c=>!exact(c,["type"])||typeof c.type!=="string")) throw Error("Invalid command list");
  let phase=s.initial_phase;
  const events=[{sequence:0,type:"initialized",phase}];
  for (const c of commands) {phase=applyAction(s,phase,c.type);events.push({sequence:events.length,type:c.type,phase});}
  const actions=commands.map(c=>({type:c.type}));
  return {state:{version:1,scenario_id:s.id,phase,step:actions.length},commands:actions,events,result:evaluate(s,phase)};
}
export async function save(s, identity, commands) {
  const live=session(s,commands);
  return {version:2,model:"bounded-connectivity/v1",inputs:{baseline:{id:s.baseline_source_revision,sha256:identity},scenario:{id:s.id,sha256:identity},seed:0},commands:live.commands,state_sha256:await digest(canonical(live.state))};
}
export async function load(s,identity,document) {
  if (!exact(document,["version","model","inputs","commands","state_sha256"])||document.version!==2||document.model!=="bounded-connectivity/v1") throw Error("Unsupported transport save");
  // Check fixed input shapes before canonicalization or replay. Keep v2 wire identity unchanged.
  const inputs=document.inputs;
  if(!exact(inputs,["baseline","scenario","seed"])||!exact(inputs.baseline,["id","sha256"])||!exact(inputs.scenario,["id","sha256"])||inputs.baseline.id!==s.baseline_source_revision||inputs.scenario.id!==s.id||inputs.baseline.sha256!==identity||inputs.scenario.sha256!==identity||inputs.seed!==0||typeof document.state_sha256!=="string"||!/^[a-f0-9]{64}$/.test(document.state_sha256))throw Error("Incompatible scenario or corrupt replay");
  const expected=await save(s,identity,document.commands);
  if(document.state_sha256!==expected.state_sha256) throw Error("Incompatible scenario or corrupt replay");
  return session(s,document.commands);
}
