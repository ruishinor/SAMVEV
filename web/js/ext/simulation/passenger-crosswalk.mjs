// Explicit one-direction, representative service crosswalk. No new frozen packet.
// Public route facts checked 2026-11-29, not a synchronized departure itinerary.
import {validate} from "./reference.mjs";
export const flightId="passenger:osl-arn";
export const sourceLinks=[
 ["Flytoget · Oslo S to Gardermoen, representative 19 min","https://flytoget.no/ruter-og-stasjoner/den-raskeste-veien-fra-oslo-s-til-gardermoen/"],
 ["Norwegian · OSL–ARN, estimated gate-to-gate 60 min","https://www.norwegian.com/en/low-fare-calendar/OsloGardermoen-StockholmArlanda"],
 ["Avinor · Stockholm direct route listing","https://beta-partner.avinor.no/en/airport/oslo/direct-routes/"],
 ["Arlanda express · airport to Stockholm C, representative 18 min","https://www.arlandaexpress.com/plan-your-journey/stockholm-arlanda-airport"]
];
export function passengerCrosswalk(rail){
 if(rail.id!=="s02a2-oslo-stockholm-rail"||rail.geography.origin!=="station:oslo-s"||!rail.geography.destinations.includes("station:stockholm-c")||rail.edges.map(e=>e.id).sort().join("|")!=="rail:karlstad-stockholm|rail:oslo-karlstad")throw Error("Incompatible rail packet");
 // Airport anchors use rounded WGS84 equivalents of retained infrastructure map positions;
 // station/terminal states share their airport anchor, not precise gate or platform locations.
 const nodes=[
 {id:"passenger:osl-rail",name:"Oslo Airport rail access",kind:"station",municipality_id:"NO-3209",x:11.100,y:60.194},
 {id:"airport:ENGM",name:"Oslo Airport",kind:"airport",municipality_id:"NO-3209",x:11.100,y:60.194},
 {id:"airport:ESSA",name:"Stockholm Arlanda",kind:"airport",municipality_id:"SE-0191",x:17.919,y:59.652},
 {id:"passenger:arn-rail",name:"Arlanda rail access",kind:"station",municipality_id:"SE-0191",x:17.919,y:59.652}
 ];
 const edge=(id,from,to,connection_type,baseline_cost_min,cost_basis,source_ids)=>({id,from,to,connection_type,baseline_cost_min,bidirectional:false,cost_basis,source_ids,geometry_kind:connection_type==="transfer"?"coincident_state_transition":"schematic_service_link"});
 const added=[
 edge("passenger:osl-access","station:oslo-s","passenger:osl-rail","rail",19,"Published representative train duration",["flytoget"]),
 edge("passenger:osl-transfer","passenger:osl-rail","airport:ENGM","transfer",90,"Scenario assumption: waiting, airport processing and interchange; not measured",[]),
 edge(flightId,"airport:ENGM","airport:ESSA","flight",60,"Published estimated gate-to-gate duration",["norwegian","avinor"]),
 edge("passenger:arn-transfer","airport:ESSA","passenger:arn-rail","transfer",30,"Scenario assumption: arrival processing, interchange and waiting; not measured",[]),
 edge("passenger:arn-access","passenger:arn-rail","station:stockholm-c","rail",18,"Published representative train duration",["arlanda-express"])
 ];
 const graph={...rail,geography:{...rail.geography,bounds_xy:[10,59,19,60.3]},nodes:[...rail.nodes,...nodes],edges:[...rail.edges,...added],passenger_crosswalk_version:1};
 validate(graph);return graph;
}
