import { esc } from "../../format.js";

const fmt = new Intl.NumberFormat("en-GB");
const LABELS = {all:"All categories", aviation:"Aviation", ferry:"Ferry passengers", freight:"Freight", rail:"Rail passengers"};
const COLORS = {aviation:"#68c5ff", ferry:"#65d1b3", freight:"#e4a34f", rail:"#ba9df4"};
// Statistical regions are areas, not point locations or routes.
const coords = n => n?.kind !== "region" && Number.isFinite(n?.x) && Number.isFinite(n?.y) ? [n.x,n.y] : null;
export const mapped = (packet, category="all") => packet.flows.filter(f =>
  Object.hasOwn(COLORS,f.category) && (category==="all" || f.category===category) && coords(packet.nodes[f.origin]) && coords(packet.nodes[f.destination]));
export const relatedFlows = (packet, place, kind="city") => packet?.flows.filter(f =>
  [f.origin,f.destination].some(id=>{
    const n=packet.nodes[id];
    return kind==="region" ? n?.kind==="region" && (n.state===place || n.members?.some(m=>m.state===place)) : n?.kind!=="region" && (n?.city===place || n?.cities?.some(m=>m.city===place));
  })) || [];
export function describeFlow(packet,f) {
  const table=packet.tables[f.table] || {};
  const direction=f.directed ? "directed" : table.direction==="combined" ? "combined" : "unspecified";
  return {
    period: f.period || table.period || packet.period || "Period unavailable",
    publisher: table.publisher || "Source",
    sourceLabel: [table.publisher,table.title || f.table].filter(Boolean).join(" · "),
    direction,
    separator: direction==="directed" ? " → " : direction==="combined" ? " ↔ " : " – ",
    directionLabel: direction==="combined" ? "both directions" : direction==="unspecified" ? "direction not specified" : "",
    precision: table.unit_scale===1000 ? "published in thousands" : "",
    note: table.note || "",
    url: table.url || ""
  };
}
const sourceLink = d => /^https?:\/\//i.test(d.url)
  ? '<a href="'+esc(d.url)+'" target="_blank" rel="noopener noreferrer external" referrerpolicy="no-referrer">'+esc(d.sourceLabel)+' ↗</a>'
  : esc(d.sourceLabel);

export function install(app) {
  let packet=null, on=false, category="all";
  function nodeLabel(id,place,kind) {
    const n=packet.nodes[id];
    if(n.kind==="region" && n.members) return esc(n.name)+' (statistical region) <span class="muted small">Counties: '+n.members.map(m=>m.state===place?esc(m.name):'<button type="button" class="chip" data-transport-state="'+esc(m.state)+'">'+esc(m.name)+'</button>').join(" ")+'</span>';
    if(n.kind==="port_group") return esc(n.name)+' <span class="muted small">Ports: '+n.cities.map(m=>m.city===place?esc(m.name):'<button type="button" class="chip" data-transport-city="'+esc(m.city)+'">'+esc(m.name)+'</button>').join(" ")+'</span>';
    if(n.kind==="region" && n.state && !(kind==="region" && n.state===place))
      return '<button type="button" class="chip" data-transport-state="'+esc(n.state)+'">'+esc(n.name)+'</button>';
    return n.kind!=="region" && n.city && !(kind==="city" && n.city===place) && app.cityById.has(n.city)
      ? '<button type="button" class="chip" data-transport-city="'+esc(n.city)+'">'+esc(n.name)+'</button>'
      : esc(n.name);
  }
  function section(place,kind="city") {
    const flows=relatedFlows(packet,place,kind);
    if(!flows.length)return [];
    const options=Object.entries(LABELS).map(([key,label])=>'<option value="'+key+'"'+(key===category?' selected':'')+'>'+label+'</option>').join("");
    const rows=flows.map(f=>{
      const d=describeFlow(packet,f);
      return '<li data-transport-category="'+esc(f.category)+'"'+(category!=="all"&&f.category!==category?' hidden':'')+'>'+
        '<div>'+nodeLabel(f.origin,place,kind)+(f.scope==='service'?' – ':d.separator)+nodeLabel(f.destination,place,kind)+(f.scope==='service'?' · whole service':'')+'</div>'+
        '<div><b>'+fmt.format(f.value)+'</b> '+esc(f.unit)+' · '+esc(LABELS[f.category] || f.category)+' · '+esc(d.period)+
        (d.directionLabel?' · '+esc(d.directionLabel):'')+(d.precision?' · '+esc(d.precision):'')+'</div>'+
        '<div class="muted small">'+(!coords(packet.nodes[f.origin])||!coords(packet.nodes[f.destination])?'Listed only; no map line. ':'')+
        sourceLink(d)+(d.note?' · '+esc(d.note):'')+'</div></li>';
    }).join("");
    const periods=[...new Set(flows.map(f=>describeFlow(packet,f).period))];
    return [{tab:"Overview",title:"Transport"+(periods.length===1?" · "+periods[0]:""),html:'<div class="transport-section" data-transport-place="'+esc(place)+'" data-transport-kind="'+kind+'">'+
      '<p class="muted small">Selected published transport statistics. Passenger and freight measures are separate; airport-to-country totals may overlap airport-pair counts.</p>'+
      '<label>Category <select data-transport-filter>'+options+'</select></label>'+
      '<div class="chips"><button type="button" class="chip" data-transport-map>Show transport connections</button></div>'+
      '<p class="muted small">Lines connect endpoints, not travel routes. Blue: aviation. Green: ferry passengers. Gold dashed: freight. Purple: rail passengers. Regional observations are listed without map lines.</p>'+
      '<ul class="transport-observations">'+rows+'</ul><p data-transport-empty class="muted small"'+(flows.some(f=>category==="all"||f.category===category)?' hidden':'')+'>No published observations in this category for this '+(kind==="region"?"region":"municipality")+'.</p></div>'}];
  }
  app.registerStaticLayer({id:"transport-connections",z:app.layerZ.RESOURCES+2,
    visible:()=>on&&!!packet,sig:()=>on+"|"+category,
    draw(ctx,vp,w,view) {
      if(!packet)return;
      ctx.save();
      for(const f of mapped(packet,category)) {
        const a=coords(packet.nodes[f.origin]),b=coords(packet.nodes[f.destination]);
        ctx.strokeStyle=COLORS[f.category];ctx.globalAlpha=.85;
        ctx.lineWidth=2/view.s;
        ctx.setLineDash(f.category==="freight"?[5/view.s,4/view.s]:[]);
        ctx.beginPath();ctx.moveTo(...a);ctx.lineTo(...b);ctx.stroke();
        if(f.directed){
          const angle=Math.atan2(b[1]-a[1],b[0]-a[0]),x=a[0]+(b[0]-a[0])*.62,y=a[1]+(b[1]-a[1])*.62,d=7/view.s;
          ctx.beginPath();ctx.moveTo(x-d*Math.cos(angle-.45),y-d*Math.sin(angle-.45));ctx.lineTo(x,y);
          ctx.lineTo(x-d*Math.cos(angle+.45),y-d*Math.sin(angle+.45));ctx.stroke();
        }
      }
      ctx.restore();
    }
  });
  app.ui.addMapToggle({id:"transport-connections",label:"Transport connections",icon:"map",default:false,
    title:"Selected transport connections; schematic lines",get:()=>on,set(v){on=!!v;app.invalidate();}});
  function setCategory(value, write=true) {
    if(!Object.hasOwn(LABELS,value))return;
    category=value;
    for(const section of document.querySelectorAll(".transport-section")){
      const select=section.querySelector("[data-transport-filter]");if(select)select.value=value;
      const rows=[...section.querySelectorAll("[data-transport-category]")];
      for(const row of rows)row.hidden=value!=="all"&&row.dataset.transportCategory!==value;
      const empty=section.querySelector("[data-transport-empty]");if(empty)empty.hidden=rows.some(row=>!row.hidden);
    }
    app.invalidate();
    if(write) app.hash.soon();
  }
  app.hash.register("transport-category", {
    get:()=>category==="all"?null:category,
    set:value=>setCategory(Object.hasOwn(LABELS,value)?value:"all",false),
  });
  document.addEventListener("change",event=>{
    if(event.target.matches("[data-transport-filter]"))setCategory(event.target.value);
  });
  document.addEventListener("click",event=>{
    const b=event.target.closest("[data-transport-city],[data-transport-state],[data-transport-map]");
    if(!b||!packet)return;
    if(b.dataset.transportCity){app.selectCity(b.dataset.transportCity);return;}
    if(b.dataset.transportState){app.selectState(b.dataset.transportState);return;}
    app.ui.setMapToggle("transport-connections",true);
    const section=b.closest(".transport-section");
    const local=relatedFlows(packet,section?.dataset.transportPlace,section?.dataset.transportKind);
    const mappable=new Set(mapped(packet,category));
    const ids=new Set(local.filter(f=>mappable.has(f)).flatMap(f=>[f.origin,f.destination]));
    const points=[...ids].map(id=>coords(packet.nodes[id])).filter(Boolean);
    if(points.length>1)app.fitBounds(Math.min(...points.map(p=>p[0])),Math.min(...points.map(p=>p[1])),
      Math.max(...points.map(p=>p[0])),Math.max(...points.map(p=>p[1])),{maxScale:8});
    app.ui.toast(points.length>1?"Transport connections":"No mapped connections for this selection");
  });
  app.transport={get packet(){return packet;},get on(){return on;},get category(){return category;},setCategory,mapped:()=>packet?mapped(packet,category):[]};
  app.loadData("transport").then(data=>{
    if(!data)return;
    packet=data;
    app.addCitySections(city=>section(city.id));
    app.addStateSections(state=>section(state.fips,"region"));
    const picks=["FLYV33:F10015:T10030:2024","SKIB32:10240:8005:2024","SKIB32:10270:8065:2024"];
    const discoveries=picks.map(id=>packet.flows.find(f=>f.id===id)).filter(Boolean).map(f=>({
      id:"transport:"+f.id,key:"transport",city:packet.nodes[f.origin].city,category:f.category,
      text:packet.nodes[f.origin].name+(f.directed?" to ":" and ")+packet.nodes[f.destination].name+": "+fmt.format(f.value)+" "+f.unit+" in "+describeFlow(packet,f).period+".",
      def:packet.tables[f.table].note
    }));
    app.explore?.addDiscoveries(discoveries,d=>{setCategory(d.category);app.ui.setMapToggle("transport-connections",true);});
    app.invalidate();
  });
}
