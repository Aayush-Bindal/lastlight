# Saanjh quick start

Open Lastlight-Forecast.html in your browser to try the web forecast. New Delhi is selected on your first visit. The browser remembers your last selected location. Search for a city, PIN code or decimal coordinate pair in India, then use Fetch forecast. Use Past dates and Replay sunset to score a past evening from archived weather forecasts. The illustration changes saturation and brightness with the score. Choose About and Try sample forecasts for three offline examples. Model scores, GFS profile coverage, the cloud position test, earlier model scores, and the JSON download are under Forecast details. Forecasts use the browser cache for up to three hours, shortened to 30 minutes in the final hour. A saved result is labelled when a new request fails.

## Vercel

Deploy from the repository root for the PWA, rating functions and scheduled evaluation. Vercel serves static files from `lastlight/`. See [shared observations](README.md#evaluate-shared-observations) for the private store and cron settings. The standalone file works locally with manual exports.

## PWA

From the extracted folder run:

    node build_standalone.mjs
    python -m http.server 8241 --bind 127.0.0.1 --directory lastlight

Open http://127.0.0.1:8241/ in a compatible browser. The browser's install control appears if its criteria are met. The standalone HTML is for direct use. The lastlight directory includes the service worker and web manifest for localhost or static HTTPS hosting. Stop the server with Ctrl+C.

Live weather uses three global models (ECMWF, GFS and ICON) and optional CAMS aerosol data from Open-Meteo's free noncommercial API. Place searches and selected coordinates go to Open-Meteo. You can opt in to share a rating and its matching live forecasts with Saanjh. JSON saves the fetched timestamp and weather inputs. Forecast-cycle metadata will need a separate collector for exact release-time studies.

## Python model

From sunset_model run:

    python sunset.py replay patiala 2026-12-09 --lead 180
    python sunset.py demo
    python -m unittest

The web app uses the same v0.5 weather score. Forecast details show the previous v0.4 score for comparison. After sunset, check the consent box and choose **Submit rating** to send your observation, exact coordinates and any matching live forecasts to Saanjh. Wait for the receipt message. A second checkbox lets you share a resized sky photo privately. **Save on this device only** keeps everything in this browser. The local standalone file also saves locally. Choose **Download observations for this location** for a local export without image files. The [import and evaluation guide](README.md#evaluate-shared-observations) explains how to use it with Python. The separate forecast download is for inspection.

    node check_history.mjs

Run the last command from this extracted directory with Node 22+ and Python 3.10+ to repeat model parity and mocked weather tests.
