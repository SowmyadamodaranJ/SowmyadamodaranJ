#!/usr/bin/env python3
"""Unit and regression tests for SD's Daily Momentum, Streak Pulse & Coding Profiles generator."""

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
        self.assertFalse(res["is_stale"])

    def test_compute_streaks_active_yesterday_still_alive(self) -> None:
        days = [
            {"date": "2026-12-14", "count": 2, "level": 1},
            {"date": "2026-12-15", "count": 4, "level": 2},
            {"date": "2026-12-16", "count": 0, "level": 0},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertEqual(res["current_streak"], 2)
        self.assertEqual(res["longest_streak"], 2)
        self.assertFalse(res["is_stale"])

    def test_compute_streaks_broken_and_missing_days(self) -> None:
        days = [
            {"date": "2026-12-10", "count": 3, "level": 2},
            {"date": "2026-12-11", "count": 2, "level": 1},
            {"date": "2026-12-13", "count": 5, "level": 3},
            {"date": "2026-12-14", "count": 4, "level": 2},
            {"date": "2026-12-15", "count": 0, "level": 0},
            {"date": "2026-12-16", "count": 0, "level": 0},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertEqual(res["current_streak"], 0)
        self.assertEqual(res["longest_streak"], 2)

    def test_compute_streaks_stale_calendar_not_reported_active(self) -> None:
        days = [
            {"date": "2026-12-10", "count": 3, "level": 2},
            {"date": "2026-12-11", "count": 4, "level": 2},
            {"date": "2026-12-12", "count": 5, "level": 3},
        ]
        res = gdm.compute_streaks(days, reference_date=dt.date(2026, 12, 16))
        self.assertTrue(res["is_stale"])
        self.assertEqual(res["current_streak"], 0)
        self.assertIn("Stale calendar", res["current_range"])
        self.assertEqual(res["longest_streak"], 3)

    def test_parse_leetcard_and_codechef(self) -> None:
        lc_sample = (
            '<text id="ranking">#436627</text>'
            '<text id="total-solved-text">342</text>'
            '<text id="easy-solved-count">226 / 980</text>'
            '<text id="medium-solved-count">110 / 2162</text>'
            '<text id="hard-solved-count">6 / 1001</text>'
        )
        lc = gdm.parse_leetcard_svg(lc_sample)
        self.assertEqual(lc["total_solved"], 342)
        self.assertEqual(lc["easy"], (226, 980))
        self.assertEqual(lc["rank"], "#436627")

        cc_sample = (
            '<div class="rating-number"> 902 </div>'
            '<div class="rating-star"><span>&#9733;</span></div>'
            '<h3>Total Problems Solved: 314</h3>'
            '<small>(Highest Rating 903)</small>'
        )
        cc = gdm.parse_codechef_html(cc_sample)
        self.assertEqual(cc["rating"], 902)
        self.assertEqual(cc["highest_rating"], 903)
        self.assertEqual(cc["problems_solved"], 314)
        self.assertEqual(cc["stars"], "1★")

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
            "latest_date": None,
            "is_stale": True,
        }
        act_unavail = {
            "status": "unavailable",
            "events_7d": None,
            "observed_commits_7d": None,
            "last_event_ist": "Unavailable",
            "recent_repos": [],
        }
        lc_unavail = {"status": "unavailable", "username": "Sowmya_damodaran", "rank": "Unavailable", "total_solved": None}
        cc_unavail = {"status": "unavailable", "username": "damodaran_2007", "rating": None, "highest_rating": None, "problems_solved": None, "stars": "Unavailable"}
        progress = {"entries": []}
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "streak-pulse.svg"
            ac = Path(tmp) / "contribution-arcade.svg"
            dm = Path(tmp) / "daily-momentum.svg"
            cp = Path(tmp) / "coding-profiles.svg"
            wr = Path(tmp) / "weekly-review.md"
            gdm.render_streak_pulse_svg(cal_unavail, sp)
            gdm.render_contribution_arcade_svg(cal_unavail, ac)
            gdm.render_daily_momentum_svg(cal_unavail, act_unavail, progress, dm)
            gdm.render_coding_profiles_svg(cal_unavail, lc_unavail, cc_unavail, cp)
            gdm.render_weekly_review_md(cal_unavail, act_unavail, progress, wr)

            ET.parse(sp)
            ET.parse(ac)
            ET.parse(dm)
            ET.parse(cp)
            self.assertIn("--", sp.read_text(encoding="utf-8"))
            self.assertIn("SD · CONTRIBUTION ARCADE", ac.read_text(encoding="utf-8"))
            self.assertIn("Unavailable", dm.read_text(encoding="utf-8"))
            self.assertIn("SD · CODING &amp; PROBLEM-SOLVING", cp.read_text(encoding="utf-8"))
            self.assertIn("Weekly Momentum Review", wr.read_text(encoding="utf-8"))

    def test_contribution_arcade_verified_render(self) -> None:
        cal_ok = {
            "status": "verified",
            "source": "GitHub Public Calendar",
            "total_contributions": 45,
            "days": [
                {"date": "2026-12-10", "count": 2, "level": 1},
                {"date": "2026-12-11", "count": 0, "level": 0},
                {"date": "2026-12-12", "count": 4, "level": 3},
                {"date": "2026-12-13", "count": 1, "level": 1},
            ],
            "current_streak": 2,
            "current_range": "Dec 12 – Dec 13, 2026",
            "longest_streak": 2,
            "longest_range": "Dec 12 – Dec 13, 2026",
            "active_days": 3,
            "latest_date": "2026-12-13",
            "is_stale": False,
        }
        with tempfile.TemporaryDirectory() as tmp:
            ac = Path(tmp) / "contribution-arcade.svg"
            gdm.render_contribution_arcade_svg(cal_ok, ac)
            ET.parse(ac)
            txt = ac.read_text(encoding="utf-8")
            self.assertIn("450 XP", txt)
            self.assertIn("COMBO: 2x", txt)
            self.assertIn("animateMotion", txt)

    def test_duplicate_date_latest_valid_entry_wins(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "progress.json"
            p.write_text(
                json.dumps(
                    {
                        "profile": {"github_username": "SowmyadamodaranJ", "timezone": "Asia/Kolkata"},
                        "entries": [
                            {"date": "2026-12-15", "coding_problems_solved": 3, "learning_minutes": 45},
                            {"date": "2026-12-14", "coding_problems_solved": 2, "learning_minutes": 30},
                            {"date": "2026-12-15", "coding_problems_solved": 7, "learning_minutes": 90},
                            {"date": "2026-12-15", "coding_problems_solved": -5},
                        ],
                    }
                ),
                encoding="utf-8",
            )
            loaded = gdm.load_daily_progress(p)
            self.assertEqual([e["date"] for e in loaded["entries"]], ["2026-12-14", "2026-12-15"])
            self.assertEqual(loaded["entries"][1]["coding_problems_solved"], 7)
            self.assertEqual(loaded["entries"][1]["learning_minutes"], 90)

    def test_schema_validation_rejects_invalid_entries_only(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "progress.json"
            p.write_text(
                json.dumps(
                    {
                        "entries": [
                            {"date": "not-a-date", "coding_problems_solved": 1},
                            {"date": "2026-12-16", "coding_problems_solved": True},
                            {"date": "2026-12-16", "learning_topics": "not-a-list"},
                            {"date": "2026-12-16", "coding_problems_solved": 4, "learning_topics": ["LLMs"]},
                        ]
                    }
                ),
                encoding="utf-8",
            )
            loaded = gdm.load_daily_progress(p)
            self.assertEqual(len(loaded["entries"]), 1)
            self.assertEqual(loaded["entries"][0]["coding_problems_solved"], 4)
            self.assertEqual(loaded["entries"][0]["learning_topics"], ["LLMs"])

    def test_timezone_ist_offset(self) -> None:
        now = gdm.get_local_now("Asia/Kolkata")
        self.assertEqual(now.utcoffset(), dt.timedelta(hours=5, minutes=30))


if __name__ == "__main__":
    unittest.main(verbosity=2)
