#!/usr/bin/env python3
"""Automated validation tests for structured profile content, exclusions, schemas, SVGs, and README."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import validate_profile as vp  # noqa: E402


class ProfileContentTests(unittest.TestCase):
    def test_excluded_projects_absent(self) -> None:
        self.assertEqual(vp.validate_exclusions(ROOT), [])

    def test_json_schemas_and_three_projects(self) -> None:
        errors = vp.validate_json_files(ROOT)
        self.assertEqual(errors, [])

    def test_all_svgs_valid_xml_without_scripts(self) -> None:
        count, errors = vp.validate_svgs(ROOT)
        self.assertGreater(count, 35)
        self.assertEqual(errors, [])

    def test_readme_order_links_and_no_duplicate_stats(self) -> None:
        errors, ext_urls = vp.validate_readme(ROOT)
        self.assertEqual(errors, [])
        self.assertGreaterEqual(len(ext_urls), 10)

    def test_profile_photo_preserved_and_referenced(self) -> None:
        photo = ROOT / "assets" / "profile-photo.png"
        self.assertTrue(photo.exists())
        self.assertGreater(photo.stat().st_size, 50000)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("assets/profile-photo.png", readme)

    def test_pinterest_creative_index_present(self) -> None:
        card = ROOT / "assets" / "creative" / "pinterest-index.svg"
        self.assertTrue(card.exists())
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Beyond Engineering. Into Creativity.", readme)
        self.assertIn("https://in.pinterest.com/jsdamu618/", readme)

    def test_no_fabricated_creative_samples(self) -> None:
        cw = json.loads((ROOT / "data" / "creative-work.json").read_text(encoding="utf-8"))
        self.assertEqual(cw["samples"], [])
        self.assertEqual(cw["status"], "awaiting_owner_uploads")


if __name__ == "__main__":
    unittest.main(verbosity=2)
