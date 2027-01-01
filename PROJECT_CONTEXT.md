# Saanjh project handoff

This is the short, durable context for a new GPT session or collaborator. It describes the direction and current state of the project. Check `git status`, recent commits, and the linked source documents before acting because this summary can lag behind the code.

## Purpose and working style

Saanjh is a sunset forecast website for India at [saanjh.aayushbindal.me](https://saanjh.aayushbindal.me/). Its goal is to help someone decide whether the sunset may be worth stepping outside for, with useful timing and a plain explanation of the forecast.

The owner is a third-year student at Thapar University building the project independently. He wants a careful, research-backed path to substantially better predictions and hopes Saanjh can become a widely used service. Be candid about what the evidence can and cannot show. Keep the visible score described as a heuristic until direct observations support stronger claims. Avoid overfitting a few remembered evenings or making accuracy claims from indirect datasets.

The user prefers concise, natural, friendly communication. For outreach drafts, avoid a pushy or overly polished tone and unnecessary exclamation marks. When the user asks for research or a plan only, respect that scope. For a clear implementation request, keep making progress and explain decisions and limitations plainly.

The most important product question is whether the advice correctly distinguishes worthwhile sunsets from ordinary or disappointing ones. Evaluate missed good evenings and false alarms together. Check different Indian locations, consecutive dates, and fixed forecast lead times. The user has said Patiala was especially pretty on December 18 and that December 11 looked ordinary, around 10–15. Those are useful diagnostic anecdotes, not training labels or a test set.

## Current live product

- Production is deployed from `main`. The standard forecast is india-0.5.
- Visitors may enable **Compare experimental v0.6** to see the adjusted single-window v0.6 score alongside the standard score. The comparison uses the 16 GFS cloud samples at sunset and is explicitly experimental for India.
- v0.5 remains responsible for the main score, advice, confidence, saved forecast inputs, and feedback version. The comparison may be included as a separate field in JSON export.
- The website does not have the six-hour historical cloud averages needed to reproduce the two-window research model. Short twilight samples must not be used as a substitute.
- `lastlight/experimental-data.mjs` is generated from the trusted research bundle. Never hand-edit it. Follow [the exporter instructions](research/v0_6/README.md#browser-comparison) and check parity before changing it.
- **Use my current location** requests a single position only when pressed. Saanjh rounds it to three decimal places before sending it to Photon for an area name. The named point is remembered in the browser and used for forecasts. If lookup fails, the previous selection stays in place.
- Indian place and PIN code search uses Photon with OpenStreetMap data. The shared public endpoint can throttle traffic. Direct coordinate entry bypasses search.
- The site runs in the browser using Open-Meteo weather products, GFS, ECMWF and ICON forecasts, and optional CAMS aerosol data. It must work without the offline research tree or private local files.

## What has been researched

### Weather ranking from Stanford data

The Stanford sunset study provides city-day posting activity for ten US cities across 180 dates, or 1,791 city-days. It is an indirect signal of interest, not a direct vote on sky beauty. The research trained weather models from scratch and tested later-date and held-city splits. The original single-window v0.6 model is the only learned candidate currently shown in the site. The two-window variant had stronger combined ranking results in that retrospective study, but its data requirements cannot be met by the current browser forecast.

### Image preference model

The Brown Transient Attributes dataset has human labels for scene beauty and a combined sunrise/sunset attribute. A CLIP-based image judge was developed and compared with LAION Aesthetic Predictor and NIMA. It performed better on held-out Brown cameras, but Brown contains mixed scenes and does not establish Indian sunset forecast accuracy. Contest and Wikimedia checks also showed limited transfer to polished photos. The judge is for research and photo analysis only.

### Webcam and satellite work

Steven Smethurst shared the [SkyPixel project](https://github.com/funvill/skypixel), which has camera source settings and per-period sky colour summaries. The original image collection was discarded by that project to save space. It is valuable for thinking about repeat-camera colour and time-of-day change, but colour is not the same as a human outing verdict. The separate [Project Sunshine reports](https://github.com/funvill/project-sunshine/tree/main/reports) provide another camera-derived measure.

The v0.7 camera models and GOES-18 experiments remain offline. Current camera and satellite checks have not shown a reliable improvement that justifies changing the public forecast. Their locations, colour measures, coverage gaps and reuse conditions limit what they establish. Read [camera results](research/CAMERA_RESULTS.md), [v0.7 results](research/v0_7/README.md), and the [satellite study](research/sky_study/README.md) for details.

### Website ratings and photos

On the website, choose stars and submit to agree to the sharing notice beside the button. Sky answers and photos are optional. Attaching a photo changes the notice and button to include it. There are no consent checkboxes or local save alternative on the hosted form. The browser retains a rating copy for history and retries. Older local ratings stay private until submitted. The standalone file works locally.

Submissions go through the private Vercel Blob-backed API. They do not automatically train or change the live model. An on-demand research check can compare eligible, consented ratings with their matching saved forecasts. An image is eligible only with its matching consent and observation revision. Do not use unrelated visitors' forecasts, stale photos, or changed submissions in a match.

Read [API and privacy instructions](api/README.md) and the [private feedback evaluation protocol](research/v0_7/HIGH_SCORES.md#private-website-feedback). Keep credentials, downloaded records, photos, reports and CLI output out of Git. A new ChatGPT account may not have the local ignored datasets, Vercel connection, deployment credentials, or access to the private store. Never copy secrets or private observations into tracked documentation to bridge accounts.

## Main scientific constraints

1. Stanford activity is a proxy, Brown is scene appeal, and webcam colour is a camera measurement. Keep these outcomes distinct from direct Indian reports of whether an evening was worth watching.
2. The high-score adjustment reduces some overconfident tails, but the held-out activity evaluation also loses worthwhile high events. The full-season Canadian camera check showed no clear error reduction. The adjusted mapping is offered as a comparison, not an established correction for India.
3. Keep the anecdotal Patiala dates diagnostic only. The next useful benchmark should capture forecasts before sunset on consecutive Indian evenings, include ordinary and poor conditions, cover multiple locations, and compare the same fixed leads against consented human outcomes.
4. Test both false alarms and misses. Use a time-based holdout and hold out whole locations where possible. Decide evaluation measures and thresholds before inspecting the final test results.
5. Satellite inputs are only valid for a forecast if their acquisition and publication times precede the forecast cutoff. Historical or later observations can explain errors but cannot be passed into a past prediction.
6. The user reported that IMD requested document verification before access. Approved station data could help diagnose visibility, cloud and haze errors offline. It is not a direct browser API plan. Confirm data terms and permissions for storage, training, derived results and publication before use.
7. The sunset swipe game is a future option for gathering additional human preferences. It is not implemented as the project's source of ground truth yet.

## Recommended next work

First check the [January camera transfer results and next tests](research/v0_7/TRANSFER.md). The one-shot overnight extension targets seven further airports. Look for the ignored local `saanjh-0.7/east.json` report under `local-data/` and check that no collector is running before resuming. For India, the [local collector](research/sky_study/README.md#collect-the-two-browser-scores) can capture the two browser scores each day. There is no recurring schedule or enrolled panel.

The most valuable next milestone is prospective Indian validation, not another fit to the small anecdotal set.

1. Confirm what access is actually available in the current workspace, including private local research inputs and Vercel credentials. Do not assume the new account inherits another account's connections.
2. Design a small paired collection across several Indian locations and consecutive evenings. Save the exact issue time, model version, input availability and forecast at preselected leads before sunset.
3. Invite ratings on a fixed schedule that does not depend on whether Saanjh predicted a good sky. Include ordinary evenings, blocked views and misses. Keep image consent separate and preserve observation revisions.
4. Freeze candidate versions and evaluation rules. Report useful-evening precision and recall, false alarms, misses, calibration, coverage and uncertainty by lead time and location.
5. Only propose a live default change after the candidate improves on unseen Indian dates and locations with an acceptable balance of misses and false alarms. Keep research artifacts offline until then.

If an IMD or MOSDAC dataset becomes available, first check the exact fields, timestamps, geographic coverage, quality flags, licence, and whether data can legally be used for each intended purpose. A local analysis can proceed without exposing credentials or source data to the website.

## Read this first

1. [AGENTS.md](AGENTS.md) for repo rules and stable commands.
2. This file for the project story, user priorities and current boundaries.
3. [README.md](README.md) for product behavior and architecture.
4. [Research progress](research/PROGRESS.md) for the current checkpoint and experiment log.
5. [Research decisions](research/DECISIONS.md) for accepted and rejected directions.
6. [High-score evaluation](research/v0_7/HIGH_SCORES.md) for calibration trade-offs and the private feedback protocol.
7. Read the relevant implementation guide before changing the website, model, API or research code.

## Repository map

| Area | Purpose |
| --- | --- |
| `lastlight/` | PWA, browser model, weather requests and service worker |
| `sunset_model/` | Python forecast model, CLI, data import and tests |
| `api/` | Rating/photo submission and private storage integration |
| `research/` | Offline benchmarks, experiment results and future study plans |
| `tools/` | Builds, standalone HTML and city pages |
| `archive/` | Historical releases and older study material |
| `local-data/` | Ignored private datasets, models, databases and generated reports |

Use the established checks in [AGENTS.md](AGENTS.md) after relevant code changes. Website changes also require rebuilding the tracked standalone HTML. Research commands and dependencies are documented in [research/README.md](research/README.md). Do not add private observations, API credentials, Vercel metadata, local model bundles or generated visitor reports to Git.
