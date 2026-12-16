#!/usr/bin/env python3
"""Generate Streak Pulse SVG, Daily Momentum SVG, and Weekly Review Markdown.

Combines:
1. Verified public GitHub contribution calendar & repository/event activity.
2. Self-reported personal check-in entries from data/daily-progress.json.

Handles missing data and API failures gracefully without inventing statistics.
"""

from __future__ import annotations

import datetime as dt
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parent.parent
PROGRESS_PATH = ROOT / "data" / "daily-progress.json"
STREAK_SVG_PATH = ROOT / "assets" / "streak-pulse.svg"
MOMENTUM_SVG_PATH = ROOT / "assets" / "daily-momentum.svg"
WEEKLY_REVIEW_PATH = ROOT / "data" / "weekly-review.md"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
            contributionLevel
          }
        }
      }
    }
  }
}
"""

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def esc(text: Any) -> str:
    """XML/HTML-escape text safely."""
    return html.escape(str(text), quote=True)


def truncate(text: str, max_len: int) -> str:
    """Truncate text cleanly with ellipsis if needed."""
    text = text.strip()
    if len(text) <= max_len:
        return text
    return text[: max_len - 1].rstrip() + "…"


def http_get_text(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> str:
    req_headers = {"User-Agent": "SowmyadamodaranJ-DailyMomentum/1.0"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read().decode("utf-8")


def http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int = 12) -> dict[str, Any]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def compute_streaks(
    days: list[dict[str, Any]],
    reference_date: dt.date | None = None,
) -> dict[str, Any]:
    """Compute verified current streak, longest streak, active days, and ranges.

    Expected input: sorted or unsorted list of dicts with 'date' (YYYY-MM-DD) and 'count' (int).
    """
    if not days:
        return {
            "current_streak": 0,
            "current_range": "No activity",
            "longest_streak": 0,
            "longest_range": "No activity",
            "active_days": 0,
        }

    by_date: dict[dt.date, int] = {}
    for d in days:
        parsed = dt.date.fromisoformat(d["date"])
        by_date[parsed] = int(d["count"])

    sorted_dates = sorted(by_date.keys())
    today = reference_date or sorted_dates[-1]
    # Clamp today to the latest calendar date available if reference_date is ahead
    if today > sorted_dates[-1]:
        today = sorted_dates[-1]

    active_days = sum(1 for c in by_date.values() if c > 0)

    # Longest streak across the calendar window
    longest = 0
    longest_start: dt.date | None = None
    longest_end: dt.date | None = None
    run = 0
    run_start: dt.date | None = None
    prev_date: dt.date | None = None

    for cur in sorted_dates:
        count = by_date[cur]
        if count > 0:
            if prev_date is not None and (cur - prev_date).days == 1 and run > 0:
                run += 1
            else:
                run = 1
                run_start = cur
            if run >= longest:
                longest = run
                longest_start = run_start
                longest_end = cur
        else:
            run = 0
            run_start = None
        prev_date = cur

    # Current streak: active today, or active yesterday if today has 0 so far
    anchor = today
    if by_date.get(anchor, 0) == 0:
        yesterday = anchor - dt.timedelta(days=1)
        if by_date.get(yesterday, 0) > 0:
            anchor = yesterday
        else:
            anchor = None  # type: ignore[assignment]

    current = 0
    current_start: dt.date | None = None
    current_end: dt.date | None = None
    if anchor is not None:
        current_end = anchor
        probe = anchor
        while by_date.get(probe, 0) > 0:
            current += 1
            current_start = probe
            probe = probe - dt.timedelta(days=1)

    def fmt_range(start: dt.date | None, end: dt.date | None) -> str:
        if start is None or end is None:
            return "No active streak"
        if start == end:
            return start.strftime("%b %d, %Y")
        if start.year == end.year:
            return f"{start.strftime('%b %d')} – {end.strftime('%b %d, %Y')}"
        return f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"

    return {
        "current_streak": current,
        "current_range": fmt_range(current_start, current_end) if current > 0 else "No active streak",
        "longest_streak": longest,
        "longest_range": fmt_range(longest_start, longest_end) if longest > 0 else "No active streak",
        "active_days": active_days,
    }


def parse_contributions_html(raw_html: str) -> dict[str, Any]:
    """Parse GitHub's public contributions calendar HTML into structured days & total."""
    tooltips: dict[str, int] = {}
    for tip_id, tip_text in re.findall(
        r'<tool-tip[^>]*for="([^"]+)"[^>]*>(.*?)</tool-tip>',
        raw_html,
        flags=re.DOTALL,
    ):
        clean = re.sub(r"\s+", " ", tip_text).strip()
        if clean.startswith("No contributions"):
            tooltips[tip_id] = 0
        else:
            m = re.match(r"(\d[\d,]*)\s+contribution", clean)
            tooltips[tip_id] = int(m.group(1).replace(",", "")) if m else 0

    days: list[dict[str, Any]] = []
    # Extract td elements containing data-date
    for tag in re.findall(r"<td\b[^>]*data-date=\"[^\"]+\"[^>]*>", raw_html):
        d_m = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        lvl_m = re.search(r'data-level="(\d)"', tag)
        id_m = re.search(r'id="([^"]+)"', tag)
        if not d_m:
            continue
        date_str = d_m.group(1)
        level = int(lvl_m.group(1)) if lvl_m else 0
        cell_id = id_m.group(1) if id_m else ""
        count = tooltips.get(cell_id, level)
        days.append({"date": date_str, "count": count, "level": level})

    days.sort(key=lambda x: x["date"])

    total_m = re.search(
        r"([\d,]+)\s+contributions?\s+in\s+the\s+last\s+year",
        raw_html,
        flags=re.DOTALL,
    )
    total = int(total_m.group(1).replace(",", "")) if total_m else sum(d["count"] for d in days)

    if not days:
        raise ValueError("No contribution day cells parsed from GitHub contributions HTML.")

    return {"total_contributions": total, "days": days}


def fetch_contribution_calendar(username: str, token: str | None = None) -> dict[str, Any]:
    """Fetch verified GitHub contribution calendar via GraphQL or public HTML fallback."""
    ist_today = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).date()

    if token:
        try:
            resp = http_post_json(
                "https://api.github.com/graphql",
                {"query": GRAPHQL_QUERY, "variables": {"login": username}},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": "SowmyadamodaranJ-DailyMomentum/1.0",
                },
            )
            cal = resp["data"]["user"]["contributionsCollection"]["contributionCalendar"]
            days: list[dict[str, Any]] = []
            for week in cal["weeks"]:
                for day in week["contributionDays"]:
                    days.append(
                        {
                            "date": day["date"],
                            "count": int(day["contributionCount"]),
                            "level": LEVEL_MAP.get(day["contributionLevel"], 0),
                        }
                    )
            days.sort(key=lambda x: x["date"])
            streaks = compute_streaks(days, reference_date=ist_today)
            return {
                "status": "verified",
                "source": "GitHub GraphQL API",
                "total_contributions": int(cal["totalContributions"]),
                "days": days,
                **streaks,
            }
        except Exception:
            pass

    try:
        raw_html = http_get_text(f"https://github.com/users/{username}/contributions")
        parsed = parse_contributions_html(raw_html)
        streaks = compute_streaks(parsed["days"], reference_date=ist_today)
        return {
            "status": "verified",
            "source": "GitHub Public Calendar",
            "total_contributions": parsed["total_contributions"],
            "days": parsed["days"],
            **streaks,
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "source": f"Unavailable ({type(exc).__name__})",
            "total_contributions": None,
            "days": [],
            "current_streak": None,
            "current_range": "Data unavailable",
            "longest_streak": None,
            "longest_range": "Data unavailable",
            "active_days": None,
        }


def fetch_public_github_activity(username: str, token: str | None = None) -> dict[str, Any]:
    """Fetch verified recent public GitHub events and recently updated repositories."""
    headers = {"User-Agent": "SowmyadamodaranJ-DailyMomentum/1.0"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        events_raw = json.loads(
            http_get_text(f"https://api.github.com/users/{username}/events/public?per_page=30", headers=headers)
        )
        repos_raw = json.loads(
            http_get_text(f"https://api.github.com/users/{username}/repos?sort=pushed&per_page=6", headers=headers)
        )

        now_utc = dt.datetime.now(dt.timezone.utc)
        cutoff = now_utc - dt.timedelta(days=7)
        events_7d = 0
        commits_7d = 0
        last_event_date = "None"
        for idx, ev in enumerate(events_raw):
            created = dt.datetime.fromisoformat(ev["created_at"].replace("Z", "+00:00"))
            if idx == 0:
                last_event_date = (created + dt.timedelta(hours=5, minutes=30)).strftime("%b %d, %H:%M IST")
            if created >= cutoff:
                events_7d += 1
                if ev.get("type") == "PushEvent":
                    commits_7d += len(ev.get("payload", {}).get("commits", [])) or int(
                        ev.get("payload", {}).get("size", 0)
                    )

        recent_repos = []
        for repo in repos_raw:
            if repo.get("fork"):
                continue
            pushed = repo.get("pushed_at", "")[:10]
            recent_repos.append(
                {
                    "name": repo.get("name", ""),
                    "language": repo.get("language") or "Markdown",
                    "pushed_at": pushed,
                    "stars": int(repo.get("stargazers_count", 0)),
                }
            )
            if len(recent_repos) >= 3:
                break

        return {
            "status": "verified",
            "events_7d": events_7d,
            "commits_7d": commits_7d,
            "last_event_ist": last_event_date,
            "recent_repos": recent_repos,
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "error": type(exc).__name__,
            "events_7d": None,
            "commits_7d": None,
            "last_event_ist": "Unavailable",
            "recent_repos": [],
        }


def load_daily_progress(path: Path) -> dict[str, Any]:
    """Load personal daily progress JSON safely, preserving chronological order without duplicates."""
    if not path.exists():
        return {"profile": {"github_username": "SowmyadamodaranJ", "timezone": "Asia/Kolkata"}, "entries": []}
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)

    seen: dict[str, dict[str, Any]] = {}
    for entry in data.get("entries", []):
        d = entry.get("date")
        if d and d not in seen:
            seen[d] = entry
    ordered = [seen[k] for k in sorted(seen.keys())]
    data["entries"] = ordered
    return data


def render_streak_pulse_svg(cal: dict[str, Any], out_path: Path) -> None:
    """Render the Streak Pulse SVG card with connected compact contribution heatmap."""
    verified = cal.get("status") == "verified"
    cur_str = str(cal["current_streak"]) if verified else "--"
    cur_unit = "day" if cal.get("current_streak") == 1 else "days"
    cur_range = cal["current_range"]
    long_str = f"{cal['longest_streak']} {'day' if cal.get('longest_streak') == 1 else 'days'}" if verified else "--"
    long_range = cal["longest_range"]
    total_str = f"{cal['total_contributions']:,}" if verified else "--"
    active_str = f"{cal['active_days']} active days" if verified else "Data unavailable"
    source_label = f"Verified: {cal['source']}" if verified else cal["source"]

    # Build compact 52-week heatmap grid (aligned inside 1200px card)
    days = cal.get("days", [])
    level_colors = {
        0: "#111B36",
        1: "#0E7490",
        2: "#06B6D4",
        3: "#3B82F6",
        4: "#A855F7",
    }

    heatmap_rects: list[str] = []
    if days:
        # Take trailing up to 364 days aligned into columns of 7 (weeks)
        # Pad front so the first cell starts on Sunday (weekday 6 in Python where Mon=0, Sun=6)
        first_dt = dt.date.fromisoformat(days[0]["date"])
        # Convert Python weekday (Mon=0..Sun=6) to Sun=0..Sat=6
        first_dow = (first_dt.weekday() + 1) % 7
        padded: list[dict[str, Any] | None] = [None] * first_dow + days
        # Keep most recent 52 weeks (or all weeks up to 53)
        weeks: list[list[dict[str, Any] | None]] = [
            padded[i : i + 7] for i in range(0, len(padded), 7)
        ]
        weeks = weeks[-52:]

        cell = 15
        gap = 5
        step = cell + gap
        grid_w = len(weeks) * step - gap
        start_x = (1200 - grid_w) / 2
        start_y = 212

        for w_idx, week in enumerate(weeks):
            for d_idx, item in enumerate(week):
                if item is None:
                    continue
                x = start_x + w_idx * step
                y = start_y + d_idx * step
                lvl = max(0, min(4, int(item.get("level", 0))))
                fill = level_colors[lvl]
                op = "0.95" if lvl > 0 else "0.75"
                heatmap_rects.append(
                    f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.2" fill="{fill}" fill-opacity="{op}">'
                    f"<title>{esc(item['date'])}: {item['count']} contributions</title></rect>"
                )
    else:
        heatmap_rects.append(
            '<text x="600" y="285" text-anchor="middle" font-family="\'Segoe UI\', sans-serif" font-size="14" fill="#94A3B8">'
            "Contribution calendar temporarily unavailable — will refresh automatically on next run."
            "</text>"
        )

    heatmap_markup = "\n    ".join(heatmap_rects)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 398" width="1200" height="398" fill="none" role="img" aria-label="Streak Pulse - Verified GitHub Contribution Streak and Heatmap">
  <defs>
    <linearGradient id="spBg" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#050918"/>
      <stop offset="50%" stop-color="#0A132C"/>
      <stop offset="100%" stop-color="#080F24"/>
    </linearGradient>

    <radialGradient id="spGlowCenter" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#06B6D4" stop-opacity="0.32"/>
      <stop offset="65%" stop-color="#3B82F6" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#8B5CF6" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="spGlass" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.025"/>
    </linearGradient>

    <linearGradient id="spRim" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#22D3EE" stop-opacity="0.72"/>
      <stop offset="50%" stop-color="#3B82F6" stop-opacity="0.45"/>
      <stop offset="100%" stop-color="#A855F7" stop-opacity="0.72"/>
    </linearGradient>

    <linearGradient id="spNumGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#67E8F9"/>
    </linearGradient>

    <linearGradient id="flameGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#67E8F9"/>
      <stop offset="55%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#8B5CF6"/>
    </linearGradient>

    <filter id="cyanGlow" x="-35%" y="-35%" width="170%" height="170%">
      <feGaussianBlur stdDeviation="6" result="blur"/>
      <feMerge>
        <feMergeNode in="blur"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>

    <clipPath id="spClip">
      <rect width="1200" height="398" rx="22"/>
    </clipPath>
  </defs>

  <g clip-path="url(#spClip)">
    <rect width="1200" height="398" fill="url(#spBg)"/>
    <circle cx="600" cy="112" r="210" fill="url(#spGlowCenter)"/>

    <!-- Unified Frosted Midnight Glass Card -->
    <rect x="20" y="14" width="1160" height="370" rx="20" fill="url(#spGlass)" stroke="url(#spRim)" stroke-width="1.4"/>
    <path d="M 20 34 Q 20 14 40 14 L 1160 14 Q 1180 14 1180 34 L 1180 95 Q 600 120 20 88 Z" fill="#FFFFFF" opacity="0.03"/>

    <!-- Top Label Row -->
    <text x="52" y="44" font-family="'Segoe UI', sans-serif" font-size="12.5" font-weight="800" letter-spacing="2.2" fill="#67E8F9">STREAK PULSE</text>
    <text x="1148" y="44" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" font-weight="600" fill="#94A3B8">{esc(source_label)}</text>

    <!-- Left Metric: Total Contributions -->
    <text x="235" y="92" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" letter-spacing="1.6" fill="#94A3B8">TOTAL CONTRIBUTIONS</text>
    <text x="235" y="136" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="38" font-weight="800" fill="#F8FAFC">{esc(total_str)}</text>
    <text x="235" y="160" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11.5" fill="#7DD3FC">{esc(active_str)} (12m)</text>

    <!-- Subtle Vertical Connectors -->
    <line x1="425" y1="68" x2="425" y2="172" stroke="#FFFFFF" stroke-opacity="0.09" stroke-width="1"/>
    <line x1="775" y1="68" x2="775" y2="172" stroke="#FFFFFF" stroke-opacity="0.09" stroke-width="1"/>

    <!-- Central Focal Point: Cyan Glowing Circle + Flame + Current Streak -->
    <circle cx="600" cy="112" r="64" stroke="#22D3EE" stroke-width="1.8" opacity="0.35">
      <animate attributeName="r" values="61;66;61" dur="3.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.25;0.6;0.25" dur="3.4s" repeatCount="indefinite"/>
    </circle>
    <circle cx="600" cy="112" r="56" fill="#060D21" fill-opacity="0.72" stroke="#22D3EE" stroke-width="2.6" filter="url(#cyanGlow)"/>

    <!-- Small Flame Icon Above Number -->
    <path d="M600 66 C600 66 607 72 607 78 C607 82 604 85 600 85 C596 85 593 82 593 78 C593 74.5 595.5 72 597 70 C597 72 598.5 73.5 599.5 73.5 C599.5 70.5 600 66 600 66 Z" fill="url(#flameGrad)"/>

    <text x="600" y="124" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="40" font-weight="800" fill="url(#spNumGrad)">{esc(cur_str)}</text>
    <text x="600" y="143" text-anchor="middle" font-family="'Fira Code', monospace" font-size="10.5" font-weight="700" letter-spacing="1.2" fill="#67E8F9">CURRENT STREAK ({esc(cur_unit.upper())})</text>
    <text x="600" y="186" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11" fill="#CBD5E1">{esc(cur_range)}</text>

    <!-- Right Metric: Longest Streak -->
    <text x="965" y="92" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" letter-spacing="1.6" fill="#94A3B8">LONGEST STREAK</text>
    <text x="965" y="136" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="38" font-weight="800" fill="#E9D5FF">{esc(long_str)}</text>
    <text x="965" y="160" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11.5" fill="#C4B5FD">{esc(long_range)}</text>

    <!-- Connected Heatmap Section -->
    <line x1="50" y1="198" x2="1150" y2="198" stroke="#FFFFFF" stroke-opacity="0.08" stroke-width="1"/>
    {heatmap_markup}

    <!-- Heatmap Legend & Footer -->
    <text x="82" y="370" font-family="'Fira Code', monospace" font-size="11" fill="#94A3B8">52-Week Contribution Activity</text>
    <g transform="translate(960, 358)">
      <text x="0" y="11" font-family="'Fira Code', monospace" font-size="10.5" fill="#94A3B8">Less</text>
      <rect x="34" y="1" width="12" height="12" rx="2.5" fill="#111B36"/>
      <rect x="50" y="1" width="12" height="12" rx="2.5" fill="#0E7490"/>
      <rect x="66" y="1" width="12" height="12" rx="2.5" fill="#06B6D4"/>
      <rect x="82" y="1" width="12" height="12" rx="2.5" fill="#3B82F6"/>
      <rect x="98" y="1" width="12" height="12" rx="2.5" fill="#A855F7"/>
      <text x="118" y="11" font-family="'Fira Code', monospace" font-size="10.5" fill="#94A3B8">More</text>
    </g>
  </g>
</svg>
'''
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")


def render_daily_momentum_svg(
    cal: dict[str, Any],
    act: dict[str, Any],
    progress: dict[str, Any],
    out_path: Path,
) -> None:
    """Render hybrid Daily Momentum SVG separating verified GitHub data from self-reported logs."""
    ist_now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")

    # Verified left column values
    gh_verified = cal.get("status") == "verified"
    streak_txt = f"{cal['current_streak']}d current / {cal['longest_streak']}d longest" if gh_verified else "Unavailable"
    contrib_txt = f"{cal['total_contributions']} contributions (12m)" if gh_verified else "Unavailable"

    act_ok = act.get("status") == "verified"
    cal_7d = sum(int(d.get("count", 0)) for d in cal.get("days", [])[-7:]) if gh_verified else None
    if gh_verified and act_ok and act.get("events_7d", 0) > 0:
        events_txt = f"{cal_7d} contributions · {act['events_7d']} public events (7d)"
    elif gh_verified:
        events_txt = f"{cal_7d} verified contributions in last 7 days"
    elif act_ok:
        events_txt = f"{act['events_7d']} public events · {act['commits_7d']} commits (7d)"
    else:
        events_txt = "7-day activity unavailable"
    last_ev_txt = act.get("last_event_ist", "Unavailable") if act.get("last_event_ist") != "None" else (cal.get("current_range") or "Calendar verified")
    repos = act.get("recent_repos", [])
    repo_lines = [
        f"• {truncate(r['name'], 26)} ({r['language']} · {r['pushed_at']})"
        for r in repos[:3]
    ]
    while len(repo_lines) < 3:
        repo_lines.append("• —" if act_ok else "• Repository feed unavailable")

    # Self-reported right column values
    entries = progress.get("entries", [])
    latest = entries[-1] if entries else {}
    checkin_date = latest.get("date", "Not logged")
    probs = latest.get("coding_problems_solved")
    mins = latest.get("learning_minutes")
    prob_str = f"{probs} solved" if probs is not None else "Not logged"
    time_str = f"{mins} mins" if mins is not None else "Not logged"
    topics = ", ".join(latest.get("learning_topics", [])) or "Not logged"
    milestone = (latest.get("project_milestones") or ["Not logged"])[0]
    creative = (latest.get("creative_design_work") or ["Not logged"])[0]
    next_prio = latest.get("next_priority") or "Not logged"

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 365" width="1200" height="365" fill="none" role="img" aria-label="Daily Momentum - Verified GitHub Activity and Self-Reported Progress">
  <defs>
    <linearGradient id="dmBg" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#050918"/>
      <stop offset="50%" stop-color="#0B132B"/>
      <stop offset="100%" stop-color="#0A1022"/>
    </linearGradient>
    <linearGradient id="dmGlass" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.09"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.025"/>
    </linearGradient>
    <linearGradient id="dmRim" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#10B981" stop-opacity="0.65"/>
      <stop offset="50%" stop-color="#22D3EE" stop-opacity="0.5"/>
      <stop offset="100%" stop-color="#A855F7" stop-opacity="0.65"/>
    </linearGradient>
    <clipPath id="dmClip">
      <rect width="1200" height="365" rx="22"/>
    </clipPath>
  </defs>

  <g clip-path="url(#dmClip)">
    <rect width="1200" height="365" fill="url(#dmBg)"/>
    <rect x="20" y="14" width="1160" height="337" rx="20" fill="url(#dmGlass)" stroke="url(#dmRim)" stroke-width="1.4"/>

    <!-- Header -->
    <text x="50" y="46" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="800" letter-spacing="2.1" fill="#BAE6FD">DAILY MOMENTUM · HYBRID TRACKER</text>
    <text x="1150" y="46" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#94A3B8">Synced: {esc(ist_now)}</text>

    <!-- Left Panel: Verified GitHub Activity -->
    <rect x="44" y="64" width="540" height="252" rx="16" fill="#060D21" fill-opacity="0.6" stroke="#22D3EE" stroke-opacity="0.35"/>
    <rect x="64" y="80" width="182" height="22" rx="11" fill="#10B981" fill-opacity="0.16" stroke="#34D399" stroke-opacity="0.5"/>
    <circle cx="78" cy="91" r="3.5" fill="#10B981"/>
    <text x="89" y="95" font-family="'Fira Code', monospace" font-size="10" font-weight="700" fill="#A7F3D0">VERIFIED GITHUB DATA</text>

    <text x="64" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#7DD3FC">Contribution Streak</text>
    <text x="64" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(streak_txt)}</text>

    <text x="320" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#7DD3FC">12-Month Calendar</text>
    <text x="320" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(contrib_txt)}</text>

    <text x="64" y="180" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#7DD3FC">7-Day Public Activity (Latest: {esc(last_ev_txt)})</text>
    <text x="64" y="200" font-family="'Segoe UI', sans-serif" font-size="14" font-weight="600" fill="#E2E8F0">{esc(events_txt)}</text>

    <text x="64" y="232" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#7DD3FC">Recently Updated Repositories</text>
    <text x="64" y="253" font-family="'Fira Code', monospace" font-size="11.5" fill="#CBD5E1">{esc(repo_lines[0])}</text>
    <text x="64" y="273" font-family="'Fira Code', monospace" font-size="11.5" fill="#CBD5E1">{esc(repo_lines[1])}</text>
    <text x="64" y="293" font-family="'Fira Code', monospace" font-size="11.5" fill="#CBD5E1">{esc(repo_lines[2])}</text>

    <!-- Right Panel: Self-Reported Check-In -->
    <rect x="616" y="64" width="540" height="252" rx="16" fill="#060D21" fill-opacity="0.6" stroke="#A855F7" stroke-opacity="0.38"/>
    <rect x="636" y="80" width="198" height="22" rx="11" fill="#8B5CF6" fill-opacity="0.18" stroke="#C084FC" stroke-opacity="0.5"/>
    <circle cx="650" cy="91" r="3.5" fill="#C084FC"/>
    <text x="661" y="95" font-family="'Fira Code', monospace" font-size="10" font-weight="700" fill="#E9D5FF">SELF-REPORTED CHECK-IN</text>
    <text x="1136" y="95" text-anchor="end" font-family="'Fira Code', monospace" font-size="10.5" fill="#94A3B8">Date: {esc(checkin_date)}</text>

    <text x="636" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#C4B5FD">Problems Solved</text>
    <text x="636" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(prob_str)}</text>

    <text x="880" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#C4B5FD">Learning Time</text>
    <text x="880" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(time_str)}</text>

    <text x="636" y="180" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#C4B5FD">Learning Topics</text>
    <text x="636" y="199" font-family="'Segoe UI', sans-serif" font-size="13" fill="#E2E8F0">{esc(truncate(topics, 64))}</text>

    <text x="636" y="228" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#C4B5FD">Project Milestone &amp; Creative Work</text>
    <text x="636" y="247" font-family="'Segoe UI', sans-serif" font-size="12.5" fill="#CBD5E1">• {esc(truncate(milestone, 64))}</text>
    <text x="636" y="266" font-family="'Segoe UI', sans-serif" font-size="12.5" fill="#CBD5E1">• {esc(truncate(creative, 64))}</text>

    <text x="636" y="295" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#67E8F9">Next Priority: <tspan fill="#E2E8F0" font-weight="500">{esc(truncate(next_prio, 52))}</tspan></text>

    <!-- Transparency Footer -->
    <text x="600" y="338" text-anchor="middle" font-family="'Fira Code', monospace" font-size="10.5" fill="#64748B">
      Verified GitHub metrics (left) are fetched automatically; personal check-ins (right) are self-reported in data/daily-progress.json.
    </text>
  </g>
</svg>
'''
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")


def render_weekly_review_md(
    cal: dict[str, Any],
    act: dict[str, Any],
    progress: dict[str, Any],
    out_path: Path,
) -> None:
    """Write data/weekly-review.md preserving historical self-reported entries."""
    ist_now = (dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d %H:%M IST")
    entries = progress.get("entries", [])
    recent_entries = list(reversed(entries[-7:]))

    lines: list[str] = [
        "# Weekly Momentum Review",
        "",
        f"_Last generated: {ist_now}_",
        "",
        "## 1. Verified Public GitHub Activity",
        "",
    ]
    if cal.get("status") == "verified":
        cal_7d = sum(int(d.get("count", 0)) for d in cal.get("days", [])[-7:])
        lines.extend([
            f"- **Source:** {cal['source']}",
            f"- **Current Streak:** {cal['current_streak']} day(s) ({cal['current_range']})",
            f"- **Longest Streak:** {cal['longest_streak']} day(s) ({cal['longest_range']})",
            f"- **Last 7 Days Contributions:** {cal_7d}",
            f"- **Total Contributions (12 months):** {cal['total_contributions']} across {cal['active_days']} active days",
        ])
    else:
        lines.append(f"- **Contribution Calendar:** {cal.get('source', 'Unavailable')}")

    if act.get("status") == "verified":
        lines.extend([
            f"- **Last 7 Days Public Events:** {act['events_7d']} events · {act['commits_7d']} commits",
            f"- **Latest Public Event Feed:** {act['last_event_ist']}",
            "",
            "**Recently Pushed Repositories:**",
        ])
        for r in act.get("recent_repos", []):
            lines.append(f"- `{r['name']}` ({r['language']}, pushed `{r['pushed_at']}`)")
    else:
        lines.append("- **Recent Public Events:** Unavailable")

    lines.extend([
        "",
        "## 2. Self-Reported Daily Check-Ins (Last 7 Logged Entries)",
        "",
        "> Note: The entries below are personally recorded in `data/daily-progress.json` and kept separate from verified GitHub activity.",
        "",
        "| Date | Problems Solved | Learning Time | Topics | Milestone | Creative Work | Next Priority |",
        "| :--- | :---: | :---: | :--- | :--- | :--- | :--- |",
    ])

    for e in recent_entries:
        probs = str(e["coding_problems_solved"]) if e.get("coding_problems_solved") is not None else "—"
        mins = f"{e['learning_minutes']}m" if e.get("learning_minutes") is not None else "—"
        topics = ", ".join(e.get("learning_topics", [])) or "—"
        milestone = "; ".join(e.get("project_milestones", [])) or "—"
        creative = "; ".join(e.get("creative_design_work", [])) or "—"
        next_p = e.get("next_priority") or "—"
        lines.append(f"| {e.get('date', '—')} | {probs} | {mins} | {topics} | {milestone} | {creative} | {next_p} |")

    if recent_entries and recent_entries[0].get("daily_reflection"):
        lines.extend([
            "",
            f"**Latest Reflection ({recent_entries[0].get('date')}):** _{recent_entries[0]['daily_reflection']}_",
        ])

    lines.append("")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> int:
    progress = load_daily_progress(PROGRESS_PATH)
    username = progress.get("profile", {}).get("github_username", "SowmyadamodaranJ")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    cal = fetch_contribution_calendar(username, token=token)
    act = fetch_public_github_activity(username, token=token)

    render_streak_pulse_svg(cal, STREAK_SVG_PATH)
    render_daily_momentum_svg(cal, act, progress, MOMENTUM_SVG_PATH)
    render_weekly_review_md(cal, act, progress, WEEKLY_REVIEW_PATH)

    print(f"Calendar status: {cal['status']} ({cal['source']})")
    if cal["status"] == "verified":
        print(
            f"Current streak: {cal['current_streak']} | Longest: {cal['longest_streak']} | Total (12m): {cal['total_contributions']}"
        )
    print(f"Activity status: {act['status']}")
    print(f"Generated: {STREAK_SVG_PATH.relative_to(ROOT)}, {MOMENTUM_SVG_PATH.relative_to(ROOT)}, {WEEKLY_REVIEW_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
