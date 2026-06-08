"""Walk the PetaBencana archive month-by-month; emit timeseries + per-month + peaks."""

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

    from jakarta_flooding.export import write_json
    from jakarta_flooding.flood_reports import (
        ARCHIVE_START,
        daily_counts,
        detect_peaks,
        fetch_month,
        iter_months,
        today,
    )

    return (
        ARCHIVE_START,
        REPO,
        daily_counts,
        date,
        detect_peaks,
        fetch_month,
        iter_months,
        today,
        write_json,
    )


@app.cell
def _(
    ARCHIVE_START,
    REPO,
    daily_counts,
    date,
    detect_peaks,
    fetch_month,
    iter_months,
    today,
    write_json,
):
    PETA = REPO / "data" / "raw" / "petabencana"
    PROCESSED = REPO / "data" / "processed"
    MONTHS_DIR = PROCESSED / "flood_reports"
    MONTHS_DIR.mkdir(parents=True, exist_ok=True)

    # Wipe stale per-month files (the previous schema used per-event files
    # under flood_events/; those are still on disk and should be cleared).
    for old in MONTHS_DIR.glob("*.json"):
        old.unlink()
    legacy_events = PROCESSED / "flood_events"
    if legacy_events.exists():
        for f in legacy_events.glob("*.json"):
            f.unlink()
        legacy_events.rmdir()
    legacy_index = PROCESSED / "flood_events.json"
    if legacy_index.exists():
        legacy_index.unlink()

    all_features: list[dict] = []
    months_index: list[dict] = []

    print(f"Walking {ARCHIVE_START} → {today()} ...")
    for y, m in iter_months(ARCHIVE_START, today()):
        feats = fetch_month(y, m, PETA)
        if not feats:
            continue
        ym = f"{y:04d}-{m:02d}"
        month_payload = {
            "meta": {
                "year_month": ym,
                "n_reports": len(feats),
                "source": "PetaBencana /reports/archive?admin=ID-JK",
            },
            "type": "FeatureCollection",
            "features": feats,
        }
        out = write_json(MONTHS_DIR / f"{ym}.json", month_payload)
        size_kb = out.stat().st_size // 1024
        months_index.append(
            {
                "year_month": ym,
                "n_reports": len(feats),
                "url": f"flood_reports/{ym}.json",
                "size_kb": size_kb,
            }
        )
        all_features.extend(feats)

    print(f"\n{len(all_features)} reports across {len(months_index)} active months")

    # Daily aggregate for sparkline.
    daily = daily_counts(all_features)
    series = [{"d": d, "n": n} for d, n in daily.items()]
    print(f"{len(series)} days with reports (min {series[0]['d']}, max {series[-1]['d']})")

    # Peak events.
    peaks = detect_peaks(daily, min_count=50, cluster_days=4)
    print(f"\n{len(peaks)} peak events (>=50 reports/day):")
    for p in peaks[:15]:
        print(f"  {p['peak_date']}  peak={p['peak_count']:4d}  total={p['total_count']:5d}  {p['label']}")

    timeseries = {
        "meta": {
            "source": "PetaBencana /reports/archive?admin=ID-JK",
            "extracted_at": date.today().isoformat(),
            "attribution": "PetaBencana — crowdsourced flood reports, CC BY 4.0",
            "n_reports_total": len(all_features),
            "n_months": len(months_index),
            "caveat": (
                "Each report is one person submitting through a partner channel during the event. "
                "Report density reflects smartphone uptake and reporting-channel activity as much as "
                "flood depth or extent."
            ),
        },
        "daily": series,
        "peaks": peaks,
        "months": months_index,
    }
    out = write_json(PROCESSED / "flood_timeseries.json", timeseries)
    print(f"\nWrote {out} ({out.stat().st_size // 1024} KB)")
    total_kb = sum(m["size_kb"] for m in months_index)
    print(f"Per-month files total: {total_kb} KB across {len(months_index)} files")
    return out


if __name__ == "__main__":
    app.run()
