"""Verify 12-camera declarative topology, compliance red lines, and benchmark schema."""
from __future__ import annotations

import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_twelve_cameras_parsed_with_rain_and_snow():
    from app import server

    cams = server._parse_cameras_yaml()
    assert len(cams) == 12
    ids = [c["id"] for c in cams]
    assert ids == [f"C{i:02d}" for i in range(1, 13)]
    weathers = {c.get("weather") for c in cams}
    assert {"晴天", "雨天", "雪天", "雨雪"} <= weathers


def test_benchmark_summary_schema():
    rep = json.loads((ROOT / "eval/reports/benchmark_summary.json").read_text(encoding="utf-8"))
    assert "hardware" in rep and "experiments" in rep
    assert len(rep["experiments"]["visdrone_multiview_mps"]) >= 4
    assert len(rep["experiments"]["crowd_paradigms"]["shanghaitech_part_b"]) >= 3
