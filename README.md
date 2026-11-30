# Samvev — explore how society connects

Samvev is an interactive map inspired by strategy games. It brings together real geographical and statistical data so that people can explore places and understand the systems that connect them.

**Why Samvev?** The name brings together the Norwegian ideas *sam* (together) and *vev* (weave or fabric). It describes society as many things woven together: people, places, nature, resources, infrastructure and the connections between them. The name reflects the direction of the project beyond its original name, NordicCiv.

[Explore Samvev](https://nordicciv-web.vercel.app/) · [Source repository](https://github.com/ruishinor/SAMVEV)

## The problem

Geographical information and statistics are often spread across many sources and presented in different formats. It can be difficult to compare places, see what makes them different or understand how geography, population, economic activity and infrastructure relate to each other.

I wanted to make that information easier to explore without removing the context that makes it meaningful.

## Who it is for

Samvev is for curious people, students and others interested in geography, society and how different systems interact. It is an exploratory and educational project, not an official geographic information system or a tool for emergency decisions.

## What works today

- Explore Norway, Sweden and Denmark through an interactive map, with municipality and regional profiles, population, industry, economic figures and land-cover information.
- Compare municipalities, filter and examine statistical data, change map layers and follow guided discoveries.
- Explore selected environmental, transport and public-resource information, with source references and limitations.
- View the landscape at different scales. Detailed geography is being integrated in selected areas; coverage varies.
- Use the integrated Simulation Lab to explore bounded, hypothetical scenarios. The models use explicit assumptions and keep simulated results separate from observed data.

The feature inventory below and the [methodology](docs/METHODOLOGY.md) explain the coverage and definitions. Features in newer source revisions may not yet be present in the hosted version.

## How it works

A Python pipeline downloads and processes published datasets, records their sources and checks the prepared files. The web application uses JavaScript and a strategy-game-inspired map engine to present the data.

```text
Published data sources
        |
        v
Python: collect, clean, transform and validate
        |
        v
Prepared data and source records
        |
        +--> Interactive map, comparisons and statistics
        +--> Separate hypothetical simulation models
```

The browser application uses prepared files rather than fetching every statistical source during a visit. Simulation results do not replace observed data. See [data contracts](docs/DATA_CONTRACTS.md) and the repository structure below.

## My contribution

I set the direction for the Scandinavian adaptation, choose which questions and data sources to explore, develop the requirements and shape the interface and user experience. My background in societal safety, analysis and preparedness informs my interest in how societal systems are connected.

I direct AI-assisted implementation and review the results, including how information is explained, where assumptions are made and what limitations need to be visible.

## Development approach

Samvev builds on Andrej Karpathy's MIT-licensed usaciv map engine. The Scandinavian data pipeline, new views and additional features extend that foundation. The project involves substantial AI-assisted development, alongside existing libraries, public datasets and documented source methods.

I work with small changes, explicit data definitions, repeatable checks and browser tests. This project is also part of my ongoing learning in software development; the size of the implementation does not imply that I wrote or independently mastered every part.

## Testing

The rebrand candidate in [PR #79](https://github.com/ruishinor/SAMVEV/pull/79) passed [hosted validation](https://github.com/ruishinor/SAMVEV/actions/runs/46347123752) on 30 November 2026: 137 unit tests, 88 browser journeys and built-data/environmental checks. The later Explore release also passed [CI](https://github.com/ruishinor/SAMVEV/actions/runs/46352828714); its production branding was verified at the page-markup level.

These are dated snapshots, not a claim that all later changes or data sources were independently validated. The repository includes unit tests, data checks, browser journeys, visual comparisons and performance scripts. Full raw-source reconstruction depends on access to the original downloads. See [verification history](docs/VERIFICATION.md) and [Actions](https://github.com/ruishinor/SAMVEV/actions).

## Limitations

- Source coverage, dates, geographical resolution and statistical definitions vary. Missing data is not the same as zero.
- Some figures are estimates; comparisons depend on compatible definitions and boundaries. Illustrative terrain is not a precise representation of individual real-world features.
- Detailed local coverage is incomplete. The map is not intended for navigation or emergency decisions.
- Simulation exercises use bounded hypothetical models; they are not forecasts or operational assessments.
- Third-party data keeps its own licence and attribution requirements. The MIT software licence does not grant rights to separately licensed material.

See [limitations](docs/LIMITATIONS.md), [sources and licences](docs/SOURCES.md) and [Simulation Lab documentation](docs/SIMULATION_LAB.md).

## What I learned

Samvev gives me a practical way to develop my understanding of data pipelines, coordinate systems, data validation and the separation of data from the interface. It also helps me explore how design choices affect whether people understand what a number means, especially when it is estimated or incomplete. I am learning how to keep a growing system understandable and testable as new features are added.

## Explore

- [Public demo](https://nordicciv-web.vercel.app/) — the existing deployment address; Samvev branding was previously verified there.
- [Methodology](docs/METHODOLOGY.md), [data contracts](docs/DATA_CONTRACTS.md), [sources](docs/SOURCES.md), [limitations](docs/LIMITATIONS.md) and [verification history](docs/VERIFICATION.md).
- [Simulation Lab](docs/SIMULATION_LAB.md), [version file](VERSION) and [requirements ledger](docs/LEDGER.md).

The technical reference below preserves the existing detailed feature descriptions, setup, commands and licence notices. Some figures describe earlier release snapshots; check the current data and source records for later changes.

## Technical reference — feature inventory

- **The map.** A continuous painted landscape — CORINE land cover, Copernicus tree cover and a multidirectional EU-DEM
  hillshade on a 0.5 km image, coasts from the municipal polygons, a sea from Natural Earth depth bands — with 40,828
  equal-area hexes (93.5 km² each; 9,005 Scandinavian land) as the unit of terrain statistics, in a Lambert equal-area
  projection centred on 63°N 15°E. Ranges are shaded as connected masses under one north-west light, and closer in the
  ground is illustrated — tree crowns, field patchwork, scree, mire, heath, rooftops — through the 1 km land-cover masks
  (illustrations show what covers each square kilometre, not where a real tree or house stands). Every municipality also has its own polygon for selection, borders and municipal lenses, so small ones
  (Frederiksberg, Solna, Utsira, Røst …) are fully represented. Finland, Russia and Germany under fog for context.
- **Cities = municipalities.** All 745 municipalities (357 NO, 290 SE, 98 DK; 2024 boundaries) are cities, with banners
  on their main settlement and six yields:
  Food (agriculture/forestry/fishing jobs), Production (mining, manufacturing, construction), Gold (GDP), Science (ICT and
  professional services), Culture (arts, recreation, other services) and — distinctly Nordic — **Welfare** (education,
  health and social work). City types come from location quotients against the three countries combined.
- **Municipality panel** — Overview (yields with what each measures, rank or rank interval, largest
  industry vs strongest specialisation, actions: compare with neighbours, similar municipalities, where else this
  industry concentrates, ask the Council), Economy (output estimate and method, specialisations, jobs by 14 industries,
  sites), Society (population chart with boundary breaks, age, density, income relative to the national reference),
  Sources (data status per value, tables) and Daylight (local sun and daylight times).
- **Climate.** Turn on **Climate stations** under **Map**, or look under **Climate** for a municipality or region. The 1991–2020 station averages cover temperature and precipitation.
- **Daylight.** Open **Daylight** to see where the sun is up, where there is twilight and where it is dark.
  Use the current time or choose a date and local time. Pick a municipality to see its sunrise, sunset, and
  daylight hours, including midnight sun and polar night. **Turn off** brings back the usual map colours.
  The light depends on the sun's position. The painted terrain relief keeps its fixed shading.
  Times are calculated at the municipality's map location for a clear, level horizon. Explore the seasons to compare
  daylight and try optional seasonal trees and fields. The artwork does not show current snow or weather.
- **Regions.** 15 fylker, 21 län, 5 Danish regions, with yields, ranks, land-cover mix and largest municipalities.
- **Resources.** 687 sites: hydropower, pumped storage, nuclear, wind (onshore/offshore), solar, thermal plants
  (installed MW — never presented as generation), 101 producing oil and gas fields with production, Swedish metal and
  industrial-mineral mines.
- **Infrastructure.** Motorways, major roads, railways and ferry routes (Natural Earth, as map art), 145 ports by goods
  handled and 59 airports by passengers (Eurostat 2024).
- **Connections.** Explore 2024 domestic commuting in Norway, Sweden and Denmark, selected Danish airport and ferry
  passenger and freight figures, and 2023 Øresund commuting totals from Nordic Statistics (COMP53). The map connects
  published endpoints; the lines are not travel routes. The Øresund commuting figures cover the region, not individual
  municipality pairs.
- **Shelters in Scandinavia.** All 555 public civil-defence shelters in DSB's register (296,937 registered places;
  NLOD 1.0), as an optional layer in the Map menu: summarised by county and municipality far out, every record at its
  published position closer in, a card per shelter, a section in the municipality panel's Society tab, notes from the
  Council's Resilience advisor, an Almanac page and a lens. Public shelters only (private shelters are not published);
  DSB lists the number of places in each shelter. The individual map points and shelter lens cover Norway.
  Sweden's MCF register lists 63,321 shelters with 6,751,759 places (November 2026); Sweden and Denmark also have
  municipality and regional shelter summaries in the Society tab. Denmark uses the June 2024 national inventory,
  which separates public shelters, building-associated rooms and supplementary spaces. In an emergency, follow
  the authorities' instructions.
- **Camera uplinks (v0.5).** 196 public webcams their operators publish — towns, mountains, fjords, coasts, islands,
  ski resorts, weather stations — as an optional layer in the Map menu (off by default; hidden at the scale of the whole
  of Scandinavia). Selecting one opens a small card with **Open uplink**, to the provider's own page in
  a new tab. Samvev loads nothing from the providers — no pictures, players, scripts or cookies — and never claims a
  camera is live. Reviewed from CamStreamer, Panomax, WebcamCollections, SkylineWebcams and operators' pages; road and
  people-facing cameras excluded. Municipality panels list their uplinks; Discover visits some of them.
- **Opening screen and Open in Maps (v0.5).** A Samvev title card (compass emblem, title, version, a progress line
  and status that follow the real start-up) shows only until the first map is drawn. Municipalities, their main
  settlements, regions, landmarks, national parks, airports, ports and camera uplinks offer "Open in Maps": the real
  place in Google Maps, in a new tab, from each feature's own position (no key, embed or tracking; Samvev keeps its view).
- **Wonders by rule.** All 32 UNESCO World Heritage Sites, national parks ≥ 1,000 km², large/old universities, bridges
  ≥ 6 km and tunnels ≥ 11 km.
- **23 lenses** in four groups (people, economy, welfare & access, land), each labelled hex / municipality / region /
  derived, with a histogram legend you can brush.
- **The Council.** Eight advisors (geography, population, economy, industry, energy, infrastructure, environment,
  resilience) who highlight local and regional figures, with sources and a
  "show on map" action. Plus **Compare** (up to four municipalities), **Explorer** (filter, sort, scatter with
  correlation, CSV export) and a **Timeline** lens for population change between any two years 2008–2026.
- **Almanac.** About, yields, regions, methodology, terrain, lenses, resources, wonders, limitations and every source with
  URL, SHA-256, size and retrieval date.

## Quick start

The built data is included, so serving `web/` is all it takes:

```bash
python -m pipeline serve            # http://127.0.0.1:8765  (or any static server on web/)
```

Windows (PowerShell 5.1 or 7):

```powershell
.\scripts\setup.ps1                 # .venv + requirements   (-Locked: exact release versions; -Browser: test browser + axe)
.\scripts\serve.ps1                 # http://127.0.0.1:8765
.\scripts\validate.ps1 -Mode built  # unit tests + built-data gates   (-Mode source / release, -Browser)
.\scripts\release.ps1               # staged candidate → gates → package verified → promoted to dist\release\
```

`web/` is a self-contained static site (plain ES modules + Canvas 2D, no framework, no build step, no runtime APIs).

## Rebuilding the data

Python 3.11+ (`pip install -r requirements.txt`; release data were built with `requirements-lock.txt`).

```bash
python -m pipeline fetch            # download every source into data/raw/<source>/ with a provenance manifest
python -m pipeline verify-cache     # every cached download vs its manifest (SHA-256, size, request identity)
python -m pipeline process --strict # raw → data/interim/<source>.json (a missing source is an error)
python -m pipeline build            # interim → web/data/*.json; validated, and restored if anything fails
python -m pipeline check --mode built|source|release   # gates; reports in docs/CHECK_REPORT*.txt
python -m unittest discover -s tests
python tests/smoke_browser.py       # 43 real-browser journeys (0–42) (site served on :8765); writes tests/results/browser.json
python tests/visual_states.py URL OUT   # the 46 standard screenshots at fixed cameras (visual regression)
python tests/perf.py OUT.json now=URL   # laboratory performance (frame times, LCP, CLS, lens switch)
python -m pipeline release          # stage, gate (unit, browser and data checks for this candidate), package, verify, promote
python -m pipeline all              # fetch + process (strict) + build
```

**Blocked networks and the relay.** On a normal internet connection `fetch` downloads everything directly. In sandboxes
that only allow package registries, unreachable requests are queued in `data/relay/pending.json`; any browser can run
them with `tools/relay.js` (the SSB, SCB, DST, Eurostat, Wikidata, Sodir and SGU APIs all allow it), and
`python -m pipeline relay-ingest FILE` stores the answers in the cache exactly as a direct download would, marked
`"via": "browser-relay"` in the manifest. The URLs and query bodies are the same either way; they live in
`pipeline/sources/`.

## Repository structure and data pipeline

```
pipeline/
  core/      fetch (cache + manifest + relay), source contract, Nordic equal-area projection and vectorised hex lookup,
             JSON-stat reader, atomic JSON IO, hexgrid (shared with web/js/hex.js)
  sources/   one class per publisher: files() to download, process() to tidy JSON (no hexes, no UI)
  build/     world (hexes, terrain, water, municipalities, dasymetric population), regions (cities, regions, nation,
             yields, GDP), resources, infrastructure, wonders, lenses, catalog (Almanac bibliography)
  build/     … also history (observation status, boundary breaks), gva (sector-weighted output keys), munis (polygons,
             borders), relief (landscape and sea images, shore lines), shelters, uplinks (camera uplinks)
  catalogue/ reviewed selections tracked in git: camera_uplinks.json (+ page checks, tools/verify_uplinks.js)
  check.py   validation gates in three modes; candidate.py content identity of a release candidate; release.py stages,
             verifies and only then promotes a release (dist/release/, previous in dist/previous/)
web/          the static app (engine adapted from usaciv; ext/nordic adds the Council, Compare, Explorer, Timeline, ferries;
              ext/explore adds Discover and the first-run hint)
docs/         METHODOLOGY, SOURCES, LIMITATIONS (with decision log), DATA_CONTRACTS, CHECK_REPORT
tests/        unit tests, browser walkthroughs, screenshots,
              performance script, ranking fixtures shared by Python and JavaScript
scripts/      PowerShell (setup, serve, validate, release) and validate.sh
.github/      CI: built-data gates, unit tests and browser journeys on every push
tools/        relay.js and bridge.py (browser relay), preview.py, shot.py
```

The data engine knows nothing about the game presentation: `web/data/*.json` is a documented, machine-readable
export (see `docs/DATA_CONTRACTS.md`) that the Explore/Analyze modes consume, and that a future Simulate mode or another
interface can consume too. A simulation would add its own files and must never overwrite observed values.

## Map data and definitions

- Yields group employment by industry alongside economic output (see the Almanac). Jobs are counted where people work (Nov/Q4 2024).
- Gold is economic output in each agency's own concept (Norway GVA at basic prices, Sweden and Denmark GDP); the
  Scandinavian sum is "combined regional output", not harmonised GDP. Below the region it is an estimate (sector-weighted
  share of the region's output), always shown with ≈. Norway's continental shelf (≈ €104 bn in 2023) is outside every
  region.
- Population changes are only compared on the same territory: years a municipality could not be reconstructed are "not
  available", and national and county totals are the agencies' own series.
- Hex population is a dasymetric estimate; municipal totals are exact. Municipal and regional lenses say so in the legend.
- Unavailable figures appear as “–” or “no data”. A lower bound (≥) includes the published parts of a partly withheld total.
- Resources and wonders are selected by published thresholds and rules, listed in the Almanac and in the data files.

## Credits and licences

Code: MIT (see `LICENSE`). The map engine (renderer, terrain art, banners, lenses UI, Almanac framework) is adapted from
**Andrej Karpathy's usaciv** (MIT, © 2026 Andrej Karpathy; licence in `docs/USACIV-LICENSE`). The Scandinavian data
pipeline, panels, Council, Compare, Explorer and Timeline are new.

Data keeps its own licences (details in `docs/SOURCES.md` and the in-app Almanac): Statistics Norway (NLOD / CC BY 4.0),
Statistics Sweden (CC0), Statistics Denmark (CC BY 4.0), Eurostat (CC BY 4.0), Copernicus/EEA and Eurostat GISCO grids
(free reuse with attribution; © EuroGeographics for boundaries), Kartverket (CC BY 4.0), Sodir (NLOD), SGU (CC0),
Natural Earth (public domain), OurAirports (public domain), Wikidata (CC0), powerplantmatching (CC BY 4.0).
Not affiliated with any game publisher; all art is drawn in code.

The existing MIT software licence permits commercial reuse subject to its terms, including preservation of copyright and permission notices. Third-party data and separately licensed material retain their own terms; the software licence does not grant rights the project does not own. Public visibility is not a grant of endorsement or affiliation. Future changes to publication and licensing are governed by [AGENTS.md](AGENTS.md#publication-rights-and-disclosure); this notice does not alter previously granted rights.

**Commercial data reuse:** the general Eurostat reuse policy does not cover every GISCO dataset. GISCO's [statistical-unit terms](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units) and [administrative-unit terms](https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units) restrict commercial use of covered geometry. The source registry lists NUTS boundaries via Nuts2json; confirm the exact downstream rights for these and other EuroGeographics-derived inputs before commercial distribution or use. Do not treat attribution, a source repository's software licence or the project's MIT licence as commercial clearance for those datasets. Historical GEOSTAT 2006/2011 inputs also have external-distribution restrictions, and the 2018 population weights used in the derived hex estimates need separate rights verification. Euronym v3 has different terms. See [the dataset-specific reconciliation](docs/SOURCES.md#dataset-specific-rights-reconciliation-2026-11-30).

### Landscape history
The Environment advisor and Norwegian county panels include selected glacier area comparisons from NVE's [2024 glacier overview](https://publikasjoner.nve.no/fakta/2024/fakta2024_01.pdf). Timeline links to the existing CORINE 1990–2018 built-up-land lens and displays glacier observations for the selected area, with their own observation years. Samvev also draws simplified NVE 200-year flood zones at mapped locations in a southeast Norway pilot area. The national flood and landslide maps open on NVE's site; Samvev does not show live warnings.

### Connected discovery journeys
Open Discover, then Journeys, to follow hydropower, industry, farmland, winter daylight or built-up land changes across municipalities with figures in the map. Previous and Next stop keep the municipality and map lens in view; a shared link restores the current stop. Municipality panels link to Copernicus satellite imagery around the map location and to Yr's forecast search, with local coordinates. The sites open separately; Samvev does not load imagery or forecasts from them.

The built-up land, forest and agricultural land change lenses compare the 1990 and 2018 CORINE classes on the same 1 km cells. A blank hex has no cells with a class in both years. A zero net change may include gains and losses. The figures cover mapped hexes. Run `python -m pipeline.build.land_history` to rebuild these comparisons from the pinned tiles listed in `lenses.json`.

Choose Scandinavia or a country in the top bar to change the seven headline figures and their reports. Open **Lenses → Edit shortcuts** to choose up to three lenses for the map toolbar. Select the active lens again to return to terrain. Use **Map layers → Resources** to show or hide resource sites on a phone. Share copies the map view, including the selected place, lens, overview scope and open panel tab or report. Use the star in a municipality’s details to save it in this browser, then open **Discover → Saved places** to return to it.

Choose **Try 3D terrain** to explore the six areas with close-up elevation and land cover. Use the place list to jump to Stockholm–Nacka, Bergen, Møns Klint or one of the earlier pilots. The standard map uses Canvas. The 3D view requires WebGL 2 and returns to the standard map if it cannot start. A shared map link carries the chosen view.
