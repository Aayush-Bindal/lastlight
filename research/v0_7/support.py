"""Exploratory check. Taper the adjustment when the second forecast also scores high."""

import numpy as np
import pandas as pd

from research.sky_study.common import save

from .adjust import HIGH, checked
from .high_scores import performance
from .oof import CACHE
from .outcomes import EXTRA, VIEWS


def supported(percentile, adjusted, peer):
    p, a, b = map(checked, (percentile, adjusted, peer))
    if not len(p) == len(a) == len(b) or (a > p).any():
        raise ValueError("Mismatched forecast columns")
    # Only return part of the discount. Never exceed the initial percentile.
    fraction = np.clip((b - HIGH) / (1 - HIGH), 0, 1)
    return a + (p - a) * fraction


def evaluate(df, keys):
    if df.duplicated(keys).any():
        raise ValueError("Repeated evening")
    results = {}
    for name, peer in (("single", "temporal"), ("temporal", "single")):
        part = df[keys + ["actual", "good"]].copy()
        part["percentile"] = df[name + "_percentile"]
        part["adjusted"] = df[name + "_adjusted"]
        part["supported"] = supported(
            part.percentile, part.adjusted, df[peer + "_percentile"]
        )
        stats = performance(part, methods=("percentile", "adjusted", "supported"))
        a = stats["methods"]["supported"]
        high = a["thresholds"]["80"]
        print(
            name,
            len(part),
            "MAE",
            round(a["mae"] * 100, 2),
            "hits",
            high["hits"],
            "false",
            high["false"],
            "90+",
            a["thresholds"]["90"]["called"],
        )
        results[name] = stats
    return results


def study():
    results = {}
    for method in ("transfer", "cities", "later"):
        print(method)
        keys = ["city", "day"]
        data = []
        labels = None
        for name in ("single", "temporal"):
            table = (
                pd.read_csv(CACHE / f"{name}-{method}.csv").set_index(keys).sort_index()
            )
            if labels is not None:
                pd.testing.assert_frame_equal(labels, table[["good", "actual"]])
            else:
                labels = table[["good", "actual"]]
            data.append(table[["percentile", "adjusted"]].add_prefix(name + "_"))
        results[method] = evaluate(
            pd.concat([labels, *data], axis=1).reset_index(), keys
        )
    external = pd.read_csv(CACHE / "external.csv")
    for group, sites in [
        ("season", VIEWS),
        ("new_sites", EXTRA),
        ("parks", ("seki", "yose")),
        ("burnaby", ("burnaby",)),
    ]:
        print(group)
        results[group] = evaluate(external[external.site.isin(sites)], ["site", "day"])
    save(CACHE / "support.json", results)


if __name__ == "__main__":
    study()
