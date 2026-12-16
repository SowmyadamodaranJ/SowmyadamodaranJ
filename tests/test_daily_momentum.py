#!/usr/bin/env python3
"""Unit and validation tests for the Daily Momentum & Streak Pulse generator."""

from __future__ import annotations

import datetime as dt
import json
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import generate_daily_momentum as gdm  # noqa: E402


class DailyMomentumTests(unittest.TestCase):
    def test_compute_streaks_active_today(self) -> None:
        days = [
            {"date": "2026-12-10", "count": 2, "level": 1},
            {"date": "2026-12-11", "count": 4, "level": 2},
            {"date": "2026-12-12", "count": 1, "level": 1},
            {"date": "2026-12-13", "count": 0, "level": 0},
            {"date": "2026-12-14", "count": 3, "level": 2},
            {"date": "2026-12-15", "count": 5, "level": 3},
            {"date": "2026-12-16", "count": 2, "level": 1},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertEqual(res["current_streak"], 3)
        self.assertEqual(res["longest_streak"], 3)
        self.assertEqual(res["active_days"], 6)

    def test_compute_streaks_active_yesterday_still_alive(self) -> None:
        days = [
            {"date": "2026-12-14", "count": 2, "level": 1},
            {"date": "2026-12-15", "count": 4, "level": 2},
            {"date": "2026-12-16", "count": 0, "level": 0},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertEqual(res["current_streak"], 2)
        self.assertEqual(res["longest_streak"], 2)

    def test_compute_streaks_broken(self) -> None:
        days = [
            {"date": "2026-12-13", "count": 5, "level": 3},
            {"date": "2026-12-14", "count": 4, "level": 2},
            {"date": "2026-12-15", "count": 0, "level": 0},
            {"date": "2026-12-16", "count": 0, "level": 0},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertEqual(res["current_streak"], 0)
        self.assertEqual(res["longest_streak"], 2)

    def test_graceful_unavailable_render(self) -> None:
        cal_unavail = {
            "status": "unavailable",
            "source": "Unavailable (URLError)",
            "total_contributions": None,
            "days": [],
            "current_streak": None,
            "current_range": "Data unavailable",
            "longest_streak": None,
            "longest_range": "Data unavailable",
            "active_days": None,
        }
        act_unavail = {
            "status": "unavailable",
            "events_7d": None,
            "commits_7d": None,
            "last_event_ist": "Unavailable",
            "recent_repos": [],
        }
        progress = {"entries": []}
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "streak-pulse.svg"
            dm = Path(tmp) / "daily-momentum.svg"
            wr = Path(tmp) / "weekly-review.md"
            gdm.render_streak_pulse_svg(cal_unavail, sp)
            gdm.render_daily_momentum_svg(cal_unavail, act_unavail, progress, dm)
            gdm.render_weekly_review_md(cal_unavail, act_unavail, progress, wr)

            ET.parse(sp)
            ET.parse(dm)
            self.assertIn("--", sp.read_text(encoding="utf-8"))
            self.assertIn("Unavailable", dm.read_text(encoding="utf-8"))
            self.assertIn("Weekly Momentum Review", wr.read_text(encoding="utf-8"))

    def test_load_daily_progress_preserves_and_deduplicates(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "progress.json"
            p.write_text(
                json.dumps(
                    {
                        "entries": [
                            {"date": "2026-12-15", "coding_problems_solved": 3},
                            {"date": "2026-12-14", "coding_problems_solved": 2},
                            {"date": "2026-12-15", "coding_problems_solved": 99},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            loaded = gdm.load_daily_progress(p)
            self.assertEqual([e["date"] for e in loaded["entries"]], ["2026-12-14", "2026-12-15"])
            self.assertEqual(loaded["entries"][1]["coding_problems_solved"], 3)


if __name__ == "__main__":
    unittest.main(verbosity=2)
