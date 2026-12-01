import {mountPassenger} from "./passenger-ui.mjs";
import { projectRouteGeometry, distanceToPolyline } from "./route-geometry.mjs";
import { projectionFrom, lonLatToMap } from "../../util/geo.js";
const CATALOG = [{"id":"s02a-bornholm-ferry-closure","title":"Bornholm: a ferry connection closes"},{"id":"s02a2-oslo-tromso-flight","title":"Oslo–Tromsø: direct flight connection closes"},{"id":"s02a2-oslo-bergen-rail","title":"Bergensbanen: through service interrupted"},{"id":"s02a2-oslo-stockholm-rail","title":"Oslo–Stockholm: through service interrupted"},{"id":"s04-hirtshals-ferries","title":"Hirtshals: two Norway ferry connections"},{"id":"s04-frederikshavn-gothenburg","title":"Frederikshavn–Göteborg: ferry closure"},{"id":"s04-oresund-ferry","title":"Helsingør–Helsingborg: ferry closure"}];
const names={baseline:"Normal service",closed:"Closed",limited:"Limited service",restored:"Restored"};
const colors={baseline:"#80ddd0",closed:"#ff9b91",limited:"#ffd17a",restored:"#b6f29a"};
const make=(tag,txt,host)=>{const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(host)host.append(e);return e;};
const btn=(host,txt,fn)=>{const b=make("button",txt,host);b.type="button";b.className="chip";b.addEventListener("click",fn);return b;};
const cost=v=>v===null?"No path in model":v+" min";
const introductions={
  "s02a-bornholm-ferry-closure":"See how closing the ferry between Rønne and Ystad changes the connections from Bornholm.",
  "s02a2-oslo-tromso-flight":"See what happens to the available connections when the direct flight between Oslo and Tromsø is interrupted.",
  "s02a2-oslo-bergen-rail":"Explore how an interruption on the railway between Oslo and Bergen changes the available connections.",
  "s02a2-oslo-stockholm-rail":"Explore how an interruption on the railway between Oslo and Stockholm changes the available connections."
};
export function install(app) {
  let dock,scenario,identity,live,positions,selected,model,math,experiments,experimentUI,networkUI,timedUI,experimentState,advanced,loader,request=0,active=false,currentId=CATALOG[0].id,frameOnLoad=true;
  const storage="nordicciv.simulation.v1";
  const projection=projectionFrom(app.data.world);
  let status,body,scrollArea,chooser,workspaceNav,replay=null,replayTimer=null,replayView=null;
  let workspace='guided';
  const workspaces=[['guided','Exercise'],['experiments','Experiments'],['history','History & saves'],['sources','Method & sources']];
  const drafts=new Map();
  const baselines=new WeakMap();
  function baselineFor(s){if(!baselines.has(s))baselines.set(s,math.evaluate(s,"baseline"));return baselines.get(s);}
  const samePath=(a,b)=>JSON.stringify(a||[])===JSON.stringify(b||[]);
  function pathOutcome(before,after){
    if(after.cost_min===null)return "No path in selected network";
    if(before.cost_min===null)return "Path available";
    const delta=after.cost_min-before.cost_min,changed=!samePath(before.path_edge_ids,after.path_edge_ids);
    return (changed?"Different path":"Same path")+(delta===0?" · same model cost":" · "+(delta>0?"+":"")+delta+" min");
  }
  function previewChanged(){
    const p=experimentState?.preview;
    if(experimentState)experimentState.passengerPreview=null;
    report(p?"Map preview only · period "+p.period+" · "+names[p.phase]:"What-if scenario · "+names[live.state.phase]);
    render();app.requestDraw();
  }
  function park(){
    if(!scenario||!live)return;
    experimentState.viewEpoch=(experimentState.viewEpoch||0)+1;
    advanced?.remove();
    drafts.set(scenario.id,{scenario,identity,live,positions,selected,experimentState,advanced});
  }
  function cancelLoad(){loader?.abort();loader=null;}
  function resetPreview(){if(experimentState){experimentState.preview=null;experimentState.passengerPreview=null;}const input=advanced?.querySelector('[data-experiment-preview]');if(input)input.value='';}
  function attachAdvanced(){
    if(!advanced){advanced=make('section',null);advanced.className='simulation-advanced';experimentUI.mountExperiment(advanced,scenario,identity,experimentState,previewChanged);networkUI.mountNetwork(advanced,scenario,identity,experimentState);timedUI.mountTimed(advanced,scenario,identity,experimentState);mountPassenger(advanced,scenario,identity,experimentState,p=>{if(!active||replay)return;if(p){experimentState.preview=null;const input=advanced?.querySelector("[data-experiment-preview]");if(input)input.value="";}experimentState.passengerPreview=p;app.requestDraw();});}
    if(advanced.parentNode!==dock)dock.append(advanced);
    advanced.hidden=!!replay||workspace!=='experiments';
  }
  function showDraft(frameMap,restored){
    report((restored?'Exercise draft restored · ':'What-if scenario · ')+names[live.state.phase]);render();if(frameMap)frame();app.requestDraw();app.hash.soon();
  }
  function discard(){if(!scenario||!window.confirm('Discard this exercise draft and its unsaved settings? Saved copies on this device will stay available.'))return;const id=scenario.id;clearReplay();park();drafts.delete(id);scenario=null;live=null;positions=null;selected=null;experimentState=null;advanced=null;choose(id,false);}
  function clearReplay(){clearTimeout(replayTimer);replayTimer=null;replay=null;replayView=null;}
  function displayed(){return replayView||live;}
  function refreshReplay(){replayView=replay?model.session(scenario,live.commands.slice(0,replay.index)):null;report(replay?"Watching recorded actions":"What-if scenario · "+names[live.state.phase]);render();app.requestDraw();}
  function advanceReplay(){if(!replay)return;replay.index=Math.min(live.commands.length,replay.index+1);if(replay.index===live.commands.length)replay.playing=false;refreshReplay();}
  function scheduleReplay(){clearTimeout(replayTimer);replayTimer=null;if(!replay?.playing)return;replayTimer=setTimeout(()=>{advanceReplay();scheduleReplay();},1000);}
  function beginReplay(){if(!live?.commands.length)return;workspace='guided';clearReplay();resetPreview();replay={index:0,playing:false};refreshReplay();body.querySelector('[data-sim-focus="replay-step"]')?.focus();}
  function finishReplay(){clearReplay();refreshReplay();workspaceNav?.querySelector('[data-sim-view="guided"]')?.focus();}
  const stylesheet=document.createElement("link");stylesheet.rel="stylesheet";stylesheet.href=new URL("lab.css",import.meta.url);document.head.append(stylesheet);
  const button=app.ui.addTopButton({id:"btn-simulation",icon:"Σ",label:"Simulate",title:"Open Simulation Lab",onClick:()=>app.setMode(app.mode==="simulation"?null:"simulation")});
  const mobileNav=document.getElementById("mobile-nav");
  const mobileButton=mobileNav?make("button",null,mobileNav):null;
  if(mobileButton){const more=mobileNav.querySelector("#mobile-more");if(more)mobileNav.insertBefore(mobileButton,more);mobileButton.type="button";mobileButton.setAttribute("aria-label","Open Simulation Lab");const glyph=make("span","Σ",mobileButton);glyph.setAttribute("aria-hidden","true");mobileButton.append("Simulate");mobileButton.onclick=()=>app.setMode(app.mode==="simulation"?null:"simulation");}
  const report=t=>{if(status)status.textContent=t;};
  const isCurrent=(token)=>active&&request===token;
  const activeGeometry=()=>experimentState?.schematic?null:experimentState?.routeGeometry;
  function displayPosition(id){return activeGeometry()?.anchors.get(id)||positions.get(id);}
  function edgePoints(e){return activeGeometry()?.edges.get(e.id)||[displayPosition(e.from),displayPosition(e.to)];}
  function frame(){if(!positions?.size)return;const p=[...positions.keys()].map(displayPosition);for(const points of activeGeometry()?.edges.values()||[])p.push(...points);app.fitBounds(Math.min(...p.map(n=>n.x))-15,Math.min(...p.map(n=>n.y))-15,Math.max(...p.map(n=>n.x))+15,Math.max(...p.map(n=>n.y))+15,{maxScale:6});}
  async function choose(id,frameMap=true) {
    if(!CATALOG.some(c=>c.id===id))return;
    if(scenario?.id===id&&live){chooser.value=id;if(frameMap)frame();return;}
    clearReplay();park();cancelLoad();const token=++request;currentId=id;scenario=null;live=null;positions=null;selected=null;experimentState=null;advanced=null;
    body.replaceChildren();chooser.value=id;resetScroll();report("Loading exercise…");app.requestDraw();
    const draft=drafts.get(id);
    if(draft){({scenario,identity,live,positions,selected,experimentState,advanced}=draft);drafts.delete(id);showDraft(frameMap,true);return;}
    const controller=new AbortController();loader=controller;
    try{
      [model,math,experiments,experimentUI,networkUI,timedUI]=await Promise.all([import("./session.mjs"),import("./reference.mjs"),import("./experiments.mjs"),import("./experiment-ui.mjs"),import("./network-ui.mjs"),import("./timed-ui.mjs")]);
      const response=await fetch(new URL(id+".json",import.meta.url),{signal:controller.signal});if(!response.ok)throw Error("Scenario data unavailable");
      const raw=await response.text(),s=JSON.parse(raw),hash=await model.digest(raw);
      math.validate(s);if(s.id!==id)throw Error("Scenario identity mismatch");
      const coords=new Map();
      for(const n of s.nodes){
        if(!app.cityById.has(n.municipality_id))throw Error("Municipality not in current map: "+n.municipality_id);
        const p=s.geography.coordinate_system.startsWith("EPSG:4326")?lonLatToMap(projection,n.x,n.y):{x:n.x,y:n.y};
        if(!p||!Number.isFinite(p.x)||!Number.isFinite(p.y)||p.x<0||p.y<0||p.x>app.data.world.width||p.y>app.data.world.height)throw Error("Invalid map position: "+n.id);
        coords.set(n.id,p);
      }
      let routeGeometry=null;
      if(id==="s02a2-oslo-bergen-rail")try{
        const res=await fetch(new URL("geometry-oslo-bergen-rail.json",import.meta.url),{signal:controller.signal});
        if(res.ok&&Number(res.headers.get("Content-Length")||0)<=65536){const raw=await res.text();if(raw.length<=65536)routeGeometry=projectRouteGeometry(JSON.parse(raw),s,coords,p=>lonLatToMap(projection,p[0],p[1]),app.data.world);}
      }catch{ /* Geometry is optional; preserve the original scenario and schematic fallback. */ }
      if(!isCurrent(token))return;
      scenario=s;identity=hash;positions=coords;live=model.session(s);experimentState={open:false,config:null,result:null,viewEpoch:0,routeGeometry,schematic:false};showDraft(frameMap,false);
    }catch(e){if(isCurrent(token)&&!controller.signal.aborted){report(e.message);btn(body,"Retry",()=>choose(id));}}finally{if(loader===controller)loader=null;}
  }
  function update(commands){if(!scenario)return;clearReplay();try{live=model.session(scenario,commands);resetPreview();report("What-if scenario · "+names[live.state.phase]);render();app.requestDraw();}catch(e){report(e.message);}}
  function select(kind,id){selected={kind,id};workspace='guided';render();app.requestDraw();}
  function applyWorkspace(){
    for(const p of body.querySelectorAll('[data-sim-view-panel]'))p.hidden=p.dataset.simViewPanel!==workspace;
    if(advanced)advanced.hidden=!!replay||workspace!=='experiments';
    for(const b of workspaceNav.querySelectorAll('[data-sim-view]')){b.setAttribute('aria-pressed',String(b.dataset.simView===workspace));b.disabled=!!replay&&b.dataset.simView!=='guided';}
  }
  function resetScroll(){dock.scrollTop=0;scrollArea.scrollTop=0;}
  function switchWorkspace(id){if(replay||!workspaces.some(([key])=>key===id))return;workspace=id;applyWorkspace();resetScroll();}
  function panel(id){const p=make('section',null,body);p.dataset.simViewPanel=id;p.className='simulation-view';return p;}
  function render(){
    if(!active||!scenario||!live)return;
    const focus=document.activeElement?.dataset?.simFocus;
    body.replaceChildren();
    const s=scenario,view=displayed(),out=view.result,baseline=baselineFor(s),preview=experimentState.preview;
    const guided=panel('guided');
    make("h3",s.title,guided);
    make("p",introductions[s.id]||"Explore how changes to selected services affect the available connections.",guided);
    const origin=s.nodes.find(n=>n.id===s.geography.origin);
    const nodeName=id=>s.nodes.find(n=>n.id===id)?.name||id;
    const eventEdge=s.edges.find(e=>e.id===s.event.edge_id);
    make("p","From "+(origin?.name||"Selected location")+" · "+out.destination_count+" selected destinations. Changed connection: "+nodeName(eventEdge.from)+" – "+nodeName(eventEdge.to)+".",guided);
    const dates=[...new Set([...(s.provenance.sources||[]),...(s.provenance.operator?[s.provenance.operator]:[])].map(x=>x.accessed).filter(Boolean))];
    const periods=[...new Set(s.edges.map(e=>e.source_period).filter(Boolean))];
    make("p","Scenario assumptions, not live service conditions. Actual service availability and capacity are unavailable here. Estimated model costs in minutes; "+(dates.length?"source references checked "+dates.join(", "):"source date unavailable")+(periods.length?"; observed traffic period "+periods.join(", ")+" (not capacity)":"")+".",guided);
    const traced=activeGeometry();
    make("p",traced?"This is a what-if scenario. Lines follow a published scheduled service pattern, not recorded travel. Model costs and closure assumptions are unchanged.":"This is a what-if scenario. Lines show schematic connections, not actual travel routes.",guided);
    if(experimentState.routeGeometry){const toggle=btn(guided,"Schematic view",()=>{experimentState.schematic=!experimentState.schematic;render();app.requestDraw();});toggle.dataset.simFocus="route-view";toggle.setAttribute("aria-pressed",String(!!experimentState.schematic));if(traced){const p=make("p","Entur AS · F4 · scheduled 1 December 2026 · simplified to 50 m · ",guided);const a=make("a","NLOD 2.0",p);a.href="https://data.norge.no/nlod/en/2.0";a.target="_blank";a.rel="noopener noreferrer";}}
    const legend=make("p","Map: solid = unchanged or restored; short dashes = closed; long dashes = limited; dots = new path segment; × = no path to a selected destination. "+(traced?"Traced lines show a published scheduled pattern.":"Lines are schematic."),guided);
    legend.className="simulation-note";legend.dataset.simulationLegend="";
    if(preview){
      const p=make("p","Map only: experiment period "+preview.period+" · "+names[preview.phase]+" · "+nodeName(preview.destination)+" · "+cost(experimentState.result?.comparison?.[preview.phase]?.cost_min??null)+". The guided exercise comparison remains unchanged.",body);
      p.dataset.simulationPreviewNotice="";
    }
    const actions=make("div",null,guided);actions.className="chips simulation-actions";
    if(replay){
      const controls=make("section",null,guided);controls.className="simulation-replay";controls.setAttribute("aria-label","Replay controls");
      const progress=make("p","Replay: step "+replay.index+" of "+live.commands.length+" · "+names[view.state.phase],controls);progress.setAttribute("role","status");
      const row=make("div",null,controls);row.className="chips";
      const step=btn(row,"Step",()=>{replay.playing=false;clearTimeout(replayTimer);advanceReplay();});step.dataset.simFocus="replay-step";step.disabled=replay.index===live.commands.length;
      const play=btn(row,replay.playing?"Pause":"Play",()=>{replay.playing=!replay.playing;refreshReplay();scheduleReplay();});play.dataset.simFocus="replay-play";play.disabled=replay.index===live.commands.length;
      const start=btn(row,"Replay from start",()=>{replay.index=0;replay.playing=false;clearTimeout(replayTimer);refreshReplay();});start.dataset.simFocus="replay-reset";
      const end=btn(row,"Return to current scenario",finishReplay);end.dataset.simFocus="replay-end";
      make("p","Replay follows your recorded actions. It does not advance real time or change your saved scenario.",controls);
    }
    if(!replay)for(const action of math.legalActions(s,live.state.phase)){
      const b=btn(actions,s.actions[action],()=>update(action==="restart"?[]:[...live.commands,{type:action}]));b.dataset.simAction=action;b.dataset.simFocus=action;
      if(action!=="restart"&&live.commands.length>=model.MAX_ACTIONS)b.disabled=true;
    }
    btn(actions,"Frame map",frame);
    // Keep primary controls before the longer explanatory material.
    guided.insertBefore(actions,guided.children[2]||null);
    const comparison=make("section",null,guided);comparison.className="simulation-comparison";
    guided.insertBefore(comparison,actions.nextSibling);
    make("h4","Compare with normal service",comparison);
    make("p","Guided exercise: "+names[view.state.phase]+(replay?" · recorded step "+replay.index+" of "+live.commands.length:" · no simulated clock")+". "+({baseline:"No restriction applied.",closed:"The assumed closure remains in effect.",limited:"Partial service is assumed; normal service has not resumed.",restored:"Normal service is assumed restored."}[view.state.phase]),comparison);
    const summary=make("p",baseline.reachable_count+"/"+baseline.destination_count+" → "+out.reachable_count+"/"+out.destination_count +" selected destinations reachable",comparison);
    summary.className="simulation-result-summary";summary.dataset.simulationConsequence="";summary.setAttribute("aria-live","polite");
    make("p","Only the listed destinations and connections are included, not regional accessibility.",guided);
    const list=make("ul",null,guided);
    for(const d of out.destinations){const row=make("li",null,list),n=s.nodes.find(n=>n.id===d.id),b=baseline.destinations.find(x=>x.id===d.id);
      const destButton=btn(row,n.name,()=>select("node",n.id));destButton.dataset.simFocus="destination:"+n.id;destButton.setAttribute("aria-pressed",String(selected?.kind==="node"&&selected.id===n.id));make("span"," "+cost(b.cost_min)+" → "+cost(d.cost_min),row);
      const outcome=make("div",pathOutcome(b,d),row);outcome.dataset.simulationPathOutcome=n.id;
      if(d.path_edge_ids?.length){const labels=d.path_edge_ids.map(id=>{const e=s.edges.find(e=>e.id===id);return e.connection_type==="transfer"?"assumed transfer ("+e.baseline_cost_min+" min)":s.nodes.find(n=>n.id===e.from).name+" – "+s.nodes.find(n=>n.id===e.to).name;});make("div","Path: "+labels.join(" · "),row);}
    }
    for(const threshold of s.metrics.thresholds_min)make("p","Within "+threshold+" min: "+baseline.within_min[threshold]+" → "+out.within_min[threshold]+" of "+out.destination_count+" selected destinations",guided);
    make("p",s.metrics.cost_meaning,guided);
    make("h4","Inspect connections and locations",guided);
    const edges=make("div",null,guided);edges.className="chips";
    const edgeLabel=e=>s.nodes.find(n=>n.id===e.from).name+" – "+s.nodes.find(n=>n.id===e.to).name;
    for(const e of s.edges){const b=btn(edges,edgeLabel(e),()=>select("edge",e.id));b.dataset.simFocus="edge:"+e.id;b.setAttribute("aria-pressed",String(selected?.kind==="edge"&&selected.id===e.id));}
    for(const n of s.nodes.filter(n=>!n.physical_node_id)){const b=btn(edges,n.name,()=>select("node",n.id));b.dataset.simFocus="node:"+n.id;b.setAttribute("aria-pressed",String(selected?.kind==="node"&&selected.id===n.id));}
    if(selected?.kind==="node"){const n=s.nodes.find(n=>n.id===selected.id);make("p",n.name+" · "+n.municipality_id+" · "+n.kind,guided);const ref=experiments.sourceRecord(s,n);make("p","Source identity: "+ref.kind+" · "+ref.id,guided);if(ref.path)make("p",ref.path,guided);btn(guided,"Explore municipality",()=>{const id=n.municipality_id;app.setMode(null);app.selectCity(id);});if(ref.url){const link=make("a","Coordinate source",guided);link.href=ref.url;link.target="_blank";link.rel="noopener noreferrer";}}
    if(selected?.kind==="edge"){const e=s.edges.find(e=>e.id===selected.id),a=math.activeEdges(s,view.state.phase).find(x=>x.id===e.id);make("p","Exercise state: "+edgeLabel(e)+" · "+cost(e.baseline_cost_min)+" → "+(a?cost(a.cost_min):"Closed"),guided);make("p",activeGeometry()?.edges.has(e.id)?"Published scheduled service pattern; visual only, not a physical routing graph.":"Schematic service connection; not physical routing topology.",guided);for(const ref of experiments.edgeSources(s,e)){make("p",ref.kind+(ref.id?" · "+ref.id:""),guided);if(ref.url){const link=make("a",ref.publisher||"Service reference",guided);link.href=ref.url;link.target="_blank";link.rel="noopener noreferrer";}}}
    const historyPanel=panel('history');
    const history=make("details",null,historyPanel);history.open=experimentState.historyOpen??true;history.addEventListener("toggle",()=>{if(history.isConnected)experimentState.historyOpen=history.open;});make("summary","What happened ("+view.events.length+")",history);const log=make("ol",null,history);
    for(const e of view.events)make("li",e.sequence+" · "+(e.type==="initialized"?"Scenario started":s.actions[e.type]||e.type)+" · "+names[e.phase],log);
    if(!replay){
    const persistence=make("div",null,historyPanel);persistence.className="chips";
    btn(persistence,"Save locally",async()=>{const token=request,snapshot=live;try{const d=await model.save(s,identity,snapshot.commands);localStorage.setItem(storage+":"+s.id,model.canonical(d));if(isCurrent(token))report(live===snapshot?"Exercise saved on this device.":"Earlier exercise state saved; your newer changes are still in the draft.");}catch(e){if(isCurrent(token))report("Save failed: "+e.message);}}).dataset.simFocus="save";
    btn(persistence,"Load saved",async()=>{const token=request,snapshot=live;try{const raw=localStorage.getItem(storage+":"+s.id);if(!raw||raw.length>65536)throw Error("No compatible saved exercise");const restored=await model.load(s,identity,JSON.parse(raw));if(isCurrent(token)){if(live===snapshot)update(restored.commands);else report("Exercise changed while loading; your draft was kept.");}}catch(e){if(isCurrent(token))report("Load failed: "+e.message);}}).dataset.simFocus="load";
    const replayButton=btn(persistence,"Replay",beginReplay);replayButton.disabled=!live.commands.length;replayButton.dataset.simFocus="replay-start";
    btn(persistence,"Export save",async()=>{const token=request;try{const d=await model.save(s,identity,live.commands);if(!isCurrent(token))return;const url=URL.createObjectURL(new Blob([model.canonical(d)],{type:"application/json"}));const a=make("a",null,document.body);a.href=url;a.download=s.id+".json";a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){if(isCurrent(token))report("Export failed: "+e.message);}});
    const importLabel=make("label","Import save",historyPanel),input=make("input",null,importLabel);input.type="file";input.id="simulation-import-save";input.name="simulation-import-save";input.accept=".json,application/json";input.addEventListener("change",async()=>{const token=request,snapshot=live;try{const file=input.files[0];if(!file||file.size>65536)throw Error("Invalid or oversized save");const loaded=await model.load(s,identity,JSON.parse(await file.text()));if(isCurrent(token)){if(live===snapshot)update(loaded.commands);else report("Exercise changed while importing; your draft was kept.");}}catch(e){if(isCurrent(token))report("Import failed: "+e.message);}});
    }
    if(!replay){make("p","Restart resets exercise actions. Discard also clears unsaved analysis settings; saved copies stay on this device.",historyPanel);btn(historyPanel,"Discard exercise draft",discard).dataset.simFocus="discard";}
    const sourcesPanel=panel('sources');
    const details=make("details",null,sourcesPanel);details.open=experimentState.sourcesOpen??true;details.addEventListener("toggle",()=>{if(details.isConnected)experimentState.sourcesOpen=details.open;});make("summary","Sources and assumptions",details);
    for(const a of s.assumptions)make("p",a,details);
    make("p","Source revision: "+s.baseline_source_revision,details);
    const seen=new Set();function sources(v){if(!v||typeof v!=="object")return;if(typeof v.url==="string"&&/^https:\/\//.test(v.url)&&!seen.has(v.url)){seen.add(v.url);const p=make("p",null,details),a=make("a",v.publisher||v.id||v.file||v.url,p);a.href=v.url;a.target="_blank";a.rel="noopener noreferrer";if(v.description||v.note)make("span"," — "+(v.description||v.note),p);}for(const x of Object.values(v))sources(x);}
    sources(s.provenance);
    attachAdvanced();applyWorkspace();
    if(focus){const candidate=[...body.querySelectorAll("[data-sim-focus]")].find(el=>el.dataset.simFocus===focus&&!el.disabled&&el.getClientRects().length);const next=candidate||[...body.querySelectorAll("[data-sim-focus=\"replay-end\"], [data-sim-action]:not(:disabled)")].find(el=>el.getClientRects().length)||workspaceNav.querySelector(`[data-sim-view="${workspace}"]`)||status;next.focus({preventScroll:true});}
  }
  function enter(){
    active=true;workspace="guided";button?.setAttribute("aria-pressed","true");mobileButton?.setAttribute("aria-pressed","true");app.nordic?.toggle(false);app.clearSelection();
    dock=app.ui.dock("left",{width:390,label:"Simulation Lab"});dock.classList.add("simulation-dock");dock.replaceChildren();
    const h=make("header",null,dock);make("h2","Simulation Lab",h);btn(h,"Return to Explore",()=>{app.setMode(null);(mobileButton?.getClientRects().length?mobileButton:button)?.focus();});
    const label=make("label","Exercise ",h);label.className="simulation-chooser";chooser=make("select",null,label);chooser.id="simulation-exercise";chooser.name="simulation-exercise";
    for(const c of CATALOG){const o=make("option",c.title,chooser);o.value=c.id;}chooser.addEventListener("change",()=>choose(chooser.value));
    workspaceNav=make("nav",null,h);workspaceNav.className="simulation-workspaces";workspaceNav.setAttribute("aria-label","Simulation workspace");
    for(const [id,title] of workspaces){const b=btn(workspaceNav,title,()=>switchWorkspace(id));b.dataset.simView=id;b.setAttribute("aria-pressed",String(id===workspace));}
    scrollArea=make("div",null,dock);scrollArea.className="simulation-scroll";
    status=make("p",null,scrollArea);status.className="simulation-status";status.setAttribute("role","status");status.tabIndex=-1;body=make("section",null,scrollArea);body.className="simulation-body";
    choose(currentId,frameOnLoad);frameOnLoad=true;
  }
  function exit(){clearReplay();park();cancelLoad();active=false;request++;scenario=null;live=null;positions=null;selected=null;experimentState=null;advanced=null;button?.setAttribute("aria-pressed","false");mobileButton?.setAttribute("aria-pressed","false");dock?.classList.remove("simulation-dock");app.ui.undock("left");app.requestDraw();}
  app.registerMode("simulation",{enter,exit});
  app.simulation={get active(){return active;},get state(){return live?structuredClone(live.state):null;},get replay(){return replay?{...replay,phase:displayed().state.phase}:null;},get result(){return live?structuredClone(live.result):null;},get selection(){return selected?{...selected}:null;},get experiment(){return experimentState?.result?structuredClone(experimentState.result):null;},get networkAnalysis(){return experimentState?.networkResult?structuredClone(experimentState.networkResult):null;},get allocation(){return experimentState?.allocationResult?structuredClone(experimentState.allocationResult):null;},get timedExperiment(){return experimentState?.timedResult?structuredClone(experimentState.timedResult):null;},get timedSensitivity(){return experimentState?.timedSensitivity?structuredClone(experimentState.timedSensitivity):null;},get experimentPreview(){return experimentState?.preview?structuredClone(experimentState.preview):null;},get passengerPreview(){return experimentState?.passengerPreview?{period:experimentState.passengerPreview.period,dispatched:experimentState.passengerPreview.row.dispatched,waiting:experimentState.passengerPreview.row.waiting}:null;},get positions(){return positions?Object.fromEntries([...positions].map(([k,v])=>[k,{...v}])):null;},get routeGeometry(){const g=activeGeometry();return g?{edges:Object.fromEntries([...g.edges].map(([k,v])=>[k,v.map(p=>({...p}))])),anchors:Object.fromEntries([...g.anchors].map(([k,v])=>[k,{...v}]))}:null;}};
  app.hash.register("simulation",{get:()=>active?currentId:null,set(id){if(!id){if(active)app.setMode(null);return;}if(!CATALOG.some(c=>c.id===id))return;frameOnLoad=!app.hash.value("at");if(active)choose(id,frameOnLoad);else {currentId=id;app.setMode("simulation");}}});
  function screen(cam,n){const p=displayPosition(n);return cam.toScreenSurface(p.x,p.y);}
  function edgeScreenPoints(cam,e){return edgePoints(e).map(p=>cam.toScreenSurface(p.x,p.y));}
  app.registerOverlay({id:"simulation",z:125,space:"screen",draw(ctx,cam){
    if(!active||!scenario||!positions||!live)return;
    const passenger=experimentState?.passengerPreview;
    if(passenger&&!replay){const {graph,row,period}=passenger,points=new Map(graph.nodes.map(n=>[n.id,lonLatToMap(projection,n.x,n.y)]));
      for(const e of graph.edges){if(e.connection_type==="transfer")continue;const a=points.get(e.from),b=points.get(e.to),used=row.edges.find(x=>x.id===e.id)?.used??0,lim=row.edges.find(x=>x.id===e.id)?.limit??0;const p=cam.toScreenSurface(a.x,a.y),q=cam.toScreenSurface(b.x,b.y);ctx.beginPath();ctx.moveTo(...p);ctx.lineTo(...q);ctx.strokeStyle="#18292e";ctx.lineWidth=7;ctx.stroke();ctx.strokeStyle=lim===0?"#ff9b91":used>0?"#80ddd0":"#c5c5c5";ctx.lineWidth=used>0?4:2;ctx.setLineDash(lim===0?[6,6]:used>0?[]:[2,5]);ctx.stroke();ctx.setLineDash([]);}
      for(const n of graph.nodes.filter(n=>!n.id.endsWith("-rail"))){const p=points.get(n.id),[x,y]=cam.toScreenSurface(p.x,p.y);ctx.beginPath();ctx.arc(x,y,6,0,Math.PI*2);ctx.fillStyle="#e8e8dc";ctx.fill();ctx.strokeStyle="#18292e";ctx.lineWidth=2;ctx.stroke();ctx.font="600 12px system-ui";ctx.lineWidth=4;ctx.strokeText(n.name,x+9,y-8);ctx.fillStyle="#f4f6ee";ctx.fillText(n.name,x+9,y-8);}
      const area=app.visibleArea(),label="Passenger preview · period "+period+" · dispatched "+row.dispatched+" · waiting "+row.waiting;ctx.font="600 12px system-ui";ctx.fillStyle="#18292e";ctx.fillRect(area.x0+8,area.y0+8,Math.min(area.x1-area.x0-16,ctx.measureText(label).width+16),26);ctx.fillStyle="#f4f6ee";ctx.fillText(label,area.x0+16,area.y0+25,Math.max(20,area.x1-area.x0-32));return;
    }
    const s=scenario,view=displayed(),preview=experimentState?.preview,phase=preview?.phase||view.state.phase,base=baselineFor(s);
    const previewCost=preview?experimentState.result?.comparison?.[preview.phase]?.cost_min:null;
    const destinations=preview?[{id:preview.destination,path_edge_ids:preview.path||[],cost_min:previewCost??null}]:view.result.destinations;
    const paths=new Set(destinations.flatMap(d=>d.path_edge_ids||[])),rerouted=new Set();
    for(const d of destinations){const before=base.destinations.find(x=>x.id===d.id);for(const id of d.path_edge_ids||[])if(before&&!before.path_edge_ids?.includes(id))rerouted.add(id);}
    for(const e of s.edges){
      if(e.connection_type==="transfer")continue;
      const points=edgeScreenPoints(cam,e),state=e.id===s.event.edge_id?phase:"baseline";
      ctx.beginPath();ctx.moveTo(...points[0]);for(const p of points.slice(1))ctx.lineTo(...p);ctx.strokeStyle="#18292e";ctx.lineWidth=7;ctx.stroke();
      ctx.strokeStyle=state==="baseline"&&rerouted.has(e.id)?"#e3f0ff":colors[state];ctx.lineWidth=selected?.id===e.id?5:paths.has(e.id)?3:2;ctx.setLineDash(state==="closed"?[6,6]:state==="limited"?[12,4]:rerouted.has(e.id)?[2,5]:[]);ctx.stroke();ctx.setLineDash([]);
    }
    for(const n of s.nodes.filter(n=>!n.physical_node_id)){
      const [x,y]=screen(cam,n.id);ctx.beginPath();ctx.arc(x,y,selected?.id===n.id?9:6,0,Math.PI*2);ctx.fillStyle="#e8e8dc";ctx.fill();ctx.strokeStyle="#18292e";ctx.lineWidth=2;ctx.stroke();
      if(preview?.destination===n.id){ctx.beginPath();ctx.arc(x,y,12,0,Math.PI*2);ctx.strokeStyle="#ffd17a";ctx.lineWidth=3;ctx.stroke();}
      const area=app.visibleArea();if(x>=area.x0&&x<=area.x1&&y>=area.y0&&y<=area.y1){ctx.font="600 12px system-ui";ctx.lineWidth=4;const maxW=Math.max(20,area.x1-area.x0-24),width=Math.min(maxW,ctx.measureText(n.name).width);const left=x+10+width>area.x1-4;const lx=Math.max(area.x0+4,Math.min(area.x1-width-4,left?x-10-width:x+10));const ly=Math.max(area.y0+15,Math.min(area.y1-4,y-8));ctx.strokeStyle="#18292e";ctx.strokeText(n.name,lx,ly,maxW);ctx.fillStyle="#f4f6ee";ctx.fillText(n.name,lx,ly,maxW);}
    }
    for(const d of destinations.filter(d=>d.cost_min===null)){
      const [x,y]=screen(cam,d.id);ctx.beginPath();ctx.moveTo(x-7,y-7);ctx.lineTo(x+7,y+7);ctx.moveTo(x+7,y-7);ctx.lineTo(x-7,y+7);ctx.strokeStyle="#18292e";ctx.lineWidth=6;ctx.stroke();ctx.strokeStyle="#ff9b91";ctx.lineWidth=3;ctx.stroke();
    }
    if(preview||replay){const area=app.visibleArea(),label=preview?"Experiment preview · period "+preview.period+" · "+names[phase]:"Replay · step "+replay.index+" · "+names[phase];ctx.font="600 13px system-ui";const width=ctx.measureText(label).width;const x=area.x0+12,y=area.y0+12;ctx.fillStyle="#18292e";ctx.fillRect(x,y,width+16,26);ctx.fillStyle="#f4f6ee";ctx.fillText(label,x+8,y+18);}
  }});
  app.on("mapclick",e=>{
    if(!active||!positions||!scenario)return;
    if(experimentState?.passengerPreview){experimentState.passengerPreview=null;app.requestDraw();return true;}
    const a=[e.x,e.y],dist=p=>Math.hypot(p[0]-a[0],p[1]-a[1]);
    for(const n of scenario.nodes.filter(n=>!n.physical_node_id))if(dist(screen(app.cam,n.id))<15){select("node",n.id);return true;}
    let best=null,nearest=10;
    for(const edge of scenario.edges.filter(e=>e.connection_type!=="transfer")){const d=distanceToPolyline(a,edgeScreenPoints(app.cam,edge));if(d<nearest){nearest=d;best=edge.id;}}
    if(best)select("edge",best);return true;
  });
}
