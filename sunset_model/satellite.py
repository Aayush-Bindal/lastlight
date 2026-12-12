"""Inspect daytime NASA Aqua cloud maps along Saanjh's sunset path."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timezone
from io import BytesIO
import json
from math import floor
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen
import xml.etree.ElementTree as ET

from sky import DISTANCES, coordinates, sample_points, sunset

GIBS = "https://gibs.earthdata.nasa.gov"
SIZE = 512
LAYERS = {
    "cloud_top_m": ("Cloud_Top_Height_Day", "Cloud_Top_Height"),
    "optical_thickness": ("Cloud_Optical_Thickness", "Cloud_Optical_Thickness"),
}


def map_url(layer, day, bounds):
    return GIBS + "/wms/epsg4326/best/wms.cgi?" + urlencode(dict(
        SERVICE="WMS", REQUEST="GetMap", VERSION="1.1.1", LAYERS="MODIS_Aqua_" + layer,
        STYLES="", FORMAT="image/png", TRANSPARENT="TRUE", SRS="EPSG:4326",
        BBOX=",".join(map(str, bounds)), WIDTH=SIZE, HEIGHT=SIZE, TIME=day.isoformat()))


def legend(xml):
    # Report NASA's bins verbatim, including the open-ended highest cloud class.
    colors = {}
    for group in ET.fromstring(xml).findall("ColorMap"):
        for entry in group.findall("./Entries/ColorMapEntry"):
            if entry.get("transparent") != "false" or not entry.get("value"):
                continue
            rgb = tuple(map(int, entry.get("rgb").split(",")))
            colors[rgb] = dict(interval=entry.get("value"), layer=group.get("title"))
    if not colors:
        raise ValueError("NASA returned an empty colour scale")
    return colors


def sample(image, colors, bounds, point):
    west, south, east, north = bounds
    lat, lon = point
    x = floor((lon-west) / (east-west) * image.width)
    y = floor((north-lat) / (north-south) * image.height)
    red, green, blue, alpha = image.getpixel((x, y))
    if alpha == 0:
        return {"missing": "no retrieval"}
    if alpha != 255 or (red, green, blue) not in colors:
        return {"missing": "unrecognised colour"}
    return colors[red, green, blue]


def download(url):
    with urlopen(url, timeout=30) as response:
        return response.read()


def inspect(site, day, folder):
    from PIL import Image
    point = coordinates(site)
    target, bearing = sunset(day, *point)
    points = sample_points(*point, bearing)
    lat, lon = zip(*points)
    # Use a square latitude/longitude grid with a margin around the path.
    x, y = (min(lon)+max(lon))/2, (min(lat)+max(lat))/2
    half = max(max(lon)-min(lon), max(lat)-min(lat))/2 + .3
    bounds = tuple(round(v, 4) for v in (x-half, y-half, x+half, y+half))
    sources = {"true_color": map_url("CorrectedReflectance_TrueColor", day, bounds)}
    for key, (layer, palette) in LAYERS.items():
        sources[key] = map_url(layer, day, bounds)
        sources[key+"_legend"] = GIBS + "/colormaps/v1.3/MODIS_VIIRS_" + palette + ".xml"
    with ThreadPoolExecutor(max_workers=4) as pool:
        files = dict(zip(sources, pool.map(download, sources.values())))
    rows = [dict(km=km, point=p) for km, p in zip(DISTANCES, points)]
    for key in ("true_color", *LAYERS):
        with Image.open(BytesIO(files[key]), formats=["PNG"]) as image:
            if image.size != (SIZE, SIZE):
                raise ValueError("Unexpected NASA map size")
            rgba = image.convert("RGBA")
            if key == "true_color":
                if not rgba.getchannel("A").getbbox():
                    raise ValueError("No daytime imagery for this date and location")
                continue
            scale = legend(files[key+"_legend"])
            for row in rows:
                row[key] = sample(rgba, scale, bounds, row["point"])
    report = dict(source="NASA EOSDIS GIBS / Aqua MODIS daytime daily mosaic",
                  day=day.isoformat(), sunset=target.isoformat(), bearing=bearing,
                  retrieved_utc=datetime.now(timezone.utc).isoformat(), bounds_wsen=bounds,
                  sources=sources, samples=rows, use="Retrospective only. Overpass and release times unknown.")
    folder.mkdir(parents=True, exist_ok=False)
    for key, content in files.items():
        (folder / (key + (".xml" if key.endswith("_legend") else ".png"))).write_bytes(content)
    (folder / "report.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", help="pilot name or latitude,longitude")
    parser.add_argument("day", type=date.fromisoformat)
    parser.add_argument("folder", type=Path, help="new output directory under local-data")
    args = parser.parse_args()
    try:
        for row in inspect(args.site, args.day, args.folder):
            print(row["km"], "km", row["cloud_top_m"], row["optical_thickness"])
    except ModuleNotFoundError:
        parser.exit(1, "Install Pillow to read NASA satellite maps.\n")
    except (OSError, ValueError, ET.ParseError) as error:
        parser.exit(1, f"Satellite inspection failed. {error}\n")
