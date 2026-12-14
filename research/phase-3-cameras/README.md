# Phase 3 · Independent camera pilot

Can a model trained on Stanford posting activity rank evenings in the same order as a separately trained image judge? This retrospective test does not establish which evenings humans found beautiful. The most useful output is a set of matched evenings for human review.

## Sampling plan

Use every date in May 2016 at two [National Park Service air quality cameras](https://www.nps.gov/features/ard/webcams/). Use the [NPS station table](https://irma.nps.gov/DataStore/FileSource/Get/2257267?filename=NPS_GPMP_Annual_Data_Summary_2007.pdf) for representative coordinates at [Yosemite, Turtleback Dome](https://www.nps.gov/AirWebCams/yose) and [Sequoia, Lower Kaweah](https://www.nps.gov/AirWebCams/seki). Exact lens positions are unverified. The public archive offers image downloads. Keep them local and credit NPS. Read the [NPS reuse notice](https://www.nps.gov/aboutus/disclaimer.htm) before any distribution.

- May 18 was used for scouting. Exclude both site-days from comparisons and volunteer packs. Yosemite showed substantially more visible sky. Trees and mountains occupy much of the Sequoia frame. Neither camera is certified to show the unobstructed solar disk year-round.
- For sunset on the local date, pick one unique frame within 7.5 minutes of each of −15, 0 and +15 minutes. Check the archive's standard-time timestamp against its Pacific civil time, including daylight saving. Save UTC times, asset IDs and SHA-256 digests. Require three distinct frames and exclude incomplete evenings. These archive times do not independently verify camera clocks.
- Use the Phase 1 GFS inputs from a single noon UTC initialization. Check the eight-hour availability assumption at 360, 180 and 45 minutes before sunset. Each evening contributes once. There is no evidence here for how forecast accuracy changes with lead time.
- Fit only on Stanford rows before May, dropping out-of-grid rows from every method. Compare a local classifier, the primary sunward classifier, an otherwise identical classifier fitted on opposite-direction samples, and a sunward ranker. All use true solar bearing. Both sets of tracks use the same distances. No photographs enter this step. Stanford's published labels were normalized over the full study, which limits claims about historical independence.
- Save model outputs and inputs first. The pairing command checks the frozen forecast digest. The image judge sees each JPEG independently. Compare median frame scores within site, with maximum frame score and the final ten days as sensitivity checks. Treat Sequoia as a separate site comparison. Both sites and all May dates were outside model fitting. The research team had previously seen aggregate results on Stanford dates.
- An agreement of 0.5 is chance on unequal pairs. The pairs overlap and camera conditions vary. Model agreement is a diagnostic, never an observed outcome or a new training target.

## Reproduce

Use the [Phase 1](../phase-1-weather/README.md) weather cache, [Phase 2](../phase-2-images/README.md) dependencies and local judge. Run from the repository root. Only the explicit camera fetch uses the network. It resumes in `local-data/camera-study/`.

```powershell
& $python -B research/phase-3-cameras/test_cameras.py
& $python -B research/phase-3-cameras/forecast.py
& $python -B research/phase-3-cameras/cameras.py --fetch
& $python -B research/phase-3-cameras/pair.py --references
& $python -B research/phase-3-cameras/review.py
node research/phase-3-cameras/check_review.mjs
```

The original forecast digest is pinned in `pair.py`. If inputs or numerical libraries change, compare the snapshots before starting another study. The experiment writes no live forecast or public rating.

Check the fitted method in `images.json`. With the Phase 2 vision bundle, `median` and `peak` in `pairs.csv` use the new judge. The `original` column retains the upper-crop CatBoost median. The optional `--references` flag adds LAION and NIMA medians to the same blinded comparison. The review packs hide every score. Once ratings arrive, `review.py` compares each available method to the same volunteers.

## Volunteer check

Open `review-1.html` through `review-5.html` locally. Randomized packs balance cameras and hide dates and both rankings. Give each pack to at least three different consenting reviewers on the local machine. Ask each person to rate only the sky at its best, skip blocked views and export once. Files contain a random session identifier, trial codes and scores. No names or images are collected in the answers. Keep one final file per session under `local-data/camera-study/votes/` and run `review.py` again.

The importer rejects duplicate session IDs and unknown or partial packs. It cannot detect one person starting another session. The organizer must track participation separately. With at least three ratings per evening, `human.json` reports how often pairs of reviewers agreed on whether the sky merited four stars or higher, weighting evenings equally. It also compares the forecasts and image judge against median human ratings. Tied medians are excluded. See [the pilot results](../CAMERA_RESULTS.md) before using these measurements.
