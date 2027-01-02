"""Private replay of public Project Sunset thumbnails. No web application dependencies."""

from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "local-data/burnaby"
DAYS = [date(2026, 11, 12) + timedelta(days=i) for i in range(50)]
POINT = (49.25, -122.97)  # public city proxy from research.sky_study.burnaby
REV = "60e4de2b40ab0f2df40d758831db9c0b38c7162b"
REPORT_SHA = "178d143536058b602d3bb312bfc758f8c1a84256bf891aeaf9209d964d16dfdc"
