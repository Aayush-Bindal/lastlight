# What makes Saanjh miss a sunset?

Keep v0.5 fixed. Pause new fits until we can separate errors in the forecast weather, errors in how Saanjh interprets it, and differences between camera colour and what people enjoyed.

## First, get the question right

The [Burnaby comparison](burnaby/README.md) shows why ordering and advice must be checked separately. The former v0.6 comparison ranked the strongest evening third but gave it only 27.1. In the [v0.8 study](v0_8/README.md) the same 36-point boundary caught all three colourful evenings and flagged nine grey ones. Those are camera labels. Moving a threshold on this example would tell us very little about visitors in India.

The [Stanford sunset study](https://cs.stanford.edu/~emmap1/sunset_paper.pdf) checked selected photographs from high-posting and median days. Its daily scores measure posting activity. [Leo Mancini's New York project](https://leomancini.net/sunset-quality-predictor) collected one-to-five-star judgements from people watching sequences around sunset. Its [rating tool](https://leomancini.net/sunset-quality-training-data-builder) describes storage in Airtable. The [public repository](https://github.com/leomancini/sunset-quality-predictor) includes dated pre-sunset composites and rating code. I could not verify a downloadable table of human votes or permission to reuse them.

**Practical next step.** Use the existing rating flow and a small independent panel. Keep a pre-sunset forecast for every scheduled evening, including boring ones. Ask participants to rate what they saw before revealing the score. Track whether there was any colour separately from whether going outside was worthwhile. A sequence across the viewing window is better evidence for a short glow than one frame centred on the sun. Only use photos with matching explicit consent.

## What to check when a forecast is wrong

| Question | Evidence to compare | Interpretation |
| --- | --- | --- |
| Was the weather forecast wrong? | Compare the issued low, middle and high cloud layers and timing with a timestamped sky sequence and available satellite observations. Examine the path towards the sun as well as overhead. | A misplaced or mistimed cloud bank calls for investigating the weather input. A correct cloud forecast with the wrong advice points elsewhere. |
| Was the view blocked despite promising clouds? | If available under the IMD agreement, compare observed visibility, humidity and haze with the saved aerosol estimate and its missing-data flag. Record the station distance and observation time. | Look for false alarms concentrated on low-visibility evenings. Separate soft haze, fog and missing aerosol data before considering changes. |
| Did the camera and the observer see different things? | Compare the window of peak glow, the camera view and the direction the observer faced. Separate sky appeal from exposure, foreground and obstruction. | Report disagreements. A photograph, a city posting count and an outing verdict answer different questions. |
| Are the scores too high or too low? | For each fixed lead and existing score band, count rated evenings, worthwhile votes, false alarms and misses. Also check the fraction of scheduled evenings that got rated. | Good ordering with frequent misses suggests a scale or advice problem. Poor ordering is a different issue. Never infer a probability from the score alone. |

## Evidence and limits for India

- [Lee and colleagues](https://pubmed.ncbi.nlm.nih.gov/29047482/) found that clear twilight colour depends on viewing direction and some turbidity can enhance colour toward the sun. [Saito and colleagues](https://www.jstage.jst.go.jp/article/sola/9/0/9_2013-004/_article) observed a darker, bluer horizon with increasing aerosol optical depth in their study. Neither supplies a universal aerosol correction for cloudy Indian evenings.
- [Research on South Asian haze](https://acp.copernicus.org/articles/20/14457/2020/) examines the interaction between moisture and aerosols. That makes surface visibility and humidity useful checks alongside column aerosol depth. It does not establish that haze caused a particular missed sunset.
- [ISRO's INSAT-3D cloud optical thickness documentation, section 11.10](https://mosdac.gov.in/docs/Incremental-ATBD-12Feb2020.pdf#page=127) specifies daytime retrieval and cautions about multiple layers, thin clouds and uneven coverage. Check product version, quality flags and actual availability. Do not treat a missing twilight retrieval as clear sky.

## First evaluation

Use the existing [India pilot](sky_study/README.md) with v0.5 as the primary forecast. Start with a fixed 45-minute lead, then compare a three-hour issue separately where both exist. Keep prospective observations apart from the previously examined Patiala evenings. Count missed captures, unpaired ratings and nonresponses. Use the [private evaluation workflow](v0_7/HIGH_SCORES.md#private-website-feedback) for submitted data. Never borrow another visitor's forecast. Observations that arrive after the forecast cutoff can diagnose errors only.

Report results by site, season and lead, including intervals and denominators. Keep later dates and entire locations untouched for any future decision. No threshold selection or training is part of this investigation.
