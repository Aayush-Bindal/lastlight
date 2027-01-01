"""Offline tests. All weather payloads and labels below are artificial."""
import json
import sqlite3
import unittest
from datetime import date, timedelta
from unittest.mock import patch
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

import sunset as cli
from sky import SITES, sunset, combine, sample_points, coordinates
from weather import retrieve, at, PAST, AIR, PRESSURES, archive_run
from records import connect, record, rate, dataset, site_key, import_ratings, backfill
from learn import corrected, split, compare, fit, evaluate

DAY = date(2026,12,10)
TARGET, BEARING = sunset(DAY, *SITES["patiala"])
POINTS = sample_points(*SITES["patiala"], BEARING)


def sample(low=0, high=.8, mid=.1):
    return dict(low=low, high=high, mid=mid, rh=60., rain=0.)


def fake_data(points, target, asof):
    # Deterministic test fixture, deliberately unrelated to human ratings.
    local = sample(.05, .55 if target.day%2 else .85)
    return dict(models={"ecmwf_ifs":[local]+[sample(0,0,0)]*3},
                aod=None, points=points, run_utc=None, warnings=[])


def mock_api(url, params):
    times = [int(TARGET.timestamp())//3600*3600 + i*3600 for i in range(3)]
    if url == AIR:
        return {"hourly":dict(time=times,aerosol_optical_depth=[.4,.5,.6])}
    return [dict(latitude=x,longitude=y,hourly=dict(time=times,cloud_cover_low=[0,20,20],
                 cloud_cover_mid=[20,30,30],cloud_cover_high=[70,80,80],
                 relative_humidity_2m=[70,80,80],precipitation=[5,0,0])) for x,y in POINTS]


class Geometry(unittest.TestCase):
    def test_reference(self):
        # Rounded local time and bearing from Timeanddate, 10 Dec 2026.
        refs = {"new-delhi":(17,24,244), "patiala":(17,24,244), "jaipur":(17,34,245),
                "srinagar":(17,21,243), "bhopal":(17,35,245), "mumbai":(18,1,246),
                "kochi":(18,4,247), "bengaluru":(17,53,247), "chennai":(17,42,247),
                "kolkata":(16,52,245), "guwahati":(16,31,245), "port-blair":(16,56,247)}
        self.assertEqual(set(refs),set(SITES))
        for site,(h,m,b) in refs.items():
            t,a = sunset(DAY,*SITES[site])
            self.assertLessEqual(abs((t-t.replace(hour=h,minute=m,second=0)).total_seconds()),90)
            self.assertLess(abs(a-b),1)

    def test_full_year(self):
        for i in range(365):
            day = date(2026,1,1)+timedelta(days=i)
            for lat,lon in SITES.values():
                t,a = sunset(day,lat,lon)
                self.assertEqual(t.date(),day)
                self.assertTrue(15 <= t.hour <= 20 and 230 < a < 310)
                pts = sample_points(lat,lon,a)
                self.assertTrue(all(p[1]>q[1] for p,q in zip(pts,pts[1:])))

    def test_season(self):
        self.assertLess(BEARING,270)
        self.assertGreater(sunset(date(2026,6,21),*SITES["patiala"])[1],270)
        self.assertEqual(site_key("patiala"),site_key("30.34,76.387"))
        with self.assertRaises(ValueError):
            coordinates("nan,80")


class Scoring(unittest.TestCase):
    def index(self, local, path, aod=.1):
        return combine({"model":[local]+[path]*3},aod,DAY,180)["index"]

    def test_same_overhead(self):
        self.assertGreater(self.index(sample(),sample(0,0,0)),65)
        self.assertLess(self.index(sample(),sample(1,0,0)),36)

    def test_cloud_layers(self):
        self.assertGreater(self.index(sample(0,1,0),sample()),self.index(sample(1,0,0),sample()))

    def test_haze_and_rain(self):
        dry = self.index(sample(),sample())
        self.assertLess(self.index(sample(),sample(),2.),dry)
        self.assertLess(self.index(dict(sample(),rain=3),sample()),dry)

    def test_disagreement(self):
        result = combine({"a":[sample()]*4,"b":[sample(1)]*4},.15,DAY,180)
        self.assertIn("mixed",result["verdict"])

    def test_invalid_path(self):
        for path in [[sample()],[sample()]*3+[sample(5)]]:
            with self.assertRaises(ValueError):
                combine({"a":path},None,DAY,180)


class Data(unittest.TestCase):
    def test_full_cloud_stays_in_range(self):
        hourly = {"time": [0, 3600], "v": [100, 100]}
        self.assertEqual(at(hourly, "v", 278), 100)
        hourly["v"][1] = 101
        with self.assertRaises(ValueError):
            at(hourly, "v", 278)

    def test_interpolation_and_accumulation(self):
        h = {"time":[0,3600],"v":[20,80]}
        self.assertEqual(at(h,"v",900),35)
        self.assertEqual(at(h,"v",900,accumulation=True),80)
        h["v"][1] = None
        with self.assertRaises(ValueError):
            at(h,"v",900)

    def test_two_models(self):
        item = retrieve(POINTS,TARGET,fetch=mock_api)
        self.assertEqual(len(item["models"]),3)
        self.assertTrue(.4 < item["aod"] < .5)
        self.assertEqual(item["models"]["gfs_global"][0]["rain"],0)

    def test_profile_above_ground_and_partial_response(self):
        def with_levels(url, params):
            payload = mock_api(url, params)
            if params.get("models") == "gfs_global":
                for part in payload:
                    part["elevation"] = 1000
                    for i, p in enumerate(PRESSURES):
                        self.assertIn(f"cloud_cover_{p}hPa", params["hourly"])
                        part["hourly"][f"cloud_cover_{p}hPa"] = [40] * 3
                        part["hourly"][f"geopotential_height_{p}hPa"] = [500 + 1500*i] * 3
                payload[1]["hourly"]["cloud_cover_500hPa"] = [None] * 3
            return payload
        cells = retrieve(POINTS, TARGET, fetch=with_levels)["models"]["gfs_global"]
        self.assertEqual(cells[0]["ground"], 1)
        self.assertEqual(cells[0]["profile"][0], [1, .4])
        self.assertNotIn("profile", cells[1])
        self.assertIn("high", cells[1])

    def test_degraded(self):
        def partial(url, params):
            if params.get("models") == "gfs_global":
                return mock_api(url,params)
            raise OSError("offline")
        data = retrieve(POINTS,TARGET,fetch=partial)
        self.assertEqual(len(data["warnings"]),3)
        self.assertIsNone(data["aod"])
        self.assertEqual(list(data["models"]),["gfs_global"])

    def test_no_silent_clear(self):
        def bad(url,params):
            result = mock_api(url,params)
            result[2]["hourly"]["cloud_cover_low"] = [None,None]
            return result
        with self.assertRaises(ValueError):
            retrieve(POINTS,TARGET,fetch=bad)

    def test_replay(self):
        asof = TARGET-timedelta(hours=3)
        self.assertGreaterEqual(asof-archive_run(asof),timedelta(hours=7))
        def archived(url,params):
            self.assertEqual(url,PAST)
            self.assertTrue(params["run"].endswith("00:00"))
            return mock_api(url,params)
        self.assertIsNone(retrieve(POINTS,TARGET,asof,archived)["aod"])


class Workflow(unittest.TestCase):
    def setUp(self):
        self.db = connect(":memory:")
        self.addCleanup(self.db.close)

    def snap(self, hours, get=fake_data):
        return record(self.db,"patiala",DAY,get=get,
                      clock=lambda: TARGET-timedelta(hours=hours))

    def test_cache_and_clock(self):
        def complete(*args):
            return dict(fake_data(*args), aod=.3)
        self.assertFalse(self.snap(3, complete)[1])
        self.assertTrue(self.snap(2)[1])
        self.assertFalse(self.snap(.8)[1])
        with self.assertRaises(ValueError):
            self.snap(-1)

    def test_retry_missing_aerosols(self):
        self.assertFalse(self.snap(3)[1])
        self.assertTrue(self.snap(2.8)[1])
        self.assertFalse(self.snap(2.75)[1])

    def test_rating_integrity(self):
        with self.assertRaises(ValueError):
            rate(self.db,"patiala",DAY,4,now=TARGET)
        rate(self.db,"patiala",DAY,4,now=TARGET+timedelta(hours=2))
        with self.assertRaises(sqlite3.IntegrityError):
            rate(self.db,"patiala",DAY,5,now=TARGET+timedelta(hours=2))

    def test_one_evening_one_vote(self):
        self.snap(4)
        self.snap(.7)
        for i,v in enumerate([4,5,2]):
            rate(self.db,"patiala",DAY,v,str(i),now=TARGET+timedelta(hours=1))
        rows = dataset(self.db)
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["y"],1)
        self.assertAlmostEqual(rows[0]["f"]["lead"],4/12)
        rate(self.db,"patiala",DAY,2,"tie",now=TARGET+timedelta(hours=1))
        self.assertFalse(dataset(self.db))

    def test_replay_isolation_and_fit(self):
        for i in range(20):
            day = DAY-timedelta(days=i+1)
            for name in ("patiala","kochi"):
                record(self.db,name,day,180,get=fake_data,clock=lambda:TARGET)
                rate(self.db,name,day,2 if i%3 else 5,now=TARGET)
        self.assertFalse(dataset(self.db))
        rows = dataset(self.db,kind="replay")
        train,test,cutoff = split(rows,site_key("kochi"))
        self.assertEqual(len(train),16)
        self.assertEqual(len(test),4)
        self.assertLess(max(r["day"] for r in train),cutoff)
        self.assertFalse({r["site"] for r in train} & {r["site"] for r in test})
        model = json.loads(json.dumps(fit(train)))
        self.assertTrue(0 < corrected(test[0]["f"],model) < 1)
        self.assertEqual(compare(rows)["test"],8)

    def test_ties(self):
        r = evaluate([dict(f={},y=y) for y in (0,1,0)],lambda f:.5)
        self.assertAlmostEqual(r["recall"],1/3,places=4)

    def test_training_rejects_single_class(self):
        with self.assertRaises(ValueError):
            fit([dict(y=1)])

    def test_import_and_replay(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"rows.csv"
            path.write_text('site,day,stars,observer\n"30.340,76.387",2024-12-01,2,abc\n')
            self.assertEqual(import_ratings(self.db,path,now=TARGET),1)
            self.assertEqual(import_ratings(self.db,path,now=TARGET),0)
            self.assertEqual(backfill(self.db,180,5,get=fake_data),(1,[]))
            self.assertEqual(backfill(self.db,180,5,get=fake_data),(0,[]))
            self.assertEqual(len(dataset(self.db,kind="replay")),1)

    def test_import_rollback(self):
        with TemporaryDirectory() as folder:
            path = Path(folder)/"rows.csv"
            path.write_text('site,day,stars,observer\nkochi,2026-11-02,4,x\nkochi,2026-11-02,1,x\n')
            with self.assertRaises(ValueError):
                import_ratings(self.db,path,now=TARGET)
            self.assertEqual(self.db.execute("SELECT count(*) FROM ratings").fetchone()[0],0)

    def test_isolating_direction(self):
        a = combine({"a":[sample()]*4},.4,DAY,180)["features"]
        b = combine({"a":[sample()]+[sample(1)]*3},.4,DAY,180)["features"]
        self.assertEqual(a["no_path"],b["no_path"])
        self.assertGreater(a["base"],b["base"])

    def test_cli_export(self):
        with TemporaryDirectory() as folder:
            db = Path(folder)/"test.db"
            out = Path(folder)/"test.json"
            conn = connect(db)
            for i in range(10):
                day = DAY-timedelta(days=i+1)
                record(conn,"kochi",day,180,get=fake_data,clock=lambda:TARGET)
                rate(conn,"kochi",day,2 if i%2 else 5,now=TARGET)
            conn.close()
            args = ["sunset.py","--db",str(db),"train","--kind","replay","--export",str(out)]
            with patch("sys.argv",args), redirect_stdout(StringIO()):
                cli.main()
            self.assertEqual(json.loads(out.read_text())["events"],10)


if __name__ == "__main__":
    unittest.main()
