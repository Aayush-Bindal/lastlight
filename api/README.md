# Ratings, photos and evaluation

The website shows only v0.5. The former v0.6 comparison was never part of the saved standard forecast. The private rating API and daily job continue to use the original live forecasts. The [on-demand research check](../research/v0_7/HIGH_SCORES.md#private-website-feedback) can reconstruct the experimental score from complete GFS snapshots. Older ratings do not indicate whether the visitor viewed the comparison.

Choose an evening to rate the sunset for that date and location. The form opens when sunset has passed and is available for dates you revisit. Fetch a live forecast before sunset if you want to pair it with your rating.

Rate ordinary and cloudy evenings too. Choose **I missed it** if you could not see the sky. A 4 or 5 means the evening was worth going out for. Open **Add a photo or sky details** to describe the colour or attach an image. An optional JPEG, PNG or WebP contributes the fraction of warm pixels and average saturation from the upper three quarters of the frame. Camera settings, buildings and filters can distort these values. Only the human rating supplies the training label.

The browser keeps up to four live forecasts per location and date, covering the latest forecast and the last available before 45, 180 and 360 minutes to sunset. Old unrated snapshots are pruned as new forecasts are saved. Clearing site storage removes local observations. Downloads contain coordinates, timestamps and any colour measurements. Local storage and downloads exclude image files.

The **experimental personal outlook** uses only earlier ratings for this location, version and similar forecast lead (up to 90 minutes, over 90 minutes through 6 hours, or over 6 through 12 hours). Similar scores carry more weight. The correction starts conservatively with 12 neutral observations. After 20 eligible evenings, each subsequent prediction is checked using only ratings already available when it was fetched. The outlook appears only after at least 15 such checks with at least three examples of each outcome and a lower mean squared probability error (Brier score) than the provisional baseline. This is a screening rule. The public colour index stays unchanged.

## Evaluate shared observations

On the HTTPS website, **Submit rating** gives consent to the sharing described beside the button. Submission keeps a browser copy and sends that evening’s rating, optional sky answers, the selected location’s exact coordinates, timestamps and up to four matching v0.4 or v0.5 live forecasts to private storage. The form confirms receipt only after the server responds. Retry an unconfirmed upload using the same observation. Skipping sends nothing. Older local ratings require an explicit **Submit saved rating** action to share them. The standalone file saves only on that device.

Ratings without an eligible forecast are welcome. The report counts them under `ratings_without_forecast` and excludes them from model comparisons, even if another visitor saved a forecast at the same coordinates. Only ratings paired with a live forecast include a cloud comparison. Colour measurements, favourites and other evenings stay local. Sharing an edit requires fresh consent. The latest shared revision counts once per browser and evening. Clearing browser storage also clears the private retry identifier.

To share a photo, attach your own sky image and choose **Submit rating and photo**. Selection alone sends nothing. **Remove photo** returns to rating submission. The browser sends a JPEG up to 1024 pixels on its longest side with a separate photo consent flag. The server checks its dimensions and rebuilds it from pixels to remove metadata. The image is linked to the observation by identifier and revision under `photos/v1/` in the private store. Exact coordinates remain in the paired forecast. Avoid faces and identifying details. Failed photo uploads can be retried while the resized copy is in memory. After reloading or editing, attach the photo again to include it. Editing a rating or clearing browser storage does not delete earlier contributions. The daily evaluation reads ratings and forecasts only. Photos are for private review and do not change live scores.

The write-only Python function at `/api/ratings` validates the observation and recomputes the forecast before writing it to a private Vercel Blob store. Connect a private store to production with `BLOB_READ_WRITE_TOKEN` and set a random `CRON_SECRET` for Vercel Cron. The daily job at 19:00 UTC writes a location-free report under `reports/<version>/<IST-date>.json` in the private store. Older shared revisions stay in private storage. The reports and contributions are accessible to store administrators. Browser-provided weather and ratings are self-reported, and repeated submissions from different browsers are possible.

To compute the report on demand from the linked repository, use the Vercel CLI and uv with Python 3.12.

```sh
vercel env run -e production -- uv run --no-project --python 3.12 --with-requirements requirements.txt python -B sunset_model/community.py
```

Each location and date gets one majority vote. Ties are excluded. The report uses the latest eligible forecast and separate 45, 180 and 360 minute lead windows. It compares v0.4 and v0.5 on identical pre-sunset weather. The `saved_v05` section isolates forecasts originally issued by v0.5. The `rescored_v04` count identifies retrospective comparisons. A candidate learns from earlier dates and is evaluated on the most recent 20% of dates. Positive Brier reductions indicate lower squared probability error on that sample, using provisional mappings from colour scores to probabilities. Check sample counts, class balance, precision and recall before drawing conclusions. A retrospective split can include ratings submitted after the sunset being scored. Verify any improvement prospectively before releasing new weights. Public scores change only through a reviewed model release.

## Manual observation imports

With permission, open a past sunset, expand **How will predictions improve?** and choose **Download observations for this location**. Keep each JSON in the ignored `local-data/` folder. Use a consistent anonymous observer code per contributor. From the repository root, substitute the downloaded filename and observer code below.

```sh
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 import-feedback local-data/observations.json --observer OBSERVER_CODE
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 status
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 audit --kind live --lead 180
python -B sunset_model/sunset.py --db local-data/evenings.sqlite3 train --kind live --lead 180 --export local-data/candidate.json
```

Repeat imports are safe. Conflicting votes for the same observer and evening stop the import for review. The importer checks weather ranges, geometry, forecast times and score consistency. It cannot authenticate a user's clock or verify the view. Ratings without a saved live forecast are available for separate archive studies. Photo summaries and sky descriptions stay out of the weather features.

Start with forecasts fetched three to six hours before sunset. Repeat separately for 45 and 360 minutes. The audit compares the same rated evenings with and without ICON, with and without side views, and with CAMS or fixed haze. Inspect the matched subset with both ICON and side data and compare errors on evenings flagged as sensitive to cloud position. Train fits a candidate on earlier dates and tests on the latest 20% of dates. Use `--holdout kochi` to test transfer once there are enough ratings there. Compare against the training frequency and v0.5 using lower Brier error and higher precision and recall at the same number of outings. Freeze a candidate and confirm gains on new evenings across regions and seasons before changing the public model. See the [model guide](../sunset_model/README.md) for using candidate weights.
