# jakarta-flooding

Python notebooks + reproducible data pipeline for **"Holding back the water: Jakarta's rivers, gates and pumps"** — a flood-control system map for a future blogpost.

The notebooks fetch and process open data on Jakarta's drainage network and flood-control infrastructure; the Svelte component in the [`caleb-tutty.com`](https://github.com/tuttinator/caleb-tutty.com) repo renders it as a hand-rolled D3 SVG map.

## What's in this repo

| Path | Purpose |
| --- | --- |
| `notebooks/` | marimo notebooks (`.py`, git-friendly), one per data source |
| `src/jakarta_flooding/` | shared helpers (download, geometries, waterway classification, export) |
| `data/raw/` | downloaded source data — **gitignored** |
| `data/processed/` | small JSON outputs committed to the repo, synced to the blog |
| `data/geo/` | admin boundaries (GADM) cached after first download |
| `outputs/` | static matplotlib preview maps |

## Quick start

```bash
mise install              # python 3.12, node 24.16, uv
uv sync                   # create .venv + install deps
make notebooks            # run 00..03 end-to-end (~3-5 min cold)
make preview              # opens outputs/preview.png
make sync-blog            # copy data/processed/ → ../caleb-tutty.com/static/data/jakarta-flooding/
```

## Data sources

| # | Notebook | Source | Why | Credentials |
| - | -------- | ------ | --- | ----------- |
| 00 | `00_boundaries.py` | [GADM 4.1 IDN level-3](https://gadm.org/) | DKI Jakarta outer ring + kelurahan polygons for clipping & basemap | none |
| 01 | `01_waterways.py` | [OpenStreetMap](https://www.openstreetmap.org) via Overpass | Rivers, canals, drains, streams inside DKI Jakarta | none |
| 02 | `02_infrastructure.py` | [PetaBencana](https://petabencana.id/) `/infrastructure/{floodgates,pumps}` | Floodgates (pintu air) and pump stations inside DKI Jakarta | none |
| 03 | `03_export.py` | (synthesis) | Sanity-check sizes, write a matplotlib preview to `outputs/preview.png` | none |

Post-MVP: `04_flood_reports.py` (historical PetaBencana reports), `05_elevation.py` (SRTM/Copernicus DEM).

## Output JSON schema

`boundary.json`, `waterways.json`, `infrastructure.json` — all GeoJSON `FeatureCollection`s with an additional top-level `meta` object.

```jsonc
// waterways.json
{
  "meta": {
    "source": "OpenStreetMap via Overpass",
    "extracted_at": "2026-05-24",
    "bbox": [106.65, -6.40, 107.00, -6.05]
  },
  "type": "FeatureCollection",
  "features": [
    {
      "type": "Feature",
      "properties": { "name": "Ciliwung", "class": "river" },
      "geometry": { "type": "LineString", "coordinates": [...] }
    }
  ]
}
```

`class ∈ {river, canal, drain, stream}` drives the stroke styling on the web.

```jsonc
// infrastructure.json
{
  "meta": {
    "sources": {
      "floodgates": "PetaBencana /infrastructure/floodgates?admin=ID-JK",
      "pumps":       "PetaBencana /infrastructure/pumps?admin=ID-JK"
    },
    "extracted_at": "2026-05-24"
  },
  "type": "FeatureCollection",
  "features": [
    { "type": "Feature", "properties": { "name": "...", "kind": "floodgate" }, "geometry": {...} },
    { "type": "Feature", "properties": { "name": "...", "kind": "pump"      }, "geometry": {...} }
  ]
}
```

`src/jakarta_flooding/infrastructure.py` also exports `fetch_reservoirs()` (OSM waduk/situ) — currently unused in the published map but kept so a future overlay can opt in.

`src/jakarta_flooding/export.py` is the single source of truth for these shapes.

## Caveats

- **OSM completeness varies**. Smaller drains and ditches are unevenly mapped across kelurahan. Treat the waterway layer as "publicly known channels", not a hydrological survey.
- **PetaBencana infrastructure data** includes pumps and floodgates digitised by the original PetaJakarta team (2014 GPS fieldwork) plus subsequent updates. Some records may not reflect current operational status — names and locations should be considered indicative, not a live inventory.
- **Reservoirs from OSM** capture larger waduk and named situ; minor retention ponds may be missing.
- **No real-time data**. The page is fully prerendered; all JSON is a snapshot from the date in `meta.extracted_at`.

## Licences

- OpenStreetMap data: ODbL — © OpenStreetMap contributors
- PetaBencana: see <https://docs.petabencana.id/informasi-lisensi-data> — open data, attribution requested
- GADM: free for academic and other non-commercial use
- This repo's code: MIT
