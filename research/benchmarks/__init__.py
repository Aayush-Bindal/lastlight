"""Offline studies can use the CLI modules without adding research to the API."""
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
DATA = PROJECT / "local-data"
model = str(PROJECT / "sunset_model")
if model not in sys.path:
    sys.path.insert(0, model)
