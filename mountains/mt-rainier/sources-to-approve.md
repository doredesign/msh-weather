# Mount Rainier: sources to approve (draft)

Drafted 2026-12-07 for plan 08, stage E (decision 7: routes come from the land manager's own data). Nothing here is approved: no code may fetch this source until Peter approves the row and it is copied into `docs/Data-sources.md` (CLAUDE.md, Always). This is a reading of published terms, not legal advice.

## Why it is needed

Mount Rainier is a national park, not a national forest. The Forest Service trail layer (EDW) that the setup script queries covers national forest land, so the climbing routes from Paradise (the Skyline Trail to Panorama Point, the Muir Snowfield to Camp Muir) are expected to be missing from it. The trail candidates in `setup-report.md` show what EDW did find inside the 3D view's circle.

## What was checked, and what was not

- Not fetched: the dataset itself, its features, and its own service metadata (item info and layer description). The session's attempt to read the service metadata was refused as too close to fetching the source before approval, so the terms below come from web search results and the NPS site wide disclaimer, not from the dataset's own license field. Read the item info once the row is approved, before any code fetches features.
- Endpoint and layer facts below are from web search results that quote the service directory pages (2026-12-07).

## The row, as it would go into docs/Data-sources.md

| Source                                                              | How we use it                                                                                                                                                                                                                                                                            | May we?                                                         | What it requires                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            | Evidence                                                                                                                                                                                                                                                                                                                 |
| ------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| National Park Service public trails (NPS_Public_Trails map service) | Plan 08: line shapes for Mount Rainier's trails and climbing approaches near Paradise (Skyline Trail, the Muir Snowfield route if the layer carries it), taken once by the setup script with a small query inside the 3D view's circle and stored in `r2/terrain/mt-rainier/routes.json` | Likely yes (unverified against the dataset's own license field) | Work of the US Government, generally public domain (NPS disclaimer); NPS asks for the credit "National Park Service", and we credit it. No-warranty disclaimer on the service: NPS gives no warranty as to the accuracy, reliability or completeness of the data. Sensitive and non-public trail segments are removed from this public release, so a climbing route above the trails may not be in it. Max record count 5,000 a query (per search results); no published rate limit found. Updated by NPS; take it again when trails change | [Feature layer](https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_Trails/FeatureServer/0), [map service item info](https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_Trails/MapServer/info/iteminfo), [NPS disclaimer](https://www.nps.gov/aboutus/disclaimer.htm) |

## Endpoint

- Feature layer (Web Mercator, EPSG 3857): `https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_Trails/FeatureServer/0/query`
- The same lines in geographic coordinates (NAD83, EPSG 4269): `https://mapservices.nps.gov/arcgis/rest/services/NationalDatasets/NPS_Public_Trails_Geographic/FeatureServer/0`
- The name field is `TRLNAME` (the layer's display field, per search results). The query would ask for the lines inside the 3D view's circle, in WGS84 (`outSR=4326`), as EDW's query does.
- A third party copy on services2.arcgis.com (`National_Park_Service_Trails`) exists; use the NPS server, not the copy.

## Credit the page would show

"Trails: National Park Service" beside the Forest Service credit in the 3D view's credits.

## What else using it needs

The setup script queries only Forest Service EDW today (`scripts/trail_routes.py`), so reading NPS trails is a code change (a second trail source in the ground step), which is plan work, not stage E's setup step. Until then Rainier's `setup.json` draws no routes.
