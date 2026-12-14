"""Deterministic tests for the separate light paths and paired evaluation."""
import unittest
from datetime import timedelta
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError
from .test_model import POINTS, TARGET, BEARING, mock_api, sample, DAY
from weather import retrieve, download
from sky import sample_points
from twilight import altitude, elevation, light_path, forecast, frame
from learn import audit_scores
from records import connect, record, rate, dataset


def scene(local, path):
    m = [local]+[path]*5
    return dict(models={"x":m},points=POINTS,aod=.2,windows={"x":{"-15":m,"10":m}})


class Twilight(unittest.TestCase):
    def test_westward_grid_and_side_fallback(self):
        points = sample_points(*POINTS[0], 270, wide=True)
        self.assertEqual(len(points), 16)
        self.assertEqual(points[:6], sample_points(*POINTS[0], 270))
        for i in range(1, 6):
            self.assertLess(points[i+5][0], points[i][0])
            self.assertGreater(points[i+10][0], points[i][0])
        # A provider returning just the central six points still supports twilight.
        data = retrieve(sample_points(*POINTS[0], BEARING, wide=True), TARGET, fetch=mock_api)
        self.assertTrue(data["warnings"])
        result = forecast(data, TARGET, BEARING, 180)
        self.assertEqual(len(result["phases"]), 3)
        self.assertIsNone(result["look"])
        self.assertIsNone(result["shift_range"])

    def test_direction_requires_consensus_and_complete_phases(self):
        cells = [sample(0,0,0)] * 16
        cells[6] = sample(0,1,0)
        models = {k:cells for k in ("ecmwf_ifs", "gfs_global")}
        data = dict(models=models, aod=.1, points=sample_points(*POINTS[0], BEARING, wide=True),
                    windows={k:{"-15":cells, "10":cells} for k in models})
        result = forecast(data, TARGET, BEARING, 180)
        self.assertEqual(result["look"], "left")
        self.assertTrue(result["shift_sensitive"])
        self.assertGreater(result["v04_index"], result["v03_index"])
        self.assertGreater(result["index"], result["shift_range"][0])
        self.assertLess(result["index"], result["shift_range"][1])
        del data["windows"]["ecmwf_ifs"]["10"]
        partial = forecast(data, TARGET, BEARING, 180)
        self.assertIsNone(partial["look"])
        self.assertIsNone(partial["shift_range"])

    def test_uniform_clouds_have_no_spatial_bonus(self):
        cells = [sample(.1,.6,.2)] * 16
        data = dict(models={"ecmwf_ifs":cells}, aod=.35, points=sample_points(*POINTS[0], BEARING, wide=True),
                    windows={"ecmwf_ifs":{"-15":cells, "10":cells}})
        result = forecast(data, TARGET, BEARING, 180)
        self.assertEqual(result["v04_index"], result["v03_index"])
        self.assertEqual(result["shift_range"], [result["index"]] * 2)
        self.assertFalse(result["shift_sensitive"])

    def test_earth_shadow(self):
        pts = [sample(0,0,0)]*6
        self.assertEqual(light_path(pts,4,-2.5),0)
        self.assertEqual(light_path(pts,10,-2.5),1)
        self.assertGreater(altitude(4,0,250),8)

    def test_sun_descends(self):
        self.assertGreater(elevation(30,244,-15),0)
        self.assertAlmostEqual(elevation(30,244,0),-.833)
        self.assertLess(elevation(30,244,10),-2)

    def test_hidden_sun(self):
        m = scene(sample(0,.85,0),sample(1,0,0))
        result = forecast(m,TARGET,BEARING,180)
        self.assertLess(result["legacy_index"],10)
        self.assertTrue(36 < result["v04_index"] < 65)
        self.assertGreater(result["index"], 36)
        unobstructed = scene(sample(0,.85,0),sample(0,0,0))
        self.assertLess(result["index"], forecast(unobstructed,TARGET,BEARING,180)["index"])
        self.assertIn("uncertain",result["verdict"])

    def test_cloud_colour_needs_illuminated_cloud(self):
        clear = sample(0,0,0)
        plain = forecast(scene(clear,clear),TARGET,BEARING,180)
        self.assertEqual((plain["v04_index"], plain["index"]), (60,30))
        self.assertEqual(plain["verdict"], "muted")
        mid = sample(0,0,.55)
        self.assertGreater(forecast(scene(mid,clear),TARGET,BEARING,180)["index"], plain["index"])
        self.assertLess(forecast(scene(sample(1,0,0),clear),TARGET,BEARING,180)["index"], plain["index"])
        # Same cloud cover. The lit side is less favourable before sunset,
        # the base is lit at sunset, then Earth's shadow takes it away.
        cells = [mid]+[clear]*5
        peak = frame(cells,-.833,.1)
        self.assertGreater(peak["mid_glow"], frame(cells,2,.1)["mid_glow"])
        self.assertEqual(frame(cells,-3,.1)["mid_glow"], 0)
        self.assertGreater(frame([sample(0,.7,0)]+[clear]*5,-3,.1)["high_glow"], 0)
        self.assertGreater(frame([sample(.25,0,0)]+[clear]*5,-.833,.1)["low_glow"], 0)

    def test_stacked_cloud_exposes_the_lower_base_first(self):
        # At -2.3 degrees the lower level is in shadow. A higher level
        # directly above it should count only where it extends beyond it.
        def glow(base):
            local = dict(sample(0,0,.8), ground=.2, profile=[[3.5,base],[7.,.8]])
            return frame([local]+[sample(0,0,0)]*5,-2.3,.2)["mid_glow"]
        self.assertEqual(glow(.8), 0)
        self.assertGreater(glow(0), glow(.4))
        self.assertAlmostEqual(glow(0)/2, glow(.4))

    def test_distant_low_cloud_does_not_stop_high_ray(self):
        p = [sample(0,0,0)]*6
        p[-1] = sample(1,0,0)
        self.assertEqual(light_path(p,10,-.833),1)
        self.assertLess(light_path(p,10,-2.8),1)

    def test_sunward_cloud(self):
        pts = [sample(0,0,0)]*6
        clear = frame(pts,-.83,.1)
        pts[1] = sample(0,1,0)
        self.assertGreater(frame(pts,-.83,.1)["glow"], clear["score"])

    def test_weather_timing(self):
        data = retrieve(POINTS,TARGET,fetch=mock_api)
        before = forecast(data,TARGET,BEARING,180)
        for name in data["models"]:
            data["windows"][name]["-15"] = [sample(1,0,0)]*6
        after = forecast(data,TARGET,BEARING,180)
        self.assertLess(after["index"],before["index"])
        self.assertEqual(before["legacy_index"],after["legacy_index"])
        self.assertEqual(len(after["phases"]),3)

    def test_missing_phase_is_not_clear(self):
        data = retrieve(POINTS,TARGET,fetch=mock_api)
        del data["windows"]["ecmwf_ifs"]["10"]
        result = forecast(data,TARGET,BEARING,180)
        self.assertEqual(len(result["phases"]),2)
        self.assertEqual(result["features"]["missing_window"],1)

    def test_missing_extended_path(self):
        def broken(url,params):
            response = mock_api(url,params)
            if isinstance(response,list):
                response[4]["hourly"]["cloud_cover_high"][0] = None
            return response
        result = forecast(retrieve(POINTS,TARGET,fetch=broken),TARGET,BEARING,180)
        self.assertEqual(result["v04_index"],result["legacy_index"])
        self.assertEqual(result["mode"], "sunset only")
        self.assertEqual([p["minutes"] for p in result["phases"]], [0])
        self.assertEqual(result["phases"][0]["index"], result["index"])
        self.assertTrue(result["features"]["missing_window"])
        data = scene(sample(0,0,0), sample(0,0,0))
        data["models"]["x"] = data["models"]["x"][:4]
        self.assertEqual(forecast(data,TARGET,BEARING,180)["index"], 30)

    def test_archive_single_fallback(self):
        def single(url,params):
            self.assertNotIn("start_date",params)
            if "," in str(params["latitude"]):
                raise HTTPError(url,400,"bad",{},None)
            return mock_api(url,params)[POINTS.index((params["latitude"],params["longitude"]))]
        result = retrieve(POINTS,TARGET,TARGET-timedelta(hours=3),single)
        self.assertEqual(len(result["models"]),3)

    def test_error_message(self):
        err = HTTPError("https://example.org",400,"bad",{},BytesIO(b'{"reason":"bad run"}'))
        with patch("weather.urlopen",side_effect=err), self.assertRaisesRegex(HTTPError,"bad run"):
            download("https://example.org",{})

    def test_paired_pipeline(self):
        db=connect(":memory:")
        self.addCleanup(db.close)
        def get(points,t,a):
            return retrieve(points,t,a,mock_api)
        record(db,"patiala",DAY,180,get=get,clock=lambda:TARGET+timedelta(hours=2))
        rate(db,"patiala",DAY,5,now=TARGET+timedelta(hours=2))
        self.assertFalse(dataset(db,45,"replay"))
        report=audit_scores(dataset(db,180,"replay"))
        self.assertEqual(report["overall"]["events"],1)
        self.assertEqual(report["overall"]["worthwhile"],1)
        from benchmark import benchmark
        self.assertFalse(dataset(db,180,"live",diagnose=True))
        rows = dataset(db,180,"replay",diagnose=True)
        self.assertEqual(benchmark(rows)["matched_evenings"], 1)
        self.assertFalse(rows[0]["diagnostics"]["has_cams_aod"])
        self.assertTrue(rows[0]["diagnostics"]["run_utc"])
