import { esc, int } from "../../format.js";
import { resourcePredicate } from "../../render/map.js";
import { hideTooltip } from "../../ui/tooltip.js";
import { lonLatToMap, projectionFrom } from "../../util/geo.js";

const GROUP = { resource: "resources", port: "hubs", airport: "hubs", wonder: "wonders" };
const HIT_PX = 6;

function linksTo(site, row) {
  return Object.entries(site.match).every(([key, value]) => row[key] === value);
}

function geometryInMap(geometry, projection) {
  if (!geometry || !projection) return null;
  const { type, coordinates } = geometry;
  const lines = type === "MultiPolygon" ? coordinates.flat() : type === "LineString" ? [coordinates] : coordinates;
  const bounds = [Infinity, Infinity, -Infinity, -Infinity];
  const paths = lines.map(line => line.map(([lon, lat]) => {
    const { x, y } = lonLatToMap(projection, lon, lat);
    bounds[0] = Math.min(bounds[0], x);
    bounds[1] = Math.min(bounds[1], y);
    bounds[2] = Math.max(bounds[2], x);
    bounds[3] = Math.max(bounds[3], y);
    return [x, y];
  }));
  return { paths, bounds };
}

function overlaps([x0, y0, x1, y1], view, pad) {
  return x0 <= view.x1 + pad && y0 <= view.y1 + pad && x1 >= view.x0 - pad && y1 >= view.y0 - pad;
}

// Split long chords before projecting onto pitched terrain. Drawing and picking use the same path.
function projectLine(line, project, step) {
  const projected = [project(...line[0])];
  for (let i = 1; i < line.length; i++) {
    const [x, y] = line[i - 1], [x1, y1] = line[i];
    const count = Math.max(1, Math.ceil(Math.hypot(x1 - x, y1 - y) / step));
    for (let j = 1; j <= count; j++) projected.push(project(x + (x1 - x) * j / count, y + (y1 - y) * j / count));
  }
  return projected;
}

function nearLine(line, x, y) {
  for (let i = 1; i < line.length; i++) {
    const [ax, ay] = line[i - 1], [bx, by] = line[i];
    const dx = bx - ax, dy = by - ay;
    const length = dx * dx + dy * dy;
    const t = length ? Math.max(0, Math.min(1, ((x - ax) * dx + (y - ay) * dy) / length)) : 0;
    if ((x - ax - dx * t) ** 2 + (y - ay - dy * t) ** 2 <= HIT_PX ** 2) return true;
  }
  return false;
}

function measure(site) {
  const { row, kind, resourceType } = site;
  if (kind === "resource") {
    if (!Number.isFinite(row.value)) return null;
    if (resourceType?.unit === "MW") return ["Installed capacity", `${int(row.value)} MW`, "Powerplantmatching"];
    if (row.type === "oil_gas") return [`Saleable production (${row.year})`,
      `${row.value.toLocaleString("en", { maximumFractionDigits: 2 })} million standard m³ of oil equivalent`, "Norwegian Offshore Directorate"];
  }
  if (kind === "airport" && Number.isFinite(row.passengers)) return [`Passengers (${row.year})`, `${int(row.passengers)} arrivals and departures`, "Eurostat"];
  if (kind === "port" && Number.isFinite(row.tonnes)) return [`Goods handled (${row.year})`, `${int(row.tonnes)} tonnes across the port`, "Eurostat"];
  if (kind === "wonder" && Number.isFinite(row.metrics?.area_km2)) return ["Listed park area", `${int(row.metrics.area_km2)} km²`, "Wikidata"];
  if (kind === "wonder" && row.metrics?.inscribed) return ["World Heritage listing", row.metrics.inscribed, "UNESCO"];
  return null;
}

function sourceLink(source) {
  if (!source) return "";
  const name = esc(source.name);
  return source.url?.startsWith("https://")
    ? `<a href="${esc(source.url)}" target="_blank" rel="noopener noreferrer">${name}</a>` : name;
}

export function installSiteDetails(app, on) {
  const card = document.createElement("section");
  card.id = "site-details-card";
  card.className = "panel site-details-card";
  card.setAttribute("aria-labelledby", "site-details-name");
  card.hidden = true;
  document.body.append(card);

  const credit = document.createElement("a");
  credit.className = "panel site-details-credit";
  credit.href = "https://www.openstreetmap.org/copyright";
  credit.target = "_blank";
  credit.rel = "noopener noreferrer";
  credit.textContent = "© OpenStreetMap contributors";
  credit.hidden = true;
  document.body.append(credit);

  const byRow = new Map();
  const params = new URLSearchParams(location.search);
  let active = null;
  let returnFocus = null;

  function shown(site) {
    const group = GROUP[site.kind];
    if (group !== "resources") return on[group];
    return app.state.showResources && (resourcePredicate(app.state.resourceFilter)?.(site.row) ?? true);
  }

  function close(restore = false) {
    if (!active) return;
    active = null;
    card.hidden = true;
    app.requestDraw();
    if (restore) returnFocus?.focus({ preventScroll: true });
    returnFocus = null;
  }

  function frame(site) {
    const { row, shape, map } = site;
    let bounds = shape?.bounds ?? [row.x, row.y, row.x, row.y];
    if (site.kind !== "port") {
      const [x0, y0, x1, y1] = bounds;
      bounds = [Math.min(x0, row.x), Math.min(y0, row.y), Math.max(x1, row.x), Math.max(y1, row.y)];
    }
    const rect = card.getBoundingClientRect();
    const padding = app.isMobile() ? { padBottom: rect.height + 32 } : { padLeft: rect.right + 16 };
    app.fitBounds(...bounds, { ...padding, maxScale: shape ? map.minScale * 3 : 12 });
  }

  function open(site, fromSearch = false) {
    if (fromSearch) {
      app.clearSelection();
      app.setLens(null);
      if (site.kind === "resource") {
        if (resourcePredicate(app.state.resourceFilter)?.(site.row) === false) app.setResourceFilter(null);
        app.setShowResources(true);
      } else app.ui.setMapToggle(GROUP[site.kind], true);
    }
    const fact = measure(site);
    const mapSource = site.shape && { ...site.mapSource, url: site.map.url || site.mapSource.url };
    const detailLink = site.shape && site.map.minScale > app.cam.maxScale && params.get("renderer") !== "webgl"
      ? `<a href="?renderer=webgl&amp;site=${encodeURIComponent(site.key)}">Open close terrain view</a>` : "";
    active = site;
    returnFocus = fromSearch ? document.getElementById("search-input") : document.activeElement;
    hideTooltip();
    card.innerHTML = `<div class="uc-head"><h3 class="uc-t" id="site-details-name">${esc(site.name)}</h3>
        <button class="btn btn-icon" type="button" aria-label="Close site details">✕</button></div>
      <p>${esc(site.where)}</p><p>${esc(site.about)}</p>
      <dl class="uc-dl">
        ${fact ? `<dt>${esc(fact[0])}</dt><dd>${esc(fact[1])} <span class="muted">· ${esc(fact[2])}</span></dd>` : ""}
        <dt>On the map</dt><dd>${esc(site.shape ? site.map.label : "Site symbol")}${mapSource ? ` · ${sourceLink(mapSource)}` : ""}</dd>
      </dl>
      <div class="uc-act"><button class="btn" type="button" data-site-zoom>Zoom to site</button>${detailLink}${sourceLink(site.reference)}</div>`;
    card.hidden = false;
    const closeButton = card.querySelector(".btn-icon");
    closeButton.onclick = () => close(true);
    card.querySelector("[data-site-zoom]").onclick = () => frame(site);
    if (fromSearch) {
      frame(site);
      closeButton.focus({ preventScroll: true });
    }
    app.requestDraw();
    return true;
  }

  card.addEventListener("keydown", event => {
    if (event.key !== "Escape") return;
    event.stopPropagation();
    close(true);
  });
  app.on("mode", () => close());
  app.on("select", () => close());
  app.on("mapclick", event => {
    if (!app.mode && !app.state.lens && !app.hitCity(event.x, event.y)) {
      const site = byRow.get(event.item?.data) ?? byRow.get(event.resource);
      if (site && shown(site)) return open(site);
    }
    close();
    return false;
  });

  const drawSites = (scale, view, pad) => {
    const sites = [];
    for (const site of byRow.values()) {
      if (site.shape && scale >= site.map.minScale && shown(site) && overlaps(site.shape.bounds, view, pad)) sites.push(site);
    }
    return sites;
  };

  const layer = {
    id: "site-details", z: 64, snapshot: false,
    visible: () => byRow.size > 0,
    sig: () => `${byRow.size}|${active?.key ?? ""}`,
    draw(ctx, vp, w, o) {
      const sites = o.lens ? [] : drawSites(o.s, vp, 5);
      credit.hidden = !sites.some(site => site.map.source === "osm");
      const step = vp.surfaceY && app.cam.pitch > 0 ? Math.max(0.035, 8 / o.s) : Infinity;
      o.screen();
      ctx.lineJoin = "round";
      ctx.lineCap = "round";
      for (const site of sites) {
        ctx.beginPath();
        for (const path of site.shape.paths) {
          const [first, ...rest] = projectLine(path, o.toScreen, step);
          ctx.moveTo(...first);
          for (const vertex of rest) ctx.lineTo(...vertex);
        }
        ctx.strokeStyle = "rgba(18,28,28,.68)";
        ctx.lineWidth = active === site ? 4.6 : 3.1;
        ctx.stroke();
        ctx.strokeStyle = site.color;
        ctx.lineWidth = active === site ? 2.6 : 1.45;
        ctx.stroke();
      }
    },
    hit(x, y, rpx, mx, my) {
      if (app.state.lens || app.mode) return null;
      const cam = app.cam;
      const view = { x0: x - HIT_PX / cam.scale, x1: x + HIT_PX / cam.scale, y0: y - 5, y1: y + 5 };
      const step = cam.elevationAt && cam.pitch > 0 ? Math.max(0.035, 8 / cam.scale) : Infinity;
      const project = (px, py) => cam.toScreenSurface(px, py);
      return drawSites(cam.scale, view, 0).reverse().find(site =>
        site.shape.paths.some(path => nearLine(projectLine(path, project, step), mx, my))) ?? null;
    },
    tooltip: site => `<b>${esc(site.name)}</b><br>${esc(site.map.label)} · ${esc(site.mapSource.name)}<br>Open site details`,
    click: site => open(site),
  };
  app.registerStaticLayer(layer);

  Promise.all(["site_details", "infrastructure", "wonders"].map(name => app.loadData(name))).then(async ([data, infrastructure, wonders]) => {
    const osm = data?.sites?.some(site => site.map?.source === "osm") ? await app.loadData("site_osm_geometry") : null;
    const records = { resource: app.data.resources?.items, port: infrastructure?.ports, airport: infrastructure?.airports, wonder: wonders?.wonders };
    const projection = projectionFrom(app.w);
    for (const site of data?.sites || []) {
      const rows = records[site.kind]?.filter(row => linksTo(site, row));
      if (rows?.length !== 1) continue;
      const row = rows[0];
      const resourceType = app.w.resources?.typeById.get(row.type);
      const icon = resourceType?.icon || (site.kind === "airport" ? "d-airport" : site.kind === "port" ? "d-harbor" : "w-landmark");
      const color = resourceType?.color || (row.category === "natural" ? "#b5cb87" : "#dec79d");
      const mapSource = site.map && data.sources[site.map.source];
      const shape = mapSource && geometryInMap(site.map.geometry ?? osm?.geometries?.[site.key], projection);
      byRow.set(row, { ...site, name: site.name || row.name, code: row.iata, row, resourceType, icon, color, shape, mapSource });
    }
    app.search.addSites([...byRow.values()], site => open(site, true));
    const target = params.get("site");
    const linked = target && [...byRow.values()].find(site => site.key === target);
    if (linked) open(linked, true);
    app.invalidate();
  }).catch(error => console.warn("Site details could not load", error));
  return {
    sites: () => [...byRow.values()],
    showsGeometry(row, scale) {
      const site = byRow.get(row);
      return !!site?.shape && scale >= site.map.minScale;
    },
  };
}
