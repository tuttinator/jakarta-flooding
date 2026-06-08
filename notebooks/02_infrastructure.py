"""PetaBencana floodgates + pumps; OSM reservoirs. Clip to DKI outline; export GeoJSON."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import sys
    from collections import Counter
    from datetime import date
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    from jakarta_flooding.export import write_feature_collection
    from jakarta_flooding.geometries import dki_outline
    from jakarta_flooding.infrastructure import (
        clip_to_outline,
        fetch_floodgates,
        fetch_pumps,
    )

    return (
        REPO,
        Counter,
        clip_to_outline,
        date,
        dki_outline,
        fetch_floodgates,
        fetch_pumps,
        write_feature_collection,
    )


@app.cell
def _(
    REPO,
    Counter,
    clip_to_outline,
    date,
    dki_outline,
    fetch_floodgates,
    fetch_pumps,
    write_feature_collection,
):
    PETA = REPO / "data" / "raw" / "petabencana"
    GADM = REPO / "data" / "raw" / "gadm"
    PROCESSED = REPO / "data" / "processed"

    print("→ floodgates")
    floodgates = fetch_floodgates(PETA)
    print(f"  {len(floodgates)} floodgates")

    print("→ pumps")
    pumps = fetch_pumps(PETA)
    print(f"  {len(pumps)} pumps")

    # Clip to DKI outline so we don't ship features that fall outside the map viewport.
    outline = dki_outline(GADM)
    outline_geom = outline.geometry.iloc[0]
    floodgates = clip_to_outline(floodgates, outline_geom)
    pumps = clip_to_outline(pumps, outline_geom)

    features = [*pumps, *floodgates]
    counts = Counter(f["properties"]["kind"] for f in features)
    print(f"After clip: {dict(counts)}")

    out = write_feature_collection(
        PROCESSED / "infrastructure.json",
        features,
        meta={
            "sources": {
                "floodgates": "PetaBencana /infrastructure/floodgates?admin=ID-JK",
                "pumps": "PetaBencana /infrastructure/pumps?admin=ID-JK",
            },
            "extracted_at": date.today().isoformat(),
            "counts": dict(counts),
            "attribution": "PetaBencana / BPBD DKI Jakarta",
            "caveat": (
                "PetaBencana infrastructure includes 2014 PetaJakarta GPS fieldwork plus later "
                "updates. Treat names and locations as indicative, not a live operational inventory."
            ),
        },
    )
    print(f"Wrote {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    app.run()
