# Which camera signal helps Saanjh?

**2 January 2027.** Keep v0.5 for advice and adjusted single-window v0.6 for comparison. The next candidate to test is a two-window forecast with an independent check for low cloud or haze blocking the view. A camera's average colour is too weak a substitute for the decision to go outside.

## Steven's data

[Steven Smethurst's SkyPixel](https://github.com/funvill/skypixel/tree/c1f3781bd145b1c8178303a9aeb6d12defdd869b/images) has about 2.94 million readings in 49 camera folders in the local snapshot. Those are colour measurements, including night and repeated views. The original frames were discarded. Use original output.json records only. The separate [Project Sunset](https://github.com/funvill/project-sunshine/tree/7d89abccf8357f3abcbc7d91c6500636298c8e3b/reports) warm-area measure uses another camera and dates. Its [28-evening Burnaby test](README.md#07-camera-model) stays separate.

### New comparison of frozen forecasts

The [previous study](HIGH_SCORES.md#full-season-camera-check) tested the v0.6 **scale** across ten locations. This check compares **ranking** by the published research fits, using only dates after training and sites excluded from the v0.7 fits. Western cameras appeared in earlier studies, so this is a diagnostic, not a fresh confirmation.

- Forecast every day from 1 October 2025 to 19 April 2026 in Tofino, Canmore, Deep Cove, Departure Bay, Mt Seymour, Springbank and Vancouver airport. Use the same archived 12 UTC GFS run, 16 locations, cloud layers and publication buffer as [v0.7](README.md). Actual run delivery times are unknown. No new fit or threshold search.
- Save 1,407 site forecasts before joining observations. 659 qualified for each outcome separately. Only **644** qualified for both. Missing or stalled views are excluded. Coverage of 45.8% could be selective. Camera clocks are assumed to follow the recorder's Pacific time. Horizon direction, exposure, delays and some coordinates remain uncertain.
- **Change** measures signed red contrast near sunset relative to an hour before and after, using the existing [shift definition](README.md#07-follow-up-with-signed-colour-change). **Peak** averages the top three nonnegative brightness-weighted red excess readings within 30 minutes of sunset. It has no before/after subtraction. Both average the valid views at a site and require all views.
- Compare unequal pairs of evenings from the same site. A tied forecast gets half credit. Average the seven site rates equally. The last column selects the top 15% of dates per site by forecast and measures the fraction in the top 15% by observed change. Split ties proportionally. This retrospective selection uses the entire period. It is not a real-time alert threshold. No peak precision is reported because there are too few positive peaks at some cameras to fill that budget.

| Method on the 644 common evenings | Change agreement | Peak agreement | Top-change precision |
|---|---:|---:|---:|
| Local openness | 59.5% | 58.0% | 28.6% |
| Local low cloud gap | 59.1% | 64.3% | 29.6% |
| Reduced v0.5 | 56.6% | 63.2% | 19.5% |
| v0.6 single | 61.6% | 64.7% | 32.9% |
| v0.6 two windows | 62.5% | 65.7% | 29.9% |
| Original v0.7 | 61.7% | 64.7% | 29.6% |
| Change v0.7, weather alone | 63.0% | 63.2% | 33.1% |
| Change v0.7 with v0.6 inputs | 62.9% | 63.0% | 32.9% |
| Same change model with local cloud copied to every point | 61.5% | 60.6% | 32.8% |

Reduced v0.5 gets one dry GFS frame with neutral humidity, no measured aerosol and no vertical profiles. The website uses additional inputs. The single-window archive uses a six-hour block, while the browser uses the instantaneous forecast. The v0.6 rows use original ordering. Monotone score adjustment does not resolve ranking errors.

The paired 95% interval for change v0.7 minus two-window v0.6 was **−1.0 to +2.1 percentage points** on change and **−5.3 to +0.2** on peak. Both include zero. Resampling uses 2,000 common calendar-week draws, discarding draws with no comparable pair at a site. It conditions on fixed models and sites. Weekly resampling does not resolve selection bias. On all available outcomes separately the two models gave 63.4% versus 62.8% on change and 62.5% versus 65.4% on peak.

There is a large measurement problem. Only 5 of 152 matched Springbank evenings had positive peak warmth, compared with 67 of 67 at Departure Bay. At Deep Cove only 1 of the 11 highest-change evenings showed positive peak warmth. An average RGB can hide a bright patch, and a blue sky turning grey can register a large change. Camera placement and settings could explain part of these differences.

### Independent image check

We used the [Brown Transient Attributes study](../phase-2-images/README.md) to test what spatial averaging loses on **single frames**. This does not validate temporal change. Recover mean RGB from the three linear statistics in the existing upper crop. Apply the same nonnegative red-excess function used by the camera study. Compare with warm pixel coverage, saturation and the existing image judge's withheld-camera predictions. No retraining.

On 440 twilight frames with 1,632 unequal human beauty pairs across 62 comparable cameras, mean heat agreed with preference **51.9%**, warm area **53.6%**, saturation **58.2%** and the CLIP judge **73.0%**, weighting each camera equally. The paired 95% camera bootstrap interval for the judge's gain over heat was +12.3 to +29.4 points. Of 233 crops with at least 10% warm pixels, 59 had zero mean heat. This is a descriptive probe on a previously studied dataset. Brown mixes sunrise and sunset and humans rated whole scenes. The judge can use scenery, so test real sunset sequences before relying on it.

## Independent airport extension

Freeze the same methods and outcome definitions for seven unused SkyPixel camera folders with coordinates in their settings. These are CYDN, CYQW, CYYW, CYHU, CZBF, CYCA and CYPD. CYQW and CYPD longitudes use whole minutes. Keep the Pacific recorder assumption. Use every fourth date from the western test period, starting on 1 October. The 51 dates yield 300 eligible site-evenings after requiring at least eight hours from initialization to the decision 45 minutes before sunset and coverage by the two six-hour forecast blocks. Exclude sites with fewer than 20 valid readings or five distinct outcomes per metric and report exclusions. Keep full and common cohorts separate. Compare change v0.7 versus two-window v0.6 first. Do not change fits after seeing outcomes.

Use the [existing research environment](README.md#reproduce), trusted local frozen models, original camera folders and [western archive](HIGH_SCORES.md#camera-reproduction). Run from the repository root.

```sh
python -B -m research.v0_7.transfer --freeze
python -B -m research.v0_7.transfer --evaluate <western-forecast-digest>
python -B research/phase-2-images/colour_check.py
python -B -m research.v0_7.transfer --east --overnight
```

Western digest was `8d39159b16459f8092b419fad0dea68f280f95a813061847ea8c2ad4252c69f1`. The eastern command downloads 102 small [NCAR GFS subsets](https://doi.org/10.5065/D65D8PWK) sequentially. It backs off on rate limits and stops starting new subsets after four hours. An in-flight retry may finish later. Rerun to resume. Once all grids validate it freezes predictions and verifies their digest before reading colours. To run separately, use `python -B -m research.v0_7.east --fetch`, then the two western commands with `--east` and the new digest. Do not start two downloaders. Read the private reports in `local-data/saanjh-0.7/transfer.json`, `east.json` and `local-data/image-study/colour-check.json`. Only report aggregate results. No public release of camera data, fitted camera models or per-evening records.

## What to improve next

1. **Start local paired captures.** Run the [Indian panel collector](../sky_study/README.md#collect-the-two-browser-scores). Track both score thresholds and missing forecasts. Never fill a missing visitor forecast from this panel. Ask for three independent in-person verdicts per site on a schedule fixed before the scores. Include grey days and keep blocked or unsure separate. Keep the five known Patiala cases out of fitting and selection.
2. **Measure the sky separately from the decision.** If Steven can share consecutive recorded clips with permission, request score-free footage including poor days, timestamps with offsets, approximate coordinates, viewing direction and camera settings. Respect his decision about live access. Compare mean RGB, warm/pink area, duration and the frozen image judge with blinded votes. Use separate timestamps for frames and independent human reports. Do not convert colour to human votes.
3. **Test one new input at a time.** For an offline two-window candidate retain a single identifiable GFS run and both complete blocks, with no twilight interpolation shortcut. Compare against the existing scores at the same lead. Then try a blocker estimate using measured low cloud, haze and visibility available before the cutoff. Use approved IMD observations after cutoff only to diagnose errors. Test timestamped INSAT observations with a reversed-direction control before fitting a satellite model. Measure separately how often poor scores miss colourful clouds and how often high scores fail behind haze.
4. **Set the release test before choosing a candidate.** Pick any thresholds on development locations only, then freeze them on new dates and whole new Indian locations. Require at least 80% paired coverage, eight weeks, 30 matched evenings and ten recommendations per method per city, recommendation rates within two percentage points, no extra misses or city precision loss, at least five points more precision overall and a positive lower paired interval. The existing panel is a screen. Expand it if counts, seasons or uncertainty are inadequate. No automatic promotion.
