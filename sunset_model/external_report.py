"""Render only local aggregate research results, with no embedded photos or user records."""
import json
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "local-data"


def main():
    template = Path(__file__).with_suffix(".html").read_text(encoding="utf8")
    results = {key: json.loads((DATA / key / "results.json").read_text(encoding="utf8"))
               for key in ("stanford", "brown")}
    payload = json.dumps(results, allow_nan=False).replace("<", r"\u003c")
    (DATA / "research-report.html").write_text(template.replace("/*results*/null", payload), encoding="utf8")


if __name__ == "__main__":
    main()
