#!/usr/bin/env python3
"""Validate GitHub profile repository structure, exclusions, JSON schemas, SVGs, README order, and links."""

from __future__ import annotations

import json
import pathlib
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent

EXPECTED_SECTIONS = [
    "## 1. Hero",
    "## 2. About",
    "## 3. Technical Toolkit",
    "## 4. Featured Projects",
    "## 5. Architecture Lab",
    "## 6. Engineering Decisions",
    "## 7. Research & Experiment Log",
    "## 8. Coding & Problem Solving",
    "## 9. GitHub Activity",
    "## 10. Creative Index",
    "## 11. Certifications & Learning",
    "## 12. Connect",
]

EXCLUDED_TERMS = ("archnexus", "vitalai", "vital ai")

EXPERIMENT_REQUIRED_FIELDS = {
    "id",
    "title",
    "research_question",
    "hypothesis",
    "dataset",
    "baseline",
    "method",
    "evaluation_metrics",
    "results",
    "limitations",
    "next_experiment",
}

DECISION_REQUIRED_FIELDS = {
    "id",
    "title",
    "context",
    "decision",
    "alternatives_considered",
    "trade_offs",
    "supporting_evidence",
    "limitations",
}


def validate_exclusions(root: pathlib.Path = ROOT) -> list[str]:
    """Ensure excluded project names do not appear in published profile content."""
    errors: list[str] = []
    targets = [
        root / "README.md",
        root / "data" / "projects.json",
        root / "data" / "experiments.json",
        root / "data" / "decisions.json",
        root / "data" / "creative-work.json",
        root / "data" / "daily-progress.json",
        root / "data" / "weekly-review.md",
    ]
    targets.extend(sorted(root.glob("assets/**/*.svg")))

    for path in targets:
        if not path.exists():
            continue
        low = path.read_text(encoding="utf-8").lower()
        for term in EXCLUDED_TERMS:
            if term in low:
                errors.append(f"Excluded term '{term}' found in {path.relative_to(root)}")
    return errors


def validate_json_files(root: pathlib.Path = ROOT) -> list[str]:
    errors: list[str] = []

    # 1. projects.json — exactly 3 featured engineering projects
    proj_path = root / "data" / "projects.json"
    if not proj_path.exists():
        errors.append("Missing data/projects.json")
    else:
        proj = json.loads(proj_path.read_text(encoding="utf-8"))
        projects = proj.get("projects", [])
        if len(projects) != 3:
            errors.append(f"Expected exactly 3 featured projects, found {len(projects)}")
        names = [p.get("name", "") for p in projects]
        for req in ["Smart Factory Predictive Maintenance", "Mentora AI Interview Coach", "HarvestOps"]:
            if not any(req.lower() in n.lower() for n in names):
                errors.append(f"projects.json missing expected project: {req}")
        for p in projects:
            if p.get("status") != "private_prototype" and not p.get("evidence_links"):
                errors.append(f"Project {p.get('id')} lacks evidence_links")

    # 2. experiments.json
    exp_path = root / "data" / "experiments.json"
    if not exp_path.exists():
        errors.append("Missing data/experiments.json")
    else:
        exp = json.loads(exp_path.read_text(encoding="utf-8"))
        exps = exp.get("experiments", [])
        if not exps:
            errors.append("experiments.json has no experiments")
        for item in exps:
            missing = EXPERIMENT_REQUIRED_FIELDS - set(item.keys())
            if missing:
                errors.append(f"Experiment {item.get('id')} missing fields: {sorted(missing)}")

    # 3. decisions.json
    dec_path = root / "data" / "decisions.json"
    if not dec_path.exists():
        errors.append("Missing data/decisions.json")
    else:
        dec = json.loads(dec_path.read_text(encoding="utf-8"))
        decs = dec.get("decisions", [])
        if not decs:
            errors.append("decisions.json has no decisions")
        for item in decs:
            missing = DECISION_REQUIRED_FIELDS - set(item.keys())
            if missing:
                errors.append(f"Decision {item.get('id')} missing fields: {sorted(missing)}")

    # 4. creative-work.json
    cw_path = root / "data" / "creative-work.json"
    if not cw_path.exists():
        errors.append("Missing data/creative-work.json")
    else:
        cw = json.loads(cw_path.read_text(encoding="utf-8"))
        for sample in cw.get("samples", []):
            rel = sample.get("file")
            if rel and not (root / rel).exists():
                errors.append(f"Missing creative sample file: {rel}")

    return errors


def validate_svgs(root: pathlib.Path = ROOT) -> tuple[int, list[str]]:
    errors: list[str] = []
    svgs = sorted(root.glob("assets/**/*.svg"))
    for s in svgs:
        try:
            ET.parse(s)
        except ET.ParseError as exc:
            errors.append(f"Invalid SVG XML in {s.relative_to(root)}: {exc}")
            continue
        txt = s.read_text(encoding="utf-8").lower()
        if "<script" in txt or "<foreignobject" in txt:
            errors.append(f"Disallowed <script> or <foreignObject> in {s.relative_to(root)}")
    return len(svgs), errors


def validate_readme(root: pathlib.Path = ROOT) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    ext_urls: list[str] = []
    readme_path = root / "README.md"
    if not readme_path.exists():
        return ["Missing README.md"], ext_urls

    readme = readme_path.read_text(encoding="utf-8")

    # Exact 12-section sequence and no duplicate headings
    headings = [line.strip() for line in readme.splitlines() if line.strip().startswith("## ")]
    if headings != EXPECTED_SECTIONS:
        errors.append(f"README sections mismatch. Found: {headings} | Expected: {EXPECTED_SECTIONS}")

    # Check local asset/file links & collect external URLs
    refs = re.findall(r'(?:src|href)="([^"]+)"', readme) + re.findall(r"\]\(([^)]+)\)", readme)
    for ref in refs:
        if ref.startswith(("http://", "https://")):
            if ref not in ext_urls:
                ext_urls.append(ref)
        elif ref.startswith("mailto:"):
            continue
        else:
            if not (root / ref).exists():
                errors.append(f"Broken local README reference: {ref}")

    # Ensure zero duplicate statistics widgets
    if "leetcard.jacoblin.cool" in readme and "assets/coding-profiles.svg" in readme:
        errors.append("Duplicate LeetCode statistics detected (leetcard + coding-profiles.svg)")
    if "github-readme-stats.vercel.app" in readme and "assets/streak-pulse.svg" in readme:
        errors.append("Duplicate GitHub statistics detected (github-readme-stats + streak-pulse.svg)")

    # Verify Pinterest link is present
    if "https://in.pinterest.com/jsdamu618/" not in readme:
        errors.append("Missing Pinterest profile link https://in.pinterest.com/jsdamu618/")

    return errors, ext_urls


def check_external_urls(urls: list[str]) -> list[str]:
    issues: list[str] = []
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            code = urllib.request.urlopen(req, timeout=12).getcode()
            print(f"HTTP {code} - {url}")
        except Exception as exc:
            msg = f"HTTP ERR ({exc}) - {url}"
            print(msg)
            issues.append(msg)
    return issues


def main() -> int:
    all_errors: list[str] = []
    all_errors.extend(validate_exclusions(ROOT))
    all_errors.extend(validate_json_files(ROOT))
    svg_count, svg_errors = validate_svgs(ROOT)
    all_errors.extend(svg_errors)
    readme_errors, ext_urls = validate_readme(ROOT)
    all_errors.extend(readme_errors)

    print(f"SVGs checked: {svg_count}")
    print(f"External URLs found: {len(ext_urls)}")

    if "--check-net" in sys.argv:
        net_issues = check_external_urls(ext_urls)
        for issue in net_issues:
            if "https://leetcode.com/u/" in issue and "403" in issue:
                continue
            all_errors.append(issue)

    if all_errors:
        for err in all_errors:
            print("ERROR:", err)
        return 1

    print("Profile validation: PASS (0 errors)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
