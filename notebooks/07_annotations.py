"""Editorial annotations: river label positions (computed) + curated callouts (hand-written)."""

import marimo

__generated_with = "0.10.0"
app = marimo.App(width="medium")


@app.cell
def _():
    import json
    import math
    import sys
    from datetime import date
    from pathlib import Path

    REPO = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(REPO / "src"))

    from jakarta_flooding.export import write_json
    from shapely.geometry import shape

    return REPO, date, json, math, shape, write_json


@app.cell
def _(REPO, json, math, shape):
    # 13 named rivers / major canals to label. Names use the canonical form;
    # the lookup is case-insensitive and matches several OSM variants.
    LABELS = [
        ("Ciliwung",            ["ciliwung", "ci liwung"]),
        ("Kanal Banjir Barat",  ["kanal banjir barat", "banjir kanal barat", "west flood canal"]),
        ("Krukut",              ["krukut"]),
        ("Cideng",              ["cideng"]),
        ("Sunter",              ["sunter"]),
        ("Cipinang",            ["cipinang"]),
        ("Angke",               ["angke"]),
        ("Pesanggrahan",        ["pesanggrahan"]),
        ("Grogol",              ["grogol"]),
        ("Kali Baru",           ["kali baru"]),
        ("Cengkareng Drain",    ["cengkareng"]),
        ("Buaran",              ["buaran"]),
        ("Kali Malang",         ["kali malang"]),
    ]

    waterways = json.load(open(REPO / "data" / "processed" / "waterways.json"))

    def midpoint_and_angle(line):
        coords = list(line.coords)
        # walk to the half-way mark by cumulative length, return that point + tangent angle
        total = line.length
        target = total / 2
        accum = 0.0
        for i in range(len(coords) - 1):
            x0, y0 = coords[i]
            x1, y1 = coords[i + 1]
            seg = math.hypot(x1 - x0, y1 - y0)
            if accum + seg >= target:
                t = (target - accum) / seg if seg > 0 else 0
                lon = x0 + t * (x1 - x0)
                lat = y0 + t * (y1 - y0)
                # bearing in degrees from east, clockwise: convert to screen-rotation angle.
                ang = math.degrees(math.atan2(y1 - y0, x1 - x0))
                # Mercator inverts y on screen, so flip sign.
                return lon, lat, -ang
            accum += seg
        x, y = coords[-1]
        return x, y, 0.0

    rivers_out = []
    for canonical, keywords in LABELS:
        # find the longest matching segment
        candidates = []
        for f in waterways["features"]:
            n = (f["properties"].get("name") or "").lower()
            if any(k in n for k in keywords):
                line = shape(f["geometry"])
                candidates.append((line.length, line))
        if not candidates:
            print(f"  ! no match for {canonical}")
            continue
        candidates.sort(reverse=True)
        line = candidates[0][1]
        lon, lat, angle = midpoint_and_angle(line)
        rivers_out.append(
            {"name": canonical, "lon": round(lon, 5), "lat": round(lat, 5), "angle": round(angle, 1)}
        )
        print(f"  {canonical:22s}  ({lat:.4f}, {lon:.4f})  rot {angle:+.0f}°")

    return rivers_out,


@app.cell
def _(rivers_out, REPO, date, write_json):
    # Hand-curated infrastructure callouts. Coordinates either taken from
    # infrastructure.json (verified by name) or fixed manually where PetaBencana
    # doesn't have the point.
    CALLOUTS = [
        {
            "name": "Pintu Air Manggarai",
            "kind": "floodgate",
            "lat": -6.2103,
            "lon": 106.8512,
            "anchor": "ne",
            "blurb": (
                "The most-watched gauge in Jakarta. Diverts the upper Ciliwung westward "
                "into the West Flood Canal during high flow — when it overtops, central "
                "Jakarta floods within hours. Not in PetaBencana's inventory; coordinates manual."
            ),
        },
        {
            "name": "Pintu Air Karet",
            "kind": "floodgate",
            "lat": -6.1998,
            "lon": 106.8113,
            "anchor": "sw",
            "blurb": "Second gate on the West Flood Canal; the staged decision-point between Manggarai and the sea.",
        },
        {
            "name": "Pintu Air Pasar Ikan",
            "kind": "floodgate",
            "lat": -6.1269,
            "lon": 106.8093,
            "anchor": "n",
            "blurb": "Dutch-era coastal gate in Kota Tua. Closes when tide and river surge align; the oldest control point on the system.",
        },
        {
            "name": "Pompa Waduk Pluit",
            "kind": "pump",
            "lat": -6.1170,
            "lon": 106.7956,
            "anchor": "w",
            "blurb": "North Jakarta's largest pump complex. Drains Waduk Pluit — itself 2 m below sea level — over the seawall to Jakarta Bay.",
        },
        {
            "name": "Pintu Air Cengkareng Drain",
            "kind": "floodgate",
            "lat": -6.1389,
            "lon": 106.7509,
            "anchor": "s",
            "blurb": "Head of the Cengkareng Drain. Controls the western half of the city's flood-routing — paired with Manggarai as the two big diversions.",
        },
    ]

    payload = {
        "meta": {
            "generated_at": date.today().isoformat(),
            "river_label_strategy": "longest OSM segment per named river/canal; label at mid-length with local tangent angle",
            "callouts_provenance": "PetaBencana names where present; Manggarai coordinates manual.",
        },
        "rivers": rivers_out,
        "callouts": CALLOUTS,
    }
    out = write_json(REPO / "data" / "processed" / "annotations.json", payload)
    print(f"\nWrote {out} ({out.stat().st_size // 1024} KB)")
    return out


if __name__ == "__main__":
    app.run()
