"""Sanity-check sizes and render a static QGIS-style preview to outputs/preview.png."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import json
    import sys
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    PROCESSED = REPO / "data" / "processed"
    OUTPUTS = REPO / "outputs"
    OUTPUTS.mkdir(parents=True, exist_ok=True)

    files = ["boundary.json", "waterways.json", "infrastructure.json"]
    total = 0
    for f in files:
        p = PROCESSED / f
        if not p.exists():
            raise SystemExit(f"Missing {p} — run notebooks 00–02 first.")
        kb = p.stat().st_size // 1024
        total += kb
        print(f"  {f:24s}  {kb:5d} KB")
    print(f"  {'TOTAL':24s}  {total:5d} KB")
    return REPO, OUTPUTS, PROCESSED, json


@app.cell
def _(REPO, OUTPUTS, PROCESSED, json):
    import geopandas as gpd
    import matplotlib.pyplot as plt
    from shapely.geometry import shape

    boundary = json.loads((PROCESSED / "boundary.json").read_text())
    waterways = json.loads((PROCESSED / "waterways.json").read_text())
    infra = json.loads((PROCESSED / "infrastructure.json").read_text())

    fig, ax = plt.subplots(figsize=(10, 9), dpi=120)
    ax.set_facecolor("#f6f4ef")

    # Boundary: filled outline + kecamatan hairlines.
    outline_geoms = [shape(f["geometry"]) for f in boundary["features"] if f["properties"].get("kind") == "outline"]
    kec_geoms = [shape(f["geometry"]) for f in boundary["features"] if f["properties"].get("kind") == "kecamatan"]
    if outline_geoms:
        gpd.GeoSeries(outline_geoms).plot(ax=ax, facecolor="#ffffff", edgecolor="#a0a0a0", linewidth=0.8)
    if kec_geoms:
        gpd.GeoSeries(kec_geoms).plot(ax=ax, facecolor="none", edgecolor="#d4d0c8", linewidth=0.4)

    # Waterways by class.
    styles = {
        "river": ("#1d4e89", 2.5),
        "canal": ("#3a78b8", 1.2),
        "drain": ("#93c0e6", 0.5),
        "stream": ("#93c0e6", 0.5),
    }
    for klass, (colour, lw) in styles.items():
        geoms = [shape(f["geometry"]) for f in waterways["features"] if f["properties"]["class"] == klass]
        if geoms:
            gpd.GeoSeries(geoms).plot(ax=ax, color=colour, linewidth=lw)

    # Floodgates: squares; pumps: circles.
    pump_pts = [shape(f["geometry"]) for f in infra["features"] if f["properties"]["kind"] == "pump"]
    gate_pts = [shape(f["geometry"]) for f in infra["features"] if f["properties"]["kind"] == "floodgate"]
    if pump_pts:
        gpd.GeoSeries(pump_pts).plot(ax=ax, marker="o", markersize=12, color="#222", edgecolor="white", linewidth=0.4)
    if gate_pts:
        gpd.GeoSeries(gate_pts).plot(ax=ax, marker="s", markersize=14, color="#c44", edgecolor="white", linewidth=0.4)

    ax.set_axis_off()
    ax.set_title("Jakarta flood-control system — rivers, canals, gates, pumps", fontsize=12, loc="left")

    out = OUTPUTS / "preview.png"
    fig.tight_layout()
    fig.savefig(out, dpi=140, bbox_inches="tight")
    print(f"Wrote {out}")
    return out


if __name__ == "__main__":
    app.run()
