"""Build a local reference pool from AVA votes and DPChallenge evening titles."""
import argparse
import csv
from html import escape
import json
import re
from math import dist
from pathlib import Path
from statistics import mean, median
from zipfile import ZipFile


def candidates(votes, titles):
    for line in votes:
        fields = line.split()
        if not fields or fields[-1] != "959":
            continue
        image_id = fields[1]
        title = titles.get(image_id, "")
        if not re.search(r"\b(sunset|evening|dusk|eventide|sun setting|setting sun)\b", title, re.I):
            continue
        if re.search(r"sunrise|morning|dawn", title, re.I):
            continue
        counts = list(map(int, fields[2:12]))
        total = sum(counts)
        if total < 50:
            continue
        score = sum(i*n for i, n in enumerate(counts, 1)) / total
        yield dict(image_id=image_id, votes=total, rating=round(score, 4),
                   link="https://www.dpchallenge.com/image.php?IMAGE_ID=" + image_id)


def colors(file):
    """Approximate feedback.mjs's 64 by 48 sample of the top 75% of the frame."""
    from PIL import Image, ImageOps
    with Image.open(file) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        pixels = image.resize((64, 64), Image.Resampling.BILINEAR).load()
        warm, saturation, count = 0, 0., 0
        for y in range(48):
            for x in range(64):
                r, g, b = pixels[x, y]
                peak = max(r, g, b)
                if peak < 35:
                    continue
                count += 1
                warm += r > 1.12*g and r > 1.08*b
                saturation += (peak-min(r, g, b))/peak
    if count:
        return round(warm/count, 6), round(saturation/count, 6)


def neighbors(photo, references, k=5):
    return sorted(references, key=lambda r: dist(photo, r["photo"]))[:k]


def evaluate_photos(rows):
    """Hold out one photo at a time and compare to the other photos' mean."""
    if len(rows) < 6:
        raise ValueError("Need at least six photos")
    rows = sorted(rows, key=lambda r: r["image_id"])
    errors, baseline = [], []
    for i, row in enumerate(rows):
        others = rows[:i] + rows[i+1:]
        similar = neighbors(row["photo"], others)
        errors.append(abs(row["rating"] - mean(r["rating"] for r in similar)))
        baseline.append(abs(row["rating"] - mean(r["rating"] for r in others)))
    return dict(photos=len(rows), votes=sum(r["votes"] for r in rows),
                mean_absolute_error=round(mean(errors), 4), baseline_error=round(mean(baseline), 4))


def write_pool(rows, path):
    ordered = sorted(rows, key=lambda r: r["rating"])
    with path.open("x", newline="", encoding="utf8") as f:
        writer = csv.DictWriter(f, fieldnames=["image_id", "votes", "rating", "warm_fraction",
                                             "saturation", "link"])
        writer.writeheader()
        for row in ordered:
            warm, saturation = row["photo"]
            writer.writerow(dict(image_id=row["image_id"], votes=row["votes"], rating=row["rating"],
                                 warm_fraction=warm, saturation=saturation, link=row["link"]))


def read_pool(path):
    rows = []
    with path.open(encoding="utf8", newline="") as f:
        for item in csv.DictReader(f):
            photo = float(item["warm_fraction"]), float(item["saturation"])
            rating = float(item["rating"])
            if not (all(0 <= x <= 1 for x in photo) and 1 <= rating <= 10):
                raise ValueError("Invalid reference measurement or rating")
            rows.append(dict(image_id=int(item["image_id"]), rating=rating,
                             votes=int(item["votes"]), photo=photo))
    return sorted(rows, key=lambda r: r["rating"])


def observation_reviews(db, forecasts, pool):
    # Compare only after observation. Use one vote per evening just as in training.
    if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='observation_details'").fetchone():
        return []
    reviews = []
    for row in forecasts:
        photos = db.execute("""SELECT warm_fraction, saturation FROM observation_details
            WHERE site=? AND day=? AND warm_fraction IS NOT NULL AND saturation IS NOT NULL""",
            (row["site"], row["day"])).fetchall()
        if photos:
            photo = tuple(median(values) for values in zip(*photos))
            reviews.append(dict(day=row["day"], site=row["site"], score=round(100*row["f"]["base"], 1),
                                worthwhile=row["y"], matches=neighbors(photo, pool, 3)))
    return reviews


def link(row):
    return (f'<a target="_blank" rel="noreferrer" href="https://www.dpchallenge.com/image.php?IMAGE_ID={row["image_id"]}">'
            f'Photo {row["image_id"]}</a>')


def review_page(pool, reviews, lead):
    result = evaluate_photos(pool)
    parts = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Saanjh · Sunset photo references</title>
<style>
body{background:#fcfbf7;color:#19252b;font:16px/1.55 system-ui;margin:4vw auto;width:min(92%,950px)}
p{max-width:72ch}h1,h2{line-height:1.15;letter-spacing:-.04em;font-weight:550}
h1{font-size:clamp(1.8rem,4vw,2.6rem)}h2{margin-top:2em}a{color:#9d3717}
table{width:100%;border-collapse:collapse;text-align:left;font-variant-numeric:tabular-nums}
td,th{border-bottom:1px solid #ddd9d1;padding:.5em}th{font-size:.88em}
div{overflow-x:auto}td:nth-child(2){white-space:nowrap}
</style><main><a href="#middle">Saanjh / Evening references</a>
<h1>How people rated sunset photos</h1>''',
        f'<p>{len(pool)} photos · {result["votes"]:,} votes · Median {median(r["rating"] for r in pool):.2f}/10</p>',
        '<p>Each link opens the photographer’s page. Ratings cover the whole photograph, including composition and editing. '
        'The groups split this collection into thirds. They describe its relative range of ratings.</p>',
        '<p><a href="#middle">Middle</a> · <a href="#lower">Lower</a> · <a href="#higher">Higher</a></p>']
    if reviews:
        parts.append(f'<h2>Local observations · {lead} minutes before sunset</h2>'
                     '<p>Each evening has a live forecast, a majority vote and a photo summary. '
                     'Links show the three closest colour matches. The outing verdict comes from local ratings.</p>'
                     '<div><table><tr><th>Evening</th><th>Score</th><th>Worth going out?</th><th>Similar colours</th></tr>')
        for review in sorted(reviews, key=lambda r: r["day"], reverse=True):
            matches = ' · '.join(link(r) for r in review["matches"])
            parts.append(f'<tr><td>{escape(review["day"])} · {escape(review["site"])}</td>'
                         f'<td>{review["score"]}/100</td><td>{"Yes" if review["worthwhile"] else "No"}</td>'
                         f'<td>{matches}</td></tr>')
        parts.append('</table></div>')
    cut = len(pool)//3
    for title, group in (("Middle", pool[cut:-cut]), ("Lower", pool[:cut]), ("Higher", pool[-cut:])):
        parts.append(f'<h2 id="{title.lower()}">{title} ratings</h2><div><table>'
                     '<tr><th>Photo</th><th>Rating / 10</th><th>Votes</th><th>Warm pixels</th><th>Saturation</th></tr>')
        for row in group:
            warm, saturation = row["photo"]
            parts.append(f'<tr><td>{link(row)}</td><td>{row["rating"]:.2f}</td><td>{row["votes"]}</td>'
                         f'<td>{warm:.1%}</td><td>{saturation:.1%}</td></tr>')
        parts.append('</table></div>')
    parts.append('<h2>How much can colour tell us?</h2><p>We held out each picture in turn. '
                 f'The average rating of the five closest colour matches missed by {result["mean_absolute_error"]:.2f} '
                 f'points on average. The average of all other ratings missed by {result["baseline_error"]:.2f} points.</p>'
                 '<p>Sources include the <a href="https://huggingface.co/datasets/TPagent/AVA">AVA research archive</a> '
                 'and <a href="https://www.dpchallenge.com/challenge_results.php?CHALLENGE_ID=959">DPChallenge 959</a>. '
                 'Titles identify likely evening scenes. The collection includes competition entries and may favour striking skies.</p></main></html>')
    return '\n'.join(parts)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("votes", type=Path, help="AVA.txt")
    parser.add_argument("titles", type=Path, help="JSON mapping challenge 959 image IDs to titles")
    parser.add_argument("archive", type=Path, help="AVA_dataset.zip")
    parser.add_argument("output", type=Path, help="new local CSV")
    args = parser.parse_args()
    rows = []
    with args.votes.open() as votes, ZipFile(args.archive) as archive:
        titles = json.loads(args.titles.read_text(encoding="utf8"))
        for row in candidates(votes, titles):
            with archive.open("AVA_dataset/image/" + row["image_id"] + ".jpg") as file:
                photo = colors(file)
            if photo:
                rows.append(dict(row, photo=photo))
    print(evaluate_photos(rows))
    write_pool(rows, args.output)
