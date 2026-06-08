"""Download GADM IDN level-3, filter to DKI Jakarta, write boundary + kecamatan GeoJSON."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from datetime import date
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    from jakarta_flooding.export import write_feature_collection
    from jakarta_flooding.geometries import dki_jakarta, dki_outline

    return REPO, date, dki_jakarta, dki_outline, write_feature_collection


@app.cell
def _(REPO, date, dki_jakarta, dki_outline, write_feature_collection):
    import json

    RAW = REPO / "data" / "raw" / "gadm"
    GEO = REPO / "data" / "geo"
    PROCESSED = REPO / "data" / "processed"

    outline = dki_outline(RAW)
    kecamatan = dki_jakarta(RAW)

    # Snapshot caches in data/geo/ for downstream notebooks (and for git).
    GEO.mkdir(parents=True, exist_ok=True)
    outline.to_file(GEO / "dki_outline.geojson", driver="GeoJSON")
    kecamatan.to_file(GEO / "dki_kecamatan.geojson", driver="GeoJSON")

    # Compose the web payload: outline + kecamatan polygons in one FeatureCollection.
    features = []
    outline_geo = json.loads(outline.to_json())
    for f in outline_geo["features"]:
        f.setdefault("properties", {})
        f["properties"]["kind"] = "outline"
        f["properties"]["name"] = "DKI Jakarta"
        features.append(f)
    kec_geo = json.loads(kecamatan.to_json())
    for f in kec_geo["features"]:
        props = f.get("properties") or {}
        f["properties"] = {
            "kind": "kecamatan",
            "name": props.get("NAME_3"),
            "kota": props.get("NAME_2"),
        }
        features.append(f)

    out = write_feature_collection(
        PROCESSED / "boundary.json",
        features,
        meta={
            "source": "GADM 4.1 Indonesia level-3",
            "extracted_at": date.today().isoformat(),
        },
    )
    print(f"Wrote {out} — outline + {len(kec_geo['features'])} kecamatan")
    return RAW, GEO, PROCESSED, out


if __name__ == "__main__":
    app.run()
