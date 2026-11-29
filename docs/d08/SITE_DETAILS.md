# D08 mapped sites

D08 adds mapped features for 12 sites in Norway, Sweden and Denmark. The map still uses the resource, port, airport and wonder records for symbols and figures. Search by site name, or by airport code, to open the site card and zoom to the mapped feature. The Resources, Ports & airports, and Wonders & landmarks switches control their respective features. Statistical lenses hide the added outlines.

## Sites and sources

| Site | Map feature | Source identity |
| --- | --- | --- |
| Kvilldal hydropower | Sandsavatn reservoir boundary | NVE Magasin `571` names Kvilldal and carries NVE power station ID `222`. [Reservoir layer](https://kart.nve.no/enterprise/rest/services/Vannkraft1/MapServer/6) · [Power station record](https://www.nve.no/energi/energisystem/vannkraft/vannkraftverk/?id=222) |
| Roan Wind Farm | Two parts of the mapped wind farm area in Åfjord | NVE project `10237`, licence case `95`, area records `d0fe6777-7a56-40bf-9df3-765009bf2be6` and `e11811ce-8705-40ff-9fd8-51138d7b9107`. [Wind farm area layer](https://kart.nve.no/enterprise/rest/services/Vindkraft2/MapServer/3) · [Licence case](https://www.nve.no/konsesjon/konsesjonssaker/konsesjonssak/?id=95&type=a-) |
| Troll | Oil and gas field boundary | Norwegian Offshore Directorate FactMaps layer `502`, field `46437`, matches the named Troll record. [Map layer](https://factmaps.sodir.no/api/rest/services/Factmaps/FactMapsWGS84/MapServer/502) · [Field record](https://factpages.sodir.no/field/pageview/all/46437) |
| Kirunavaara mine | Outlines of three mapped surface industrial areas | OpenStreetMap ways `167840390@11`, `178322217@8` and `327070079@2`, all named Kiirunavaaragruvan and tagged industrial land use. LKAB identifies Kiirunavaara as the name of its underground Kiruna mine. [First mapped area](https://www.openstreetmap.org/way/167840390) · [LKAB mine and shipping guide](https://lkab.com/en/what-we-do/from-mine-to-port/) |
| Avedøreværket | Power station grounds | OpenStreetMap way `25134192@23` carries the facility name, operator Ørsted and Wikidata ID `Q3432240`. [Mapped grounds](https://www.openstreetmap.org/way/25134192) · [Ørsted plant guide](https://orsted.dk/bioenergi/vores-kraftvarmevaerker) |
| Oslo Gardermoen Airport | Two runway threshold-to-threshold lines | OurAirports `airport_ident=ENGM`, runway records `237959` and `237958`. [Airport record](https://ourairports.com/airports/ENGM/) |
| Stockholm Arlanda Airport | Three runway threshold-to-threshold lines | OurAirports `airport_ident=ESSA`, runway records `239018`, `239017` and `239019`. [Airport record](https://ourairports.com/airports/ESSA/) |
| Copenhagen Kastrup Airport | Three runway threshold-to-threshold lines | OurAirports `airport_ident=EKCH`, runway records `235449`, `235448` and `235450`. [Airport record](https://ourairports.com/airports/EKCH/) |
| Port of Oslo | Søndre Sjursøykai at the Sjursøya container terminal | OpenStreetMap way `865424794@1` carries the quay name and role. Oslo Port’s terminal plan names the quay and its container use. [Mapped quay](https://www.openstreetmap.org/way/865424794) · [Oslo Port plan](https://www.oslohavn.no/globalassets/oslo-havn/dokumenter/dokumenter-2025/kneppeskjar-kai-ost/2025-06-10-nabomote-sydhavna-inkl.-kneppeskjarkaia.pdf) |
| Hardangervidda National Park | National park boundary | Naturbase `VV00001878`, name and national park designation. [Park record](https://faktaark.naturbase.no/?id=VV00001878) |
| Jotunheimen National Park | National park boundary | Naturbase `VV00001869`, name and national park designation. [Park record](https://faktaark.naturbase.no/?id=VV00001869) |
| Kronborg Castle | Main building outline and courtyard | OpenStreetMap relation `1588209@11`, outside way `89169073@13` and courtyard way `113514655@6`. The relation carries Wikidata `Q189358` and World Heritage `696`, both used in the existing record. [Mapped castle building](https://www.openstreetmap.org/relation/1588209) · [UNESCO listing](https://whc.unesco.org/en/list/696/) |

## Files and source checks

- `web/data/site_details.json` holds the links to existing records, the source IDs and the NVE, Naturbase, FactMaps and OurAirports shapes. Coordinates are longitude and latitude in WGS84. The map uses its existing LAEA conversion and terrain projection.
- `web/data/site_osm_geometry.json` contains the four OpenStreetMap extracts, available under ODbL 1.0. The interactive map shows OpenStreetMap attribution when these shapes appear. [OpenStreetMap licence and attribution](https://www.openstreetmap.org/copyright)
- The NVE forms can be read with `vannkraftverknr=222 AND magasinnr=571` on `Vannkraft1/MapServer/6`, and `anleggsnr=10237 AND saksid=95` on `Vindkraft2/MapServer/3`. Use `outSR=4326` and `f=geojson`. [NVE data licence](https://kartkatalog.nve.no/om)
- Query `fldNpdidField=46437` on FactMaps layer `502` and the two `naturvern_id` values above on Naturbase layer `1`. The Troll source ring touched itself. A topology repair split that ring into two valid polygons with matching total area at the displayed precision. [FactMaps WGS84](https://factmaps.sodir.no/api/rest/services/Factmaps/FactMapsWGS84/MapServer/502) · [Naturbase national parks](https://kart3.miljodirektoratet.no/arcgis/rest/services/vern/MapServer/1)
- The OurAirports input CSV had SHA-256 `e51215a90679dcbb653e8df68dde617b19c3f32754bddafe3a98505e6d3cdead`. Each line connects the listed thresholds of one runway. The extract uses the eight open runway rows with the ICAO identifiers above. [Public-domain runway data](https://ourairports.com/data/)
- Powerplantmatching supplies installed MW. FactPages supplies the selected year’s saleable petroleum production. Eurostat supplies airport passengers and tonnes for the whole port. The park area comes from the existing Wikidata record. The SGU mine record lists commodities. Its site card uses the operator’s published description of extraction and rail transport.

## Scale and validation

Strategic views use the existing symbols and site priorities. Larger field and park boundaries start at 1.5 CSS pixels per kilometre. The wind area and reservoir start at 4, mine outlines at 7, and runway lines at 8. The port and power station start at 12. The castle starts at 42 and offers a link to open the close terrain view from the standard map. Only the outline has a site hit target. Clicking land inside a broad boundary can still select a municipality.

This work builds on the D08 anchor merge `2714c0a`, D06 building pilots `e8c3add` and `ba9dab7`, and D07 transport merge `8ddc545`. D08 uses the existing static-layer and selection hooks beside the D04 water, D05 land cover, D06 building and D07 transport layers.

For the next validation run, use `python tests/run_unit.py`, `python -m pipeline check --mode built` and `python tests/smoke_browser.py` against a server serving this checkout. The existing journey 75 now covers site search, the Kastrup runway hit at two scales, the statistical lens and hub switches, and the close-view link for Kronborg. Review its Kastrup capture and the D06/D07 captures on the GitHub validation run for the final pull request revision.

Review the named outlines together with the mapped land-use fills in draft [PR #40](https://github.com/ruishinor/nordicciv/pull/40), especially where both layers cover the same airport or industrial area.

On Windows, the D06 Herning test checks the exact bytes of `web/terrain/buildings/osm/herning/source/source.json`. For this checkpoint, Git had checked out CRLF line endings. Main and the D08 commit both contain the 2,322-byte LF file with the checksum pinned in the Herning index. Use those LF bytes when running the test locally.
