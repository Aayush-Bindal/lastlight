"""Synthetic regression sweep. No downloads, database or training."""
from datetime import date
from statistics import mean
from sky import SITES, sample_points, sunset
from twilight import forecast


def weather(low=0., mid=0., high=0., rain=0., rh=62.):
    return dict(low=low,mid=mid,high=high,rain=rain,rh=rh)


def checks():
    clear = weather()
    high = weather(high=.85)
    bank = weather(low=.95)
    cases = {
        "Clear": (clear,clear,.15),
        "Clear behind low bank": (clear,bank,.15),
        "High with open path": (high,clear,.15),
        "High behind low bank": (high,bank,.15),
        "High with heavy aerosol": (high,clear,1.6),
        "Rain and thick low cloud": (weather(.98,.90,.8,3.,97.),bank,.9),
        "Middle cloud": (weather(mid=.7),clear,.15),
        "High with layered bank": (high,weather(.97,.95,.8),.15)
    }
    runs = {name:[] for name in cases}
    for site,coords in SITES.items():
        for month in (3,6,9,12):
            target,bearing = sunset(date(2026,month,21),*coords)
            points = sample_points(*coords,bearing)
            scores = {}
            for name,(local,remote,aod) in cases.items():
                cells = [local]+[remote]*5
                data = dict(points=points,models={"fixture":cells},aod=aod,
                            windows={"fixture":{"-15":cells,"10":cells}})
                result = forecast(data,target,bearing,180)
                old,new = result["v04_index"], result["index"]
                assert 0<=new<=100 and all(0<=p["index"]<=100 for p in result["phases"])
                scores[name] = new
                runs[name].append((old,new))
            assert scores["High with open path"] > scores["High behind low bank"] > scores["Clear behind low bank"]
            assert scores["High with heavy aerosol"] < scores["High with open path"]
            assert scores["High with layered bank"] < scores["High behind low bank"]
            assert scores["Rain and thick low cloud"] < scores["Clear"]
            assert scores["Clear behind low bank"] < scores["Clear"] <= 30
            assert scores["Middle cloud"] > scores["Clear"]
            assert scores["High with open path"] > scores["Clear"]
    return runs


if __name__=="__main__":
    runs=checks()
    print("Synthetic cases only. No observed sunset ratings.")
    print("Scenario                       count   v0.4 mean   v0.5 mean   v0.5 range")
    for name,values in runs.items():
        old,new=zip(*values)
        print(f"{name:30} {len(old):4}    {mean(old):7.1f}     {mean(new):7.1f}    {min(new):4.1f} - {max(new):4.1f}")
