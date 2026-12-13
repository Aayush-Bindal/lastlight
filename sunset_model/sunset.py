"""Local India sunset model. Run python sunset.py --help."""
import argparse
import json
import sqlite3
import sys
from datetime import date, datetime
from twilight import forecast
from pathlib import Path

from sky import SITES, sunset, sample_points
from weather import CREDIT
from records import connect, dataset, rate, record, site_key, import_ratings, backfill
from learn import compare, fit, corrected
from feedback import import_feedback


def demo():
    # Published MET Norway forecasts via Astronight. Local data only.
    # Pair each with alternative hypothetical sunward weather, never with labels.
    print("Offline sensitivity check. Only the local clouds and rain are from forecasts.")
    print("Cloud data from MET Norway via Astronight (CC BY 4.0). See README.")
    for name, day, mid, high in [("new-delhi", "2026-11-13", .01, .90),
                                 ("mumbai", "2026-11-10", 0, 0)]:
        local = dict(low=0, mid=mid, high=high, rh=70, rain=0)
        for low in (0, .9):
            path = [dict(low=low, mid=0, high=0)]*5
            target,bearing = sunset(date.fromisoformat(day),*SITES[name])
            m = [local]+path
            item = forecast(dict(models={"scenario":m}, points=sample_points(*SITES[name],bearing),
                                 windows={"scenario":{"-15":m,"10":m}}, aod=None),target,bearing,180)
            print(f"{name:10} {day} | sunward low cloud {low:3.0%} | "
                  f"old {item['legacy_index']:4.1f} | new {item['index']:4.1f}/100 | {item['verdict']}")
    print("Hypothetical paths and humidity. No predictions or labels were saved.")


def display(site, item, cached, model):
    print(f"{site} | {item['kind']} | sunset {item['sunset']} | {item['bearing']} degrees")
    print(f"Forecast as of {item['asof']} " + ("(cached)" if cached else ""))
    print(f"Colour index {item['index']}/100 | {item['verdict']} | {item['model_indices']}")
    if item["data"].get("aod") is not None:
        print(f"CAMS aerosol optical depth at sunset (550 nm) | {item['data']['aod']:.3f}")
    if "phases" in item:
        if "profile_points" in item:
            print(f"GFS cloud profiles at sunset | {item['profile_points']} points | "
                  f"Complete side views from {item['wide_models']} models")
            if "v04_index" in item:
                print(f"v0.4 on the same inputs {item['v04_index']}/100")
            if item.get("v03_index") is not None:
                print(f"v0.3 central path {item['v03_index']}/100 | v0.2 fixed heights {item['v02_index']}/100")
            if item.get("look"):
                print("Look about 45 degrees to the", item["look"], "of sunset for brighter clouds.")
            if item.get("shift_range"):
                print("Cloud position test (+/-25 km)", item["shift_range"],
                      "Outlook sensitive to cloud position" if item["shift_sensitive"] else "")
        print(f"{item['mode']} | v0.1 on the same inputs {item['legacy_index']}/100")
        if item["phases"]:
            print("Around sunset | " + " | ".join(f"{p['minutes']:+} min {p['index']}" for p in item["phases"]))
        if item["data"].get("run_utc"):
            print("Archived cycle",item["data"]["run_utc"],"UTC")
    if model:
        transfer = model["kind"] == "replay" and item["kind"] == "live"
        if (model["kind"] != item["kind"] and not transfer) or not model["lead"] <= item["lead_minutes"] <= model["lead"]+min(model["lead"],180):
            print("Candidate skipped. Source or forecast lead outside training window.")
        elif item["day"] <= model["last_day"]:
            print("Candidate skipped. Date overlaps training period.")
        else:
            features = item["features"]
            if transfer:
                print("Experimental archive transfer. Excluding aerosols to match historical training.")
                features = forecast(dict(item["data"],aod=None), datetime.fromisoformat(item["sunset"]),
                                    item["bearing"],item["lead_minutes"])["features"]
            print(f"Experimental learned score {100*corrected(features, model):.1f}/100")
    for note in item["reasons"]+item["data"]["warnings"]:
        print("  -", note)


def main():
    p = argparse.ArgumentParser(description="Sunset India | local, noncommercial research model")
    p.add_argument("--db", default="evenings.sqlite3", help="local data file")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("demo", help="offline cases, no network or database")
    audit = sub.add_parser("audit",help="compare both indices on rated dates, no fitted model needed")
    audit.add_argument("--kind",choices=["live","replay"],default="live")
    audit.add_argument("--lead",type=int,default=180)
    bench = sub.add_parser("benchmark", help="count misses and compare providers on matching rated evenings")
    bench.add_argument("--kind", choices=["live", "replay"], default="live")
    bench.add_argument("--lead", type=int, choices=[45, 180, 360], default=180)
    bench.add_argument("--details", action="store_true", help="include private dates and coordinates")
    bench.add_argument("--html", type=Path, help="write a new private report including dates and coordinates")
    sub.add_parser("status", help="count saved events and ratings")
    sub.add_parser("import-ratings",help="validate a local CSV and import ratings").add_argument("file",type=Path)
    feedback = sub.add_parser("import-feedback", help="import a consenting observer's Saanjh download")
    feedback.add_argument("file", type=Path)
    feedback.add_argument("--observer", required=True, help="stable anonymous code for this observer")
    review = sub.add_parser("review-photos", help="compare rated live evenings with a local AVA reference pool")
    review.add_argument("pool", type=Path, help="photo_references.py CSV")
    review.add_argument("output", type=Path, help="new private HTML report")
    review.add_argument("--lead", type=int, default=180)
    batch = sub.add_parser("backfill",help="look up archived forecasts for rated evenings")
    batch.add_argument("--lead",type=int,default=180)
    batch.add_argument("--limit",type=int,default=10)
    for cmd in ["predict","pilot","replay","rate","train","geometry"]:
        a = sub.add_parser(cmd)
        if cmd in ("predict","rate","replay"):
            a.add_argument("site", help="site slug or latitude,longitude")
        if cmd in ("rate","replay","geometry"):
            a.add_argument("day", type=date.fromisoformat, help="YYYY-MM-DD in IST")
        if cmd == "rate":
            a.add_argument("stars", type=int, choices=range(1,6))
            a.add_argument("--observer",default="self")
        if cmd in ("predict","pilot","replay"):
            a.add_argument("--weights",type=Path)
        if cmd in ("train","replay"):
            a.add_argument("--lead",type=int,default=180,help="minutes before sunset")
        if cmd == "train":
            a.add_argument("--holdout",help="exclude a site from training and test only there")
            a.add_argument("--kind",choices=["live","replay"],default="live")
            a.add_argument("--export",type=Path,help="new JSON candidate file, never activated automatically")
    args = p.parse_args()
    cmd = args.command
    if cmd == "demo":
        return demo()
    if cmd == "geometry":
        for name, coords in SITES.items():
            t, b = sunset(args.day,*coords)
            print(f"{name:12} {t:%H:%M:%S} IST  {b} degrees")
        return
    db = connect(args.db)
    try:
        if cmd in ("predict","pilot","replay"):
            model = json.loads(args.weights.read_text()) if args.weights else None
            print(CREDIT)
            failures = 0
            for site in SITES if cmd=="pilot" else [args.site]:
                try:
                    item, cached = record(db, site, getattr(args,"day",None), getattr(args,"lead",None))
                    display(site, item, cached, model)
                except ValueError as e:
                    if cmd != "pilot":
                        raise
                    failures += 1
                    print(site, e, file=sys.stderr)
            if failures:
                raise ValueError(f"{failures} pilot sites failed, successful records were retained")
        elif cmd == "import-ratings":
            print(import_ratings(db,args.file), "new ratings imported")
        elif cmd == "import-feedback":
            bundle = json.loads(args.file.read_text(encoding="utf-8-sig"))
            added, saved = import_feedback(db, bundle, args.observer)
            print(added, "new ratings |", saved, "new live forecasts")
        elif cmd == "review-photos":
            from photo_references import read_pool, observation_reviews, review_page
            if not 1 <= args.lead <= 1440:
                raise ValueError("Lead must be 1-1440 minutes")
            pool = read_pool(args.pool)
            reviews = observation_reviews(db, dataset(db, args.lead), pool)
            html = review_page(pool, reviews, args.lead)
            with args.output.open("x", encoding="utf8") as report:
                report.write(html)
            print(len(pool), "reference photos |", len(reviews), "rated live evenings with photos")
        elif cmd == "backfill":
            print(CREDIT)
            count, failures = backfill(db,args.lead,args.limit)
            print(count,"archived forecasts saved")
            if failures:
                raise ValueError(" | ".join(failures))
        elif cmd == "rate":
            rate(db, args.site, args.day, args.stars, args.observer)
            print("Recorded one observation locally.")
        elif cmd == "status":
            for kind in ["live","replay"]:
                count = db.execute("SELECT count(*) FROM forecasts WHERE kind=?", (kind,)).fetchone()[0]
                print(kind, count, "snapshots |", len(dataset(db,kind=kind)), "rated T-3h events")
            print(db.execute("SELECT count(*) FROM ratings").fetchone()[0], "ratings")
        elif cmd == "benchmark":
            from benchmark import benchmark, review_page
            rows = dataset(db, args.lead, args.kind, include_v04=True, diagnose=True)
            report = dict(source=args.kind, lead_minutes=args.lead,
                          **benchmark(rows, details=args.details or args.html is not None))
            if args.html:
                with args.html.open("x", encoding="utf8") as output:
                    output.write(review_page(report))
                if not args.details:
                    report.pop("cases")
            print(json.dumps(report, indent=2))
        elif cmd == "audit":
            from learn import audit_scores
            if not 1 <= args.lead <= 1440:
                raise ValueError("Lead must be 1-1440 minutes")
            report = audit_scores(dataset(db,args.lead,args.kind,compare_haze=True,include_v04=True))
            print(json.dumps(report,indent=2))
            print("Descriptive comparison only. Test a frozen version on later dates before deciding.")
        elif cmd == "train":
            if not 1 <= args.lead <= 1440:
                raise ValueError("Lead must be 1-1440 minutes")
            rows = dataset(db,args.lead,args.kind)
            if not rows:
                raise ValueError("No matching rated evenings. Collect or replay weather and add actual ratings.")
            holdout = site_key(args.holdout) if args.holdout else None
            report = compare(rows,holdout)
            print(json.dumps(report,indent=2))
            if report["test"] < 30 or report["prior"]["worthwhile"] in (0, report["test"]):
                print("Test sample is small or one-sided. Treat metrics as a smoke test.")
            if args.export:
                # Refit on eligible dates after evaluation. Keep a named holdout entirely unseen.
                model = fit([r for r in rows if r["site"] != holdout])
                model.update(kind=args.kind,lead=args.lead,validation=report)
                with args.export.open("x", encoding="utf-8") as f:
                    json.dump(model,f,indent=2,allow_nan=False)
                print("Saved a candidate. The baseline remains active.")
    finally:
        db.close()


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, sqlite3.Error, KeyError, TypeError) as e:
        sys.exit("Error: " + str(e))
