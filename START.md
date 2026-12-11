# Lastlight and Sunset India v0.2

The model and the design preview are independent. No example score is a training label.

## Model

Open sunset_model in PowerShell. Use Python 3.10 or newer.

    python sunset.py demo
    python sunset.py replay patiala 2026-12-09 --lead 180
    python sunset.py predict patiala

See sunset_model/README.md to preserve previous ratings and compare versions. The forecast commands need an internet connection.

## Preview

Open lastlight/index.html directly for the sample layout. For a local PWA test from the extracted root run the command below, then visit http://127.0.0.1:8241/ in a compatible browser.

    python -m http.server 8241 --bind 127.0.0.1 --directory lastlight

Use Ctrl+C to stop. Installation requires a supported browser and localhost or HTTPS. The manifest and service worker are included. The dates switch between fixed examples. The illustration is generated artwork. No live requests, location access, accounts, uploads or feedback storage are connected to this interface.
