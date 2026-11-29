// Preserve existing shared territory/place URLs without maintaining a second map.
const allowed=new Set(["territory:NO-SV","territory:NO-JM","territory:GL","territory:FO"]);
const params=new URLSearchParams(location.search);
const entity=allowed.has(params.get("entity"))?params.get("entity"):"territory:NO-SV";
const place=params.get("place");
const target=new URL("../",location.href);
if(params.get("renderer")==="webgl") target.searchParams.set("renderer","webgl");
target.hash=new URLSearchParams({territory:entity+(/^ne-place:[0-9]+$/.test(place||"")?"|"+place:"")}).toString();
location.replace(target.href);
