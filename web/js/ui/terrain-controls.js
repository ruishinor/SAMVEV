import { projectionFrom, lonLatToMap } from "../util/geo.js";

const places = { oslo: [10.7522, 59.9139], lillestrom: [11.0492, 59.9559],
  aurlandsvangen: [7.19, 60.906], aurland: [7.236, 60.909],
  herning: [8.973, 56.139], "stockholm-nacka": [18.13, 59.32, 8], bergen: [5.3221, 60.393, 8],
  "mons-klint": [12.5346, 54.9667, 8], eidfjord: [7.074, 60.467, 8], alesund: [6.159, 62.474, 8] };

export function visitTerrainPlace(app, id, widthKm) {
  const place = Object.hasOwn(places, id) ? places[id] : null;
  if (!place) return;
  const [lon, lat, defaultWidth] = place;
  const point = lonLatToMap(projectionFrom(app.w), lon, lat);
  const width = widthKm ?? defaultWidth;
  app.setLens(null);
  app.flyTo(point.x, point.y, width ? app.cam.w / width : app.cam.maxScale, 750);
}

function rendererLink(app, link, renderer) {
  const original = link.getAttribute("href");
  const update = () => {
    app.hash.flush();
    const url = new URL(location.href);
    url.searchParams.set("renderer", renderer);
    url.searchParams.delete("pitch");
    const hash = new URLSearchParams(url.hash.slice(1));
    hash.delete("pitch");
    // Keep the existing at=x,y,zoom encoding used by shared links.
    url.hash = Array.from(hash, ([key, value]) => key === "at" ? `at=${value}` : `${encodeURIComponent(key)}=${encodeURIComponent(value)}`).join("&");
    link.href = url.href;
  };
  link.href = original + location.hash;
  for (const event of ["focus", "pointerenter", "click"]) link.addEventListener(event, update);
}

export function installTerrainLauncher(app, host, unavailable = false) {
  if (!host) return;
  host.removeAttribute("role");
  host.hidden = false;
  host.innerHTML = unavailable
    ? '<span role="status">3D terrain is unavailable. Showing the standard map.</span> <a href="?renderer=canvas">Keep the standard map</a>'
    : '<a href="?renderer=webgl">Try 3D terrain</a>';
  rendererLink(app, host.querySelector("a"), unavailable ? "canvas" : "webgl");
}

export function installTerrainControls(app, renderer, host, buildingLayers, transport) {
  if (!host) return;
  host.removeAttribute("role");
  host.innerHTML = `<details id="terrain-options"><summary>3D terrain</summary>
    <p id="terrain-description" role="status"></p>
    <label for="terrain-place">Visit a pilot area</label>
    <select id="terrain-place"><option value="">Choose a place</option><option value="oslo">Oslo</option>
      <option value="lillestrom">Lillestrøm</option><option value="aurlandsvangen">Aurlandsvangen</option>
      <option value="aurland">Aurland mountains</option><option value="herning">Herning</option>
      <option value="stockholm-nacka">Stockholm–Nacka</option><option value="bergen">Bergen</option>
      <option value="mons-klint">Møns Klint</option><option value="eidfjord">Eidfjord</option>
      <option value="alesund">Ålesund</option></select>
    <label for="terrain-pitch">Camera tilt</label><input id="terrain-pitch" type="range" min="0" max="45" step="1">
    <p>Heights include vegetation and buildings. Landscape colours follow height and slope.</p>
    <label><input id="terrain-overture-oslo" type="checkbox"> Show Overture footprints in Oslo–Lillestrøm</label>
    <p>Outlines appear at widths up to 2.1 km across Oslo–Lillestrøm and up to 10 km around Lillestrøm. Kartverket buildings fill gaps.</p>
    <button id="terrain-retry" type="button" hidden>Retry terrain data</button>
    <a href="terrain/sources.html" target="_blank" rel="noopener">Terrain sources and coverage</a>
    <a href="?renderer=canvas">Standard map</a></details>
    <a id="terrain-osm-attribution" hidden href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">© OpenStreetMap contributors</a>
    <a id="terrain-nvdb-attribution" hidden href="https://data.norge.no/nlod/no/1.0" target="_blank" rel="noopener">Statens vegvesen, NVDB (NLOD)</a>
    <a id="terrain-overture-attribution" hidden href="https://docs.overturemaps.org/attribution/" target="_blank" rel="noopener">© OpenStreetMap contributors, Overture Maps Foundation</a>`;
  const pitch = host.querySelector("#terrain-pitch"), description = host.querySelector("#terrain-description");
  pitch.value = app.cam.pitch;
  pitch.addEventListener("input", () => app.setPitch(Number(pitch.value)));
  const overture = [buildingLayers?.overtureAurland, buildingLayers?.overtureOslo].filter(Boolean);
  const buildings = buildingLayers ? [buildingLayers.n50, ...buildingLayers.localN50.values()] : [];
  const herning = buildingLayers?.osm;
  const tileSources = [renderer.tiles, renderer.waterTiles, renderer.landCoverTiles, ...buildings, herning,
    ...overture, ...(transport?.sources ?? [])].filter(Boolean);
  host.querySelector("#terrain-overture-oslo").addEventListener("change", e => {
    if (!buildingLayers) return;
    buildingLayers.overtureOsloEnabled = e.target.checked;
    app.invalidate();
  });
  host.querySelector("#terrain-retry").addEventListener("click", () => {
    for (const tiles of tileSources) {
      tiles.failed.clear();
      if (tiles.error) { tiles.error = null; void tiles.init(); }
    }
    app.invalidate();
  });
  host.querySelector("#terrain-place").addEventListener("change", e => visitTerrainPlace(app, e.target.value));
  rendererLink(app, host.querySelector('a[href="?renderer=canvas"]'), "canvas");
  const update = () => {
    const s = renderer.stats(), t = s.tiles, water = s.waterTiles, cover = s.landCoverTiles, osm = herning?.stats();
    const building = buildings.map(tiles => tiles.stats()).find(stats => stats.error || stats.failed || stats.pending);
    if (!s.available) return;
    host.querySelector("#terrain-retry").hidden = !tileSources.some(tiles => tiles.error || tiles.failed.size);
    host.querySelector("#terrain-osm-attribution").hidden = !(!app.state.lens && ((osm?.active > 0 && app.cam.w / app.cam.scale <= 3) || (transport?.osm.stats().active > 0 && app.cam.w / app.cam.scale <= 30)));
    host.querySelector("#terrain-nvdb-attribution").hidden = !(!app.state.lens && app.cam.w/app.cam.scale<=10 && (transport?.nvdbOslo.stats().active>0 || transport?.nvdbAurland.stats().active>0));
    host.querySelector("#terrain-overture-attribution").hidden = app.state.lens ||
      !overture.some(tiles => tiles.eligible && tiles.stats().active > 0);
    pitch.value = app.cam.pitch;
    const text = t?.error || water?.error || cover?.error || (t?.failed ? "Some elevation tiles could not load. Coarser terrain is shown." :
      t?.pending ? "Loading elevation. Coarser terrain is shown while tiles arrive." :
        water?.failed ? "Some water tiles could not load. The existing map is shown there." :
        water?.pending ? "Loading detailed water." :
        cover?.failed ? "Some land cover tiles could not load. The existing map is shown there." :
        cover?.pending ? "Loading detailed land cover." :
        building?.error ? building.error :
        building?.failed ? "Some building tiles could not load. Showing the existing settlements there." :
        building?.pending ? "Loading mapped buildings." :
        osm?.error ? osm.error :
        osm?.failed ? "Some Herning building tiles could not load." :
        osm?.pending ? "Loading mapped buildings in Herning." :
        transport?.sources.some(t=>t.error||t.failed.size) ? "Some detailed transport could not load. Existing connections remain." :
        transport?.sources.some(t=>t.stats().pending) ? "Loading mapped transport." :
        overture.some(tiles => tiles.eligible && (tiles.error || [...tiles.wanted].some(key => tiles.failed.has(key)))) ?
          "Some Overture footprints could not load. The existing map is shown there." :
        overture.some(tiles => tiles.eligible && tiles.stats().pending) ? "Loading Overture footprints." :
        s.detailVertices ? `Elevation grid: ${s.detailSpacingM} m. Vertical scale: 1×.` :
          "Outside the close-up coverage. Showing the existing hex elevations.");
    if (description.textContent !== text) description.textContent = text;
  };
  app.on("camera", update);
  for (const tiles of tileSources) {
    const previous = tiles.onChange;
    tiles.onChange = () => { previous?.(); update(); };
  }
  host.querySelector("details").addEventListener("toggle", update);
  update();
}
