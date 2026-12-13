"""Evaluate the displayed score bands on rated evenings, without fitting weights."""
from collections import Counter
from html import escape

PROVIDERS = ("ecmwf_ifs", "gfs_global", "icon_global")
LOW, HIGH = 36, 65


def diagnostics(score, data):
    """Retain how the forecast was made, separately from the observer's label."""
    models = data["models"]
    spreads = {}
    if len(models) > 1:
        for layer in ("low", "mid", "high"):
            values = [cells[0][layer] for cells in models.values()]
            spreads[layer] = round((max(values) - min(values)) * 100, 2)
    return dict(
        scores=dict(v05=score["index"], v04=score["v04_index"], **score["model_indices"]),
        cloud_spread_pp=spreads,
        phases={str(p["minutes"]): p["index"] for p in score["phases"]},
        run_utc=data.get("run_utc"),
        has_cams_aod=data.get("aod") is not None,
    )


def ranking(pairs):
    """Fraction of good/ordinary pairs ordered correctly, with half credit for ties."""
    good = Counter(score for score, label in pairs if label)
    ordinary = Counter(score for score, label in pairs if not label)
    if not good or not ordinary:
        return None
    lower = wins = 0
    for score in sorted(good.keys() | ordinary.keys()):
        wins += good[score] * (lower + .5 * ordinary[score])
        lower += ordinary[score]
    return round(wins / (sum(good.values()) * sum(ordinary.values())), 4)


def score_stats(rows, name):
    pairs = [(r["diagnostics"]["scores"][name], r["y"]) for r in rows]
    bands = {key: dict(worthwhile=0, ordinary=0) for key in ("below_36", "36_to_under_65", "65_plus")}
    for score, label in pairs:
        band = "below_36" if score < LOW else "65_plus" if score >= HIGH else "36_to_under_65"
        bands[band]["worthwhile" if label else "ordinary"] += 1
    return dict(bands=bands, ranking_auc=ranking(pairs),
                low_scored_good=bands["below_36"]["worthwhile"],
                high_scored_ordinary=bands["65_plus"]["ordinary"])


def benchmark(rows, *, details=False):
    """One row per majority-rated location/day at one source and lead."""
    complete = [r for r in rows if set(r["diagnostics"]["phases"]) == {"-15", "0", "10"}
                and all(name in r["diagnostics"]["scores"] for name in PROVIDERS)]
    # Check whether disagreement about the sky hides behind similar low scores.
    # Count the ordinary evenings this flag would catch too, before using it in the app.
    low = [r for r in complete if r["diagnostics"]["scores"]["v05"] < LOW]
    flagged = [r for r in low if max(r["diagnostics"]["cloud_spread_pp"].values()) >= 25]

    def outcomes(group):
        good = sum(r["y"] for r in group)
        return dict(worthwhile=good, ordinary=len(group)-good)

    result = dict(evenings=len(rows), dates=len({r["day"] for r in rows}),
                  outcomes=outcomes(rows), all_v05=score_stats(rows, "v05"),
                  matched_evenings=len(complete), excluded_from_comparison=len(rows)-len(complete),
                  matched_outcomes=outcomes(complete),
                  matched={key: score_stats(complete, key) for key in ("v04", "v05", *PROVIDERS)},
                  low_score_review=dict(all_matched_low=outcomes(low),
                                        layer_spread_at_least_25pp=outcomes(flagged)))
    if details:
        result["cases"] = [dict(site=r["site"], day=r["day"], worthwhile=bool(r["y"]),
                                **r["diagnostics"]) for r in sorted(rows, key=lambda r:(r["day"], r["site"]))]
    return result


def review_page(report):
    """Self-contained private report. No coordinates are sent to third parties."""
    names = dict(v05="Saanjh v0.5", v04="Saanjh v0.4", ecmwf_ifs="ECMWF IFS",
                 gfs_global="NOAA GFS", icon_global="DWD ICON")
    counts = report["outcomes"]
    comparison = []
    for key, stats in report["matched"].items():
        auc = stats["ranking_auc"]
        rank = "—" if auc is None else f"{auc:.3f}"
        comparison.append(f'<tr><th>{names[key]}</th><td>{stats["low_scored_good"]}</td>'
                          f'<td>{stats["high_scored_ordinary"]}</td><td>{rank}</td></tr>')
    events = []
    for case in report["cases"]:
        scores = case["scores"]
        score = scores["v05"]
        outcome = "Worthwhile" if case["worthwhile"] else "Ordinary"
        issue = " · Miss" if score < LOW and case["worthwhile"] else (
            " · False alarm" if score >= HIGH and not case["worthwhile"] else "")
        values = " · ".join(f"{label} {scores.get(key, '—')}" for key, label in names.items() if key != "v05")
        layers = " · ".join(f"{key} {gap:g} pp" for key, gap in case["cloud_spread_pp"].items())
        phases = " / ".join(str(case["phases"].get(t, "—")) for t in ("-15", "0", "10"))
        source = "Archive run " + str(case["run_utc"]) + " UTC" if case["run_utc"] else "Saved live forecast"
        haze = "CAMS haze estimate" if case["has_cams_aod"] else "Fixed haze allowance"
        events.append(f"""<details><summary><b>{escape(case['day'])}</b>
<span>{outcome}{issue}</span><strong>{score:g}</strong></summary>
<p>{escape(case['site'])} · {escape(source)} · {haze}</p>
<p>{values}</p><p>15 minutes before / sunset / 10 minutes after · {phases}</p>
<p>Provider disagreement about overhead cloud cover · {layers or 'Only one provider'}</p></details>""")
    matched = report["matched_outcomes"]
    warning = "" if all(matched.values()) else (
        "<p>Ranking needs both worthwhile and ordinary evenings in the matched set.</p>")
    flag = report["low_score_review"]["layer_spread_at_least_25pp"]
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Saanjh · Private benchmark</title>
<style>
body{{font:16px/1.5 system-ui;color:#19252b;background:#fcfbf7;max-width:800px;margin:auto;padding:4vw}}
header{{font-weight:700;color:#a53c1b;border-bottom:1px solid #d6d8d4;padding-bottom:1em}}
h1,h2{{letter-spacing:-.04em;line-height:1.15;margin:1.2em 0 .5em}}p{{color:#465159;margin:.6em 0}}
table{{width:100%;border-collapse:collapse;font-variant-numeric:tabular-nums}}
th,td{{text-align:right;padding:.65em .25em;border-bottom:1px solid #d6d8d4}}
th:first-child{{text-align:left}}tbody tr:first-child{{background:#ffebdd}}
details{{padding:.75em 0;border-top:1px solid #d6d8d4}}
summary{{cursor:pointer;display:flex;align-items:center;gap:.6em}}summary:before{{content:'+'}}
details[open] summary:before{{content:'−'}}strong{{margin-left:auto;font-size:1.35em;color:#a53c1b}}
@media(max-width:520px){{table,summary{{font-size:.82em}}}}
</style><header>Saanjh　/　Private benchmark</header>
<h1>{report['evenings']} rated evenings</h1>
<p>{escape(report['source'].capitalize())} · {report['lead_minutes']} minutes before sunset ·
{counts['worthwhile']} worthwhile · {counts['ordinary']} ordinary</p>
<p>{escape(report.get('label_source', 'Each location and date contributes one majority vote.'))}</p>
<h2>Matched comparisons</h2>
<p>{report['matched_evenings']} evenings with all three providers and time samples.
Misses scored below 36 on worthwhile evenings. False alarms scored 65 or above on ordinary evenings.</p>
<table><thead><tr><th>Score</th><th>Misses</th><th>False alarms</th><th>Rank AUC</th></tr></thead>
<tbody>{''.join(comparison)}</tbody></table>{warning}
<p>Rank AUC measures how often a worthwhile evening outranks an ordinary one. Ties earn half credit.</p>
<h2>Cloud disagreement</h2><p>Among matched evenings below 36, providers differed by at least
25 percentage points on a cloud layer on {flag['worthwhile']} worthwhile and {flag['ordinary']} ordinary evenings.
This is a diagnostic to test on new dates.</p>
<h2>Evening review</h2><p>Select an evening to inspect the inputs. Scores on the right use v0.5.</p>
{''.join(events)}<p>Weather data from Open-Meteo · ECMWF, NOAA and DWD · Heuristic scores</p></html>"""
