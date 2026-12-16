#!/usr/bin/env python3
"""Generate SD Streak Pulse, Daily Momentum, Animated Coding Profiles SVGs, and Weekly Review.

Combines:
1. Verified public GitHub contribution calendar & recent public repository/event activity.
2. Live LeetCode (LeetCard) and CodeChef profile statistics.
3. Self-reported personal check-in entries from data/daily-progress.json.

Handles missing data, stale calendars, duplicate dates (latest valid wins),
and API failures gracefully without inventing statistics.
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

try:
    from zoneinfo import ZoneInfo
except ImportError:  # pragma: no cover
    ZoneInfo = None  # type: ignore[assignment]


ROOT = Path(__file__).resolve().parent.parent
PROGRESS_PATH = ROOT / "data" / "daily-progress.json"
STREAK_SVG_PATH = ROOT / "assets" / "streak-pulse.svg"
ARCADE_SVG_PATH = ROOT / "assets" / "contribution-arcade.svg"
MOMENTUM_SVG_PATH = ROOT / "assets" / "daily-momentum.svg"
CODING_SVG_PATH = ROOT / "assets" / "coding-profiles.svg"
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


def get_local_now(tz_name: str = "Asia/Kolkata") -> dt.datetime:
    """Return timezone-aware current datetime for the configured timezone."""
    if ZoneInfo is not None:
        try:
            return dt.datetime.now(ZoneInfo(tz_name))
        except Exception:
            pass
    ist = dt.timezone(dt.timedelta(hours=5, minutes=30))
    return dt.datetime.now(ist)


def http_get_text(url: str, headers: dict[str, str] | None = None, timeout: int = 12) -> str:
    req_headers = {"User-Agent": "SD-DailyMomentum/1.0"}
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
    """Compute verified current streak, longest streak, active days, and calendar freshness."""
    if not days:
        return {
            "current_streak": 0,
            "current_range": "No activity",
            "longest_streak": 0,
            "longest_range": "No activity",
            "active_days": 0,
            "latest_date": None,
            "is_stale": True,
        }

    by_date: dict[dt.date, int] = {}
    for d in days:
        parsed = dt.date.fromisoformat(d["date"])
        by_date[parsed] = max(0, int(d["count"]))

    sorted_dates = sorted(by_date.keys())
    latest_date = sorted_dates[-1]
    today = reference_date or latest_date
    stale_gap = (today - latest_date).days
    is_stale = stale_gap > 1

    active_days = sum(1 for c in by_date.values() if c > 0)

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

    def fmt_range(start: dt.date | None, end: dt.date | None) -> str:
        if start is None or end is None:
            return "No active streak"
        if start == end:
            return start.strftime("%b %d, %Y")
        if start.year == end.year:
            return f"{start.strftime('%b %d')} – {end.strftime('%b %d, %Y')}"
        return f"{start.strftime('%b %d, %Y')} – {end.strftime('%b %d, %Y')}"

    if is_stale:
        return {
            "current_streak": 0,
            "current_range": f"Stale calendar (latest: {latest_date.isoformat()})",
            "longest_streak": longest,
            "longest_range": fmt_range(longest_start, longest_end) if longest > 0 else "No active streak",
            "active_days": active_days,
            "latest_date": latest_date.isoformat(),
            "is_stale": True,
        }

    anchor: dt.date | None = today if today <= latest_date else latest_date
    if anchor is not None and by_date.get(anchor, 0) == 0:
        yesterday = today - dt.timedelta(days=1)
        if by_date.get(yesterday, 0) > 0:
            anchor = yesterday
        else:
            anchor = None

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

    return {
        "current_streak": current,
        "current_range": fmt_range(current_start, current_end) if current > 0 else "No active streak",
        "longest_streak": longest,
        "longest_range": fmt_range(longest_start, longest_end) if longest > 0 else "No active streak",
        "active_days": active_days,
        "latest_date": latest_date.isoformat(),
        "is_stale": False,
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
    for tag in re.findall(r'<td\b[^>]*data-date="[^"]+"[^>]*>', raw_html):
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


def fetch_contribution_calendar(
    username: str,
    token: str | None = None,
    tz_name: str = "Asia/Kolkata",
) -> dict[str, Any]:
    """Fetch verified GitHub contribution calendar via GraphQL or public HTML fallback."""
    local_today = get_local_now(tz_name).date()

    if token:
        try:
            resp = http_post_json(
                "https://api.github.com/graphql",
                {"query": GRAPHQL_QUERY, "variables": {"login": username}},
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "User-Agent": "SD-DailyMomentum/1.0",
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
            streaks = compute_streaks(days, reference_date=local_today)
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
        streaks = compute_streaks(parsed["days"], reference_date=local_today)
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
            "latest_date": None,
            "is_stale": True,
        }


def fetch_public_github_activity(
    username: str,
    token: str | None = None,
    tz_name: str = "Asia/Kolkata",
) -> dict[str, Any]:
    """Fetch recent public GitHub events (limited recent window) and recently pushed repos."""
    headers = {"User-Agent": "SD-DailyMomentum/1.0"}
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
        observed_commits_7d = 0
        last_event_local = "None in recent feed"
        target_tz = (
            ZoneInfo(tz_name)
            if ZoneInfo is not None
            else dt.timezone(dt.timedelta(hours=5, minutes=30))
        )

        for idx, ev in enumerate(events_raw):
            created = dt.datetime.fromisoformat(ev["created_at"].replace("Z", "+00:00"))
            if idx == 0:
                last_event_local = created.astimezone(target_tz).strftime("%b %d, %H:%M IST")
            if created >= cutoff:
                events_7d += 1
                if ev.get("type") == "PushEvent":
                    observed_commits_7d += len(ev.get("payload", {}).get("commits", [])) or int(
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
            "observed_commits_7d": observed_commits_7d,
            "last_event_ist": last_event_local,
            "recent_repos": recent_repos,
        }
    except Exception as exc:
        return {
            "status": "unavailable",
            "error": type(exc).__name__,
            "events_7d": None,
            "observed_commits_7d": None,
            "last_event_ist": "Unavailable",
            "recent_repos": [],
        }


def parse_leetcard_svg(svg_text: str) -> dict[str, Any]:
    """Parse verified LeetCode stats from LeetCard SVG text."""
    rank_m = re.search(r'id="ranking"[^>]*>(#[\d,]+)<', svg_text)
    total_m = re.search(r'id="total-solved-text"[^>]*>(\d+)<', svg_text)
    easy_m = re.search(r'id="easy-solved-count"[^>]*>(\d+)\s*/\s*(\d+)<', svg_text)
    med_m = re.search(r'id="medium-solved-count"[^>]*>(\d+)\s*/\s*(\d+)<', svg_text)
    hard_m = re.search(r'id="hard-solved-count"[^>]*>(\d+)\s*/\s*(\d+)<', svg_text)

    if not (total_m and easy_m and med_m and hard_m):
        raise ValueError("Unable to parse LeetCode stats from LeetCard SVG.")

    return {
        "status": "verified",
        "rank": rank_m.group(1) if rank_m else "N/A",
        "total_solved": int(total_m.group(1)),
        "easy": (int(easy_m.group(1)), int(easy_m.group(2))),
        "medium": (int(med_m.group(1)), int(med_m.group(2))),
        "hard": (int(hard_m.group(1)), int(hard_m.group(2))),
    }


def fetch_leetcode_stats(username: str = "Sowmya_damodaran") -> dict[str, Any]:
    """Fetch live LeetCode statistics via LeetCard SVG endpoint."""
    try:
        svg_text = http_get_text(f"https://leetcard.jacoblin.cool/{username}")
        data = parse_leetcard_svg(svg_text)
        data["username"] = username
        return data
    except Exception as exc:
        return {
            "status": "unavailable",
            "username": username,
            "error": type(exc).__name__,
            "rank": "Unavailable",
            "total_solved": None,
            "easy": None,
            "medium": None,
            "hard": None,
        }


def parse_codechef_html(raw_html: str) -> dict[str, Any]:
    """Parse verified CodeChef profile rating, highest rating, stars, and problems solved."""
    rating_m = re.search(r'<div[^>]*class="rating-number"[^>]*>\s*(\d+)\s*<', raw_html)
    highest_m = re.search(r"Highest Rating\s*(\d+)", raw_html)
    solved_m = re.search(r"Total Problems Solved:\s*(\d+)", raw_html)
    stars_m = re.search(
        r'<(?:span|div)[^>]*class="rating-star"[^>]*>(.*?)</(?:span|div)>',
        raw_html,
        flags=re.DOTALL,
    )

    if not (rating_m or solved_m):
        raise ValueError("Unable to parse CodeChef stats from profile HTML.")

    star_count = stars_m.group(1).count("&#9733;") + stars_m.group(1).count("★") if stars_m else 0
    return {
        "status": "verified",
        "rating": int(rating_m.group(1)) if rating_m else None,
        "highest_rating": int(highest_m.group(1)) if highest_m else None,
        "problems_solved": int(solved_m.group(1)) if solved_m else None,
        "stars": f"{star_count}★" if star_count > 0 else "Unrated",
    }


def fetch_codechef_stats(username: str = "damodaran_2007") -> dict[str, Any]:
    """Fetch live CodeChef statistics from public user profile page."""
    try:
        raw_html = http_get_text(f"https://www.codechef.com/users/{username}")
        data = parse_codechef_html(raw_html)
        data["username"] = username
        return data
    except Exception as exc:
        return {
            "status": "unavailable",
            "username": username,
            "error": type(exc).__name__,
            "rating": None,
            "highest_rating": None,
            "problems_solved": None,
            "stars": "Unavailable",
        }


def validate_progress_entry(entry: Any) -> dict[str, Any] | None:
    """Validate and normalize a single self-reported check-in entry."""
    if not isinstance(entry, dict):
        return None
    date_val = entry.get("date")
    if not isinstance(date_val, str):
        return None
    try:
        dt.date.fromisoformat(date_val)
    except ValueError:
        return None

    def opt_nonneg_int(val: Any) -> int | None | str:
        if val is None:
            return None
        if isinstance(val, bool) or not isinstance(val, int) or val < 0:
            return "INVALID"
        return val

    probs = opt_nonneg_int(entry.get("coding_problems_solved"))
    mins = opt_nonneg_int(entry.get("learning_minutes"))
    if probs == "INVALID" or mins == "INVALID":
        return None

    def str_list(val: Any) -> list[str] | None:
        if val is None:
            return []
        if not isinstance(val, list):
            return None
        return [str(x).strip() for x in val if str(x).strip()]

    topics = str_list(entry.get("learning_topics"))
    milestones = str_list(entry.get("project_milestones"))
    creative = str_list(entry.get("creative_design_work"))
    if topics is None or milestones is None or creative is None:
        return None

    reflection = entry.get("daily_reflection")
    next_prio = entry.get("next_priority")
    if reflection is not None and not isinstance(reflection, str):
        return None
    if next_prio is not None and not isinstance(next_prio, str):
        return None

    return {
        "date": date_val,
        "coding_problems_solved": probs,
        "learning_minutes": mins,
        "learning_topics": topics,
        "project_milestones": milestones,
        "creative_design_work": creative,
        "daily_reflection": reflection.strip() if isinstance(reflection, str) else "",
        "next_priority": next_prio.strip() if isinstance(next_prio, str) else "",
    }


def load_daily_progress(path: Path) -> dict[str, Any]:
    """Load and validate personal daily progress JSON (latest valid entry wins on duplicates)."""
    default_profile = {"github_username": "SowmyadamodaranJ", "timezone": "Asia/Kolkata"}
    if not path.exists():
        return {"profile": default_profile, "entries": []}

    with path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    if not isinstance(raw, dict):
        raise ValueError("daily-progress.json root must be a JSON object.")

    profile = raw.get("profile")
    if not isinstance(profile, dict):
        profile = default_profile

    raw_entries = raw.get("entries", [])
    if not isinstance(raw_entries, list):
        raise ValueError("daily-progress.json 'entries' must be a JSON array.")

    seen: dict[str, dict[str, Any]] = {}
    for entry in raw_entries:
        normalized = validate_progress_entry(entry)
        if normalized is not None:
            seen[normalized["date"]] = normalized

    ordered = [seen[k] for k in sorted(seen.keys())]
    return {"profile": profile, "entries": ordered}


def render_streak_pulse_svg(cal: dict[str, Any], out_path: Path, tz_name: str = "Asia/Kolkata") -> None:
    """Render SD Streak Pulse SVG card in White & Blue with connected contribution heatmap."""
    verified = cal.get("status") == "verified"
    is_stale = bool(cal.get("is_stale"))
    now_str = get_local_now(tz_name).strftime("%Y-%m-%d %H:%M IST")

    cur_str = str(cal["current_streak"]) if verified else "--"
    cur_unit = "day" if cal.get("current_streak") == 1 else "days"
    cur_range = cal["current_range"]
    long_str = f"{cal['longest_streak']} {'day' if cal.get('longest_streak') == 1 else 'days'}" if verified else "--"
    long_range = cal["longest_range"]
    total_str = f"{cal['total_contributions']:,}" if verified else "--"
    active_str = f"{cal['active_days']} active days" if verified else "Data unavailable"

    if verified:
        latest_d = cal.get("latest_date") or "unknown"
        freshness = f"Stale · {cal['source']} (through {latest_d})" if is_stale else f"Verified: {cal['source']} · Through {latest_d}"
    else:
        freshness = f"{cal.get('source', 'Unavailable')} · Checked {now_str}"

    days = cal.get("days", [])
    # Crisp White & Blue contribution scale
    level_colors = {
        0: "#0D2047",
        1: "#1D4ED8",
        2: "#2563EB",
        3: "#38BDF8",
        4: "#FFFFFF",
    }

    heatmap_rects: list[str] = []
    if days:
        first_dt = dt.date.fromisoformat(days[0]["date"])
        first_dow = (first_dt.weekday() + 1) % 7
        padded: list[dict[str, Any] | None] = [None] * first_dow + days
        weeks: list[list[dict[str, Any] | None]] = [
            padded[i : i + 7] for i in range(0, len(padded), 7)
        ][-52:]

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
            '<text x="600" y="285" text-anchor="middle" font-family="\'Segoe UI\', sans-serif" font-size="14" fill="#BAE6FD">'
            "GitHub contribution calendar unavailable — displaying unavailable state without placeholder metrics."
            "</text>"
        )

    heatmap_markup = "\n    ".join(heatmap_rects)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 398" width="1200" height="398" fill="none" role="img" aria-label="SD Streak Pulse — Verified GitHub Contribution Streak and Heatmap">
  <defs>
    <linearGradient id="spBg" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#041026"/>
      <stop offset="50%" stop-color="#0B224D"/>
      <stop offset="100%" stop-color="#081A3D"/>
    </linearGradient>

    <radialGradient id="spGlowCenter" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#38BDF8" stop-opacity="0.35"/>
      <stop offset="65%" stop-color="#2563EB" stop-opacity="0.16"/>
      <stop offset="100%" stop-color="#2563EB" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="spGlass" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.12"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.035"/>
    </linearGradient>

    <linearGradient id="spRim" x1="0" y1="0" x2="1200" y2="398" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.75"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.75"/>
    </linearGradient>

    <linearGradient id="spNumGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="100%" stop-color="#93C5FD"/>
    </linearGradient>

    <linearGradient id="flameGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#FFFFFF"/>
      <stop offset="55%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#2563EB"/>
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

    <rect x="20" y="14" width="1160" height="370" rx="20" fill="url(#spGlass)" stroke="url(#spRim)" stroke-width="1.4"/>
    <path d="M 20 34 Q 20 14 40 14 L 1160 14 Q 1180 14 1180 34 L 1180 95 Q 600 120 20 88 Z" fill="#FFFFFF" opacity="0.04"/>

    <text x="52" y="44" font-family="'Segoe UI', sans-serif" font-size="12.5" font-weight="800" letter-spacing="2.2" fill="#FFFFFF">SD · STREAK PULSE</text>
    <text x="1148" y="44" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" font-weight="600" fill="#BAE6FD">{esc(freshness)}</text>

    <!-- Left Metric: Total Contributions -->
    <text x="235" y="92" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" letter-spacing="1.6" fill="#BAE6FD">TOTAL CONTRIBUTIONS</text>
    <text x="235" y="136" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="38" font-weight="800" fill="#FFFFFF">{esc(total_str)}</text>
    <text x="235" y="160" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11.5" fill="#93C5FD">{esc(active_str)} (12m)</text>

    <line x1="425" y1="68" x2="425" y2="172" stroke="#FFFFFF" stroke-opacity="0.14" stroke-width="1"/>
    <line x1="775" y1="68" x2="775" y2="172" stroke="#FFFFFF" stroke-opacity="0.14" stroke-width="1"/>

    <!-- Central Focal Point: Cyan/Blue Glowing Circle + Flame + Current Streak -->
    <circle cx="600" cy="112" r="64" stroke="#38BDF8" stroke-width="1.8" opacity="0.4">
      <animate attributeName="r" values="61;66;61" dur="3.4s" repeatCount="indefinite"/>
      <animate attributeName="opacity" values="0.25;0.65;0.25" dur="3.4s" repeatCount="indefinite"/>
    </circle>
    <circle cx="600" cy="112" r="56" fill="#041026" fill-opacity="0.78" stroke="#38BDF8" stroke-width="2.6" filter="url(#cyanGlow)"/>

    <path d="M600 66 C600 66 607 72 607 78 C607 82 604 85 600 85 C596 85 593 82 593 78 C593 74.5 595.5 72 597 70 C597 72 598.5 73.5 599.5 73.5 C599.5 70.5 600 66 600 66 Z" fill="url(#flameGrad)"/>

    <text x="600" y="124" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="40" font-weight="800" fill="url(#spNumGrad)">{esc(cur_str)}</text>
    <text x="600" y="143" text-anchor="middle" font-family="'Fira Code', monospace" font-size="10.5" font-weight="700" letter-spacing="1.2" fill="#E0F2FE">CURRENT STREAK ({esc(cur_unit.upper())})</text>
    <text x="600" y="186" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11" fill="#FFFFFF">{esc(cur_range)}</text>

    <!-- Right Metric: Longest Streak -->
    <text x="965" y="92" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" letter-spacing="1.6" fill="#BAE6FD">LONGEST STREAK</text>
    <text x="965" y="136" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="38" font-weight="800" fill="#FFFFFF">{esc(long_str)}</text>
    <text x="965" y="160" text-anchor="middle" font-family="'Fira Code', monospace" font-size="11.5" fill="#93C5FD">{esc(long_range)}</text>

    <!-- Connected Heatmap Section -->
    <line x1="50" y1="198" x2="1150" y2="198" stroke="#FFFFFF" stroke-opacity="0.12" stroke-width="1"/>
    {heatmap_markup}

    <text x="82" y="370" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">52-Week Contribution Activity · Synced {esc(now_str)}</text>
    <g transform="translate(960, 358)">
      <text x="0" y="11" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">Less</text>
      <rect x="34" y="1" width="12" height="12" rx="2.5" fill="#0D2047"/>
      <rect x="50" y="1" width="12" height="12" rx="2.5" fill="#1D4ED8"/>
      <rect x="66" y="1" width="12" height="12" rx="2.5" fill="#2563EB"/>
      <rect x="82" y="1" width="12" height="12" rx="2.5" fill="#38BDF8"/>
      <rect x="98" y="1" width="12" height="12" rx="2.5" fill="#FFFFFF"/>
      <text x="118" y="11" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">More</text>
    </g>
  </g>
</svg>
'''
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")


def render_contribution_arcade_svg(cal: dict[str, Any], out_path: Path, tz_name: str = "Asia/Kolkata") -> None:
    """Render a daily-updated White & Blue game-animation showcase across the real 52-week contribution grid."""
    verified = cal.get("status") == "verified"
    now_str = get_local_now(tz_name).strftime("%Y-%m-%d %H:%M IST")

    total_contrib = cal.get("total_contributions") if verified else None
    cur_streak = cal.get("current_streak") if verified else None
    long_streak = cal.get("longest_streak") if verified else None
    active_days = cal.get("active_days") if verified else None

    score_txt = f"{total_contrib * 10:,} XP" if total_contrib is not None else "-- XP"
    level_num = (1 + total_contrib // 25) if total_contrib is not None else "--"
    xp_progress_w = max(8, min(140, int(((total_contrib % 25) / 25) * 140))) if total_contrib is not None else 0
    combo_txt = f"{cur_streak}x" if cur_streak is not None else "--"
    best_txt = f"{long_streak}d" if long_streak is not None else "--"
    active_txt = f"{active_days}" if active_days is not None else "--"

    days = cal.get("days", [])
    level_colors = {
        0: "#0A1B3D",
        1: "#1D4ED8",
        2: "#2563EB",
        3: "#38BDF8",
        4: "#BAE6FD",
    }

    dur = 18.0
    lead_offset = 0.50  # head starts 0.50s ahead so all trailing segments start on board
    cells_markup: list[str] = []
    runner_markup = ""

    if days:
        first_dt = dt.date.fromisoformat(days[0]["date"])
        first_dow = (first_dt.weekday() + 1) % 7
        padded: list[dict[str, Any] | None] = [None] * first_dow + days
        weeks: list[list[dict[str, Any] | None]] = [
            padded[i : i + 7] for i in range(0, len(padded), 7)
        ][-52:]

        cell = 15
        gap = 5
        step = cell + gap
        grid_w = len(weeks) * step - gap
        start_x = (1200 - grid_w) / 2
        start_y = 112

        # Build continuous serpentine path through every grid cell center (every step == 20px)
        path_points: list[tuple[float, float]] = []
        coord_to_step: dict[tuple[int, int], int] = {}
        for w_idx in range(len(weeks)):
            rows = range(7) if w_idx % 2 == 0 else range(6, -1, -1)
            for d_idx in rows:
                cx = start_x + w_idx * step + cell / 2
                cy = start_y + d_idx * step + cell / 2
                coord_to_step[(w_idx, d_idx)] = len(path_points)
                path_points.append((cx, cy))

        total_steps = max(1, len(path_points) - 1)
        path_d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in path_points)

        for w_idx, week in enumerate(weeks):
            for d_idx, item in enumerate(week):
                if item is None:
                    continue
                x = start_x + w_idx * step
                y = start_y + d_idx * step
                lvl = max(0, min(4, int(item.get("level", 0))))
                base = level_colors[lvl]
                if lvl > 0:
                    idx = coord_to_step[(w_idx, d_idx)]
                    p_hit = ((idx / total_steps) - (lead_offset / dur)) % 1.0
                    p_pre = max(0.001, p_hit - 0.004)
                    p_post = min(0.994, p_hit + 0.018)
                    if 0.005 < p_pre < p_hit < p_post < 0.995:
                        cells_markup.append(
                            f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{base}" stroke="#38BDF8" stroke-opacity="0.45" stroke-width="0.8">'
                            f'<animate attributeName="fill" keyTimes="0;{p_pre:.4f};{p_hit:.4f};{p_post:.4f};1" '
                            f'values="{base};{base};#FFFFFF;#091A3C;{base}" dur="{dur:.0f}s" repeatCount="indefinite"/>'
                            f"<title>{esc(item['date'])}: {item['count']} contributions</title></rect>"
                        )
                    else:
                        cells_markup.append(
                            f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{base}" stroke="#38BDF8" stroke-opacity="0.45" stroke-width="0.8">'
                            f"<title>{esc(item['date'])}: {item['count']} contributions</title></rect>"
                        )
                else:
                    cells_markup.append(
                        f'<rect x="{x:.1f}" y="{y}" width="{cell}" height="{cell}" rx="3.5" fill="{base}" fill-opacity="0.72">'
                        f"<title>{esc(item['date'])}: 0 contributions</title></rect>"
                    )

        # Cyber-Snake Runner (5 trailing segments + glowing white/sky-blue head)
        tail_specs = [
            (0.00, 4.5, "#1D4ED8", 0.55),
            (-0.10, 5.2, "#2563EB", 0.70),
            (-0.20, 6.0, "#38BDF8", 0.82),
            (-0.30, 6.8, "#7DD3FC", 0.92),
            (-0.40, 7.6, "#E0F2FE", 0.96),
        ]
        trail_els = []
        for begin_s, radius, col, op in tail_specs:
            trail_els.append(
                f'<circle r="{radius}" fill="{col}" opacity="{op}">'
                f'<animateMotion path="{path_d}" dur="{dur:.0f}s" begin="{begin_s:.2f}s" repeatCount="indefinite"/>'
                f"</circle>"
            )
        head_el = (
            f'<g filter="url(#arcadeGlow)">'
            f'<circle r="9.2" fill="#FFFFFF" stroke="#38BDF8" stroke-width="2.2">'
            f'<animateMotion path="{path_d}" dur="{dur:.0f}s" begin="-{lead_offset:.2f}s" repeatCount="indefinite"/>'
            f"</circle>"
            f"</g>"
        )
        runner_markup = "\n    ".join(trail_els + [head_el])
    else:
        cells_markup.append(
            '<text x="600" y="190" text-anchor="middle" font-family="\'Segoe UI\', sans-serif" font-size="14" fill="#BAE6FD">'
            "Contribution arena paused — GitHub calendar data temporarily unavailable."
            "</text>"
        )

    arena_markup = "\n    ".join(cells_markup)

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 320" width="1200" height="320" fill="none" role="img" aria-label="SD Contribution Arcade — Daily Game Animation of Verified GitHub Contributions">
  <defs>
    <linearGradient id="acBg" x1="0" y1="0" x2="1200" y2="320" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#041026"/>
      <stop offset="50%" stop-color="#0B224D"/>
      <stop offset="100%" stop-color="#081A3D"/>
    </linearGradient>
    <linearGradient id="acGlass" x1="0" y1="0" x2="1200" y2="320" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.13"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.035"/>
    </linearGradient>
    <linearGradient id="acRim" x1="0" y1="0" x2="1200" y2="320" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.78"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.6"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.78"/>
    </linearGradient>
    <linearGradient id="xpFill" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#2563EB"/>
      <stop offset="50%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#FFFFFF"/>
    </linearGradient>
    <filter id="arcadeGlow" x="-60%" y="-60%" width="220%" height="220%">
      <feGaussianBlur stdDeviation="4.5" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>
    <pattern id="arcadeGrid" width="24" height="24" patternUnits="userSpaceOnUse">
      <path d="M 24 0 L 0 0 0 24" fill="none" stroke="#FFFFFF" stroke-opacity="0.04" stroke-width="1"/>
    </pattern>
    <clipPath id="acClip">
      <rect width="1200" height="320" rx="22"/>
    </clipPath>
  </defs>

  <g clip-path="url(#acClip)">
    <rect width="1200" height="320" fill="url(#acBg)"/>
    <rect width="1200" height="320" fill="url(#arcadeGrid)"/>
    <rect x="20" y="14" width="1160" height="292" rx="20" fill="url(#acGlass)" stroke="url(#acRim)" stroke-width="1.4"/>

    <!-- Top Game HUD -->
    <text x="48" y="45" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="800" letter-spacing="2.2" fill="#FFFFFF">SD · CONTRIBUTION ARCADE</text>

    <!-- Level & XP Bar -->
    <g transform="translate(310, 27)">
      <rect width="236" height="26" rx="13" fill="#041026" fill-opacity="0.72" stroke="#60A5FA" stroke-opacity="0.55"/>
      <text x="14" y="17" font-family="'Fira Code', monospace" font-size="10.5" font-weight="700" fill="#FFFFFF">LVL {esc(level_num)}</text>
      <rect x="74" y="9" width="144" height="8" rx="4" fill="#FFFFFF" fill-opacity="0.14"/>
      <rect x="74" y="9" width="{xp_progress_w}" height="8" rx="4" fill="url(#xpFill)"/>
    </g>

    <!-- Streak Combo Chip -->
    <g transform="translate(566, 27)">
      <rect width="186" height="26" rx="13" fill="#2563EB" fill-opacity="0.35" stroke="#38BDF8" stroke-opacity="0.7"/>
      <circle cx="15" cy="13" r="3.5" fill="#FFFFFF">
        <animate attributeName="opacity" values="1;0.3;1" dur="1.4s" repeatCount="indefinite"/>
      </circle>
      <text x="27" y="17" font-family="'Fira Code', monospace" font-size="10.5" font-weight="700" fill="#FFFFFF">COMBO: {esc(combo_txt)} · BEST {esc(best_txt)}</text>
    </g>

    <!-- Score & Active Days -->
    <text x="1152" y="44" text-anchor="end" font-family="'Fira Code', monospace" font-size="11.5" font-weight="700" fill="#E0F2FE">SCORE: {esc(score_txt)} · {esc(active_txt)} DAYS</text>

    <!-- Arena Inner Glass Frame -->
    <rect x="44" y="68" width="1112" height="202" rx="14" fill="#041026" fill-opacity="0.68" stroke="#38BDF8" stroke-opacity="0.32"/>
    <text x="64" y="92" font-family="'Fira Code', monospace" font-size="10.5" font-weight="700" fill="#93C5FD">52-WEEK LIVE CONTRIBUTION RUNNER · COLLECTING ACTIVE COMMIT BLOCKS</text>
    <text x="1136" y="92" text-anchor="end" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">AUTO-SYNC: {esc(now_str)}</text>

    <!-- Contribution Blocks & Animated Runner -->
    {arena_markup}
    {runner_markup}

    <!-- Bottom Arcade Status Bar -->
    <text x="48" y="292" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">MODE: DAILY LIVE ARCADE · SOURCE: VERIFIED GITHUB CALENDAR</text>
    <text x="1152" y="292" text-anchor="end" font-family="'Fira Code', monospace" font-size="10.5" fill="#93C5FD">NEXT SCHEDULED RUN: 8:30 PM IST</text>
  </g>
</svg>
'''
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(svg, encoding="utf-8")


def render_coding_profiles_svg(
    cal: dict[str, Any],
    lc: dict[str, Any],
    cc: dict[str, Any],
    out_path: Path,
    tz_name: str = "Asia/Kolkata",
) -> None:
    """Render an animated White & Blue 3-panel Coding Profiles SVG from live verified stats."""
    now_str = get_local_now(tz_name).strftime("%Y-%m-%d %H:%M IST")

    gh_ok = cal.get("status") == "verified"
    lc_ok = lc.get("status") == "verified"
    cc_ok = cc.get("status") == "verified"

    combined_solved = None
    if lc_ok and cc_ok and lc.get("total_solved") is not None and cc.get("problems_solved") is not None:
        combined_solved = lc["total_solved"] + cc["problems_solved"]
    combined_label = f"{combined_solved} VERIFIED PROBLEMS (LC + CC)" if combined_solved is not None else "LIVE CODING TELEMETRY"

    # GitHub stats
    gh_total = f"{cal['total_contributions']:,}" if gh_ok else "--"
    gh_streak = f"{cal['current_streak']}d cur · {cal['longest_streak']}d max" if gh_ok else "Unavailable"
    gh_active = f"{cal['active_days']} active days (12m)" if gh_ok else "Unavailable"

    # LeetCode stats & animated ring/bars
    lc_total = str(lc["total_solved"]) if lc_ok else "--"
    lc_rank = lc["rank"] if lc_ok else "Unavailable"
    if lc_ok:
        e_cur, e_max = lc["easy"]
        m_cur, m_max = lc["medium"]
        h_cur, h_max = lc["hard"]
        e_w = max(8, min(176, int((e_cur / max(1, e_max)) * 176)))
        m_w = max(8, min(176, int((m_cur / max(1, m_max)) * 176)))
        h_w = max(6, min(176, int((h_cur / max(1, h_max)) * 176)))
        e_txt = f"{e_cur}/{e_max}"
        m_txt = f"{m_cur}/{m_max}"
        h_txt = f"{h_cur}/{h_max}"
        ring_dash = max(18, min(210, int((lc["total_solved"] / 1000) * 214)))
    else:
        e_w = m_w = h_w = 0
        e_txt = m_txt = h_txt = "--"
        ring_dash = 0

    # CodeChef stats
    cc_solved = str(cc["problems_solved"]) if cc_ok and cc.get("problems_solved") is not None else "--"
    cc_rating = str(cc["rating"]) if cc_ok and cc.get("rating") is not None else "--"
    cc_peak = f"Peak {cc['highest_rating']} · {cc['stars']}" if cc_ok and cc.get("highest_rating") else "Unavailable"
    cc_bar_w = max(20, min(296, int(((cc.get("problems_solved") or 0) / 500) * 296))) if cc_ok else 0

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 285" width="1200" height="285" fill="none" role="img" aria-label="SD Animated Coding Profiles — GitHub, LeetCode, and CodeChef">
  <defs>
    <linearGradient id="cpBg" x1="0" y1="0" x2="1200" y2="285" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#041026"/>
      <stop offset="50%" stop-color="#0B224D"/>
      <stop offset="100%" stop-color="#091D42"/>
    </linearGradient>
    <linearGradient id="cpGlass" x1="0" y1="0" x2="1200" y2="285" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.13"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.04"/>
    </linearGradient>
    <linearGradient id="cpRim" x1="0" y1="0" x2="1200" y2="285" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.75"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.75"/>
    </linearGradient>
    <linearGradient id="barBlue" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="#2563EB"/>
      <stop offset="50%" stop-color="#38BDF8"/>
      <stop offset="100%" stop-color="#FFFFFF"/>
    </linearGradient>
    <clipPath id="cpClip">
      <rect width="1200" height="285" rx="22"/>
    </clipPath>
  </defs>

  <g clip-path="url(#cpClip)">
    <rect width="1200" height="285" fill="url(#cpBg)"/>
    <rect x="20" y="14" width="1160" height="257" rx="20" fill="url(#cpGlass)" stroke="url(#cpRim)" stroke-width="1.4"/>

    <!-- Header -->
    <text x="48" y="45" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="800" letter-spacing="2.2" fill="#FFFFFF">SD · CODING PROFILES</text>
    <rect x="240" y="29" width="268" height="22" rx="11" fill="#2563EB" fill-opacity="0.32" stroke="#93C5FD" stroke-opacity="0.6"/>
    <circle cx="255" cy="40" r="3.5" fill="#FFFFFF">
      <animate attributeName="opacity" values="1;0.35;1" dur="1.8s" repeatCount="indefinite"/>
    </circle>
    <text x="267" y="44" font-family="'Fira Code', monospace" font-size="10" font-weight="700" fill="#FFFFFF">{esc(combined_label)}</text>
    <text x="1152" y="44" text-anchor="end" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">Synced: {esc(now_str)}</text>

    <!-- Panel 1: GitHub -->
    <g transform="translate(44, 66)">
      <rect width="352" height="184" rx="16" fill="#041026" fill-opacity="0.65" stroke="#60A5FA" stroke-opacity="0.45"/>
      <text x="22" y="30" font-family="'Segoe UI', sans-serif" font-size="15" font-weight="800" fill="#FFFFFF">GitHub</text>
      <text x="330" y="30" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#93C5FD">@SowmyadamodaranJ</text>

      <text x="22" y="76" font-family="'Segoe UI', sans-serif" font-size="34" font-weight="800" fill="#FFFFFF">{esc(gh_total)}</text>
      <text x="22" y="96" font-family="'Segoe UI', sans-serif" font-size="12" fill="#BAE6FD">Contributions (Last 12 Months)</text>

      <text x="22" y="126" font-family="'Fira Code', monospace" font-size="11.5" fill="#E0F2FE">{esc(gh_streak)}</text>
      <text x="22" y="145" font-family="'Fira Code', monospace" font-size="11.5" fill="#93C5FD">{esc(gh_active)}</text>

      <rect x="22" y="160" width="308" height="6" rx="3" fill="#FFFFFF" fill-opacity="0.12"/>
      <rect x="22" y="160" width="230" height="6" rx="3" fill="url(#barBlue)">
        <animate attributeName="width" values="120;245;230" dur="3.6s" repeatCount="indefinite"/>
      </rect>
    </g>

    <!-- Panel 2: LeetCode -->
    <g transform="translate(424, 66)">
      <rect width="352" height="184" rx="16" fill="#041026" fill-opacity="0.65" stroke="#FFFFFF" stroke-opacity="0.48"/>
      <text x="22" y="30" font-family="'Segoe UI', sans-serif" font-size="15" font-weight="800" fill="#FFFFFF">LeetCode</text>
      <text x="330" y="30" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">Rank {esc(lc_rank)}</text>

      <!-- Animated Progress Ring -->
      <circle cx="68" cy="108" r="34" stroke="#FFFFFF" stroke-opacity="0.14" stroke-width="6.5"/>
      <circle cx="68" cy="108" r="34" stroke="#38BDF8" stroke-width="6.5" stroke-linecap="round" stroke-dasharray="{ring_dash} 220" transform="rotate(-90 68 108)">
        <animate attributeName="stroke-dasharray" from="0 220" to="{ring_dash} 220" dur="1.4s" fill="freeze"/>
      </circle>
      <text x="68" y="112" text-anchor="middle" font-family="'Segoe UI', sans-serif" font-size="22" font-weight="800" fill="#FFFFFF">{esc(lc_total)}</text>
      <text x="68" y="128" text-anchor="middle" font-family="'Fira Code', monospace" font-size="9.5" fill="#BAE6FD">SOLVED</text>

      <!-- Easy / Medium / Hard Animated Bars -->
      <text x="126" y="72" font-family="'Segoe UI', sans-serif" font-size="11.5" font-weight="700" fill="#FFFFFF">Easy</text>
      <text x="330" y="72" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">{esc(e_txt)}</text>
      <rect x="126" y="79" width="204" height="6" rx="3" fill="#FFFFFF" fill-opacity="0.12"/>
      <rect x="126" y="79" width="{e_w}" height="6" rx="3" fill="#FFFFFF">
        <animate attributeName="width" from="0" to="{e_w}" dur="1.1s" fill="freeze"/>
      </rect>

      <text x="126" y="108" font-family="'Segoe UI', sans-serif" font-size="11.5" font-weight="700" fill="#BAE6FD">Medium</text>
      <text x="330" y="108" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">{esc(m_txt)}</text>
      <rect x="126" y="115" width="204" height="6" rx="3" fill="#FFFFFF" fill-opacity="0.12"/>
      <rect x="126" y="115" width="{m_w}" height="6" rx="3" fill="#38BDF8">
        <animate attributeName="width" from="0" to="{m_w}" dur="1.3s" fill="freeze"/>
      </rect>

      <text x="126" y="144" font-family="'Segoe UI', sans-serif" font-size="11.5" font-weight="700" fill="#93C5FD">Hard</text>
      <text x="330" y="144" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">{esc(h_txt)}</text>
      <rect x="126" y="151" width="204" height="6" rx="3" fill="#FFFFFF" fill-opacity="0.12"/>
      <rect x="126" y="151" width="{h_w}" height="6" rx="3" fill="#2563EB">
        <animate attributeName="width" from="0" to="{h_w}" dur="1.5s" fill="freeze"/>
      </rect>
    </g>

    <!-- Panel 3: CodeChef -->
    <g transform="translate(804, 66)">
      <rect width="352" height="184" rx="16" fill="#041026" fill-opacity="0.65" stroke="#60A5FA" stroke-opacity="0.45"/>
      <text x="22" y="30" font-family="'Segoe UI', sans-serif" font-size="15" font-weight="800" fill="#FFFFFF">CodeChef</text>
      <text x="330" y="30" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#93C5FD">@damodaran_2007</text>

      <text x="22" y="76" font-family="'Segoe UI', sans-serif" font-size="34" font-weight="800" fill="#FFFFFF">{esc(cc_solved)}</text>
      <text x="22" y="96" font-family="'Segoe UI', sans-serif" font-size="12" fill="#BAE6FD">Total Problems Solved</text>

      <text x="22" y="126" font-family="'Fira Code', monospace" font-size="11.5" fill="#E0F2FE">Rating: {esc(cc_rating)} ({esc(cc_peak)})</text>
      <text x="22" y="145" font-family="'Fira Code', monospace" font-size="11.5" fill="#93C5FD">Competitive Programming</text>

      <rect x="22" y="160" width="308" height="6" rx="3" fill="#FFFFFF" fill-opacity="0.12"/>
      <rect x="22" y="160" width="{cc_bar_w}" height="6" rx="3" fill="url(#barBlue)">
        <animate attributeName="width" from="0" to="{cc_bar_w}" dur="1.4s" fill="freeze"/>
      </rect>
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
    tz_name: str = "Asia/Kolkata",
) -> None:
    """Render hybrid SD Daily Momentum SVG in White & Blue."""
    ist_now = get_local_now(tz_name).strftime("%Y-%m-%d %H:%M IST")

    gh_verified = cal.get("status") == "verified"
    streak_txt = f"{cal['current_streak']}d current / {cal['longest_streak']}d longest" if gh_verified else "Unavailable"
    contrib_txt = f"{cal['total_contributions']} contributions (12m)" if gh_verified else "Unavailable"

    act_ok = act.get("status") == "verified"
    cal_7d = sum(int(d.get("count", 0)) for d in cal.get("days", [])[-7:]) if gh_verified else None
    if gh_verified and act_ok and (act.get("events_7d") or 0) > 0:
        events_txt = f"{cal_7d} contributions · {act['events_7d']} recent public events ({act['observed_commits_7d']} observed commits)"
    elif gh_verified:
        events_txt = f"{cal_7d} calendar contributions (7d) · {act['events_7d'] if act_ok else '?'} recent public events"
    elif act_ok:
        events_txt = f"{act['events_7d']} recent public events · {act['observed_commits_7d']} observed commits"
    else:
        events_txt = "Recent public activity unavailable"

    last_ev_txt = act.get("last_event_ist", "Unavailable")
    repos = act.get("recent_repos", [])
    repo_lines = [
        f"• {truncate(r['name'], 26)} ({r['language']} · {r['pushed_at']})"
        for r in repos[:3]
    ]
    while len(repo_lines) < 3:
        repo_lines.append("• —" if act_ok else "• Repository feed unavailable")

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

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 365" width="1200" height="365" fill="none" role="img" aria-label="SD Daily Momentum — Verified GitHub Activity and Self-Reported Progress">
  <defs>
    <linearGradient id="dmBg" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#041026"/>
      <stop offset="50%" stop-color="#0B224D"/>
      <stop offset="100%" stop-color="#081A3D"/>
    </linearGradient>
    <linearGradient id="dmGlass" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.13"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.035"/>
    </linearGradient>
    <linearGradient id="dmRim" x1="0" y1="0" x2="1200" y2="365" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="#FFFFFF" stop-opacity="0.72"/>
      <stop offset="50%" stop-color="#38BDF8" stop-opacity="0.55"/>
      <stop offset="100%" stop-color="#FFFFFF" stop-opacity="0.72"/>
    </linearGradient>
    <clipPath id="dmClip">
      <rect width="1200" height="365" rx="22"/>
    </clipPath>
  </defs>

  <g clip-path="url(#dmClip)">
    <rect width="1200" height="365" fill="url(#dmBg)"/>
    <rect x="20" y="14" width="1160" height="337" rx="20" fill="url(#dmGlass)" stroke="url(#dmRim)" stroke-width="1.4"/>

    <text x="50" y="46" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="800" letter-spacing="2.1" fill="#FFFFFF">SD · DAILY MOMENTUM</text>
    <text x="1150" y="46" text-anchor="end" font-family="'Fira Code', monospace" font-size="11" fill="#BAE6FD">Synced: {esc(ist_now)}</text>

    <!-- Left Panel: Verified GitHub Activity -->
    <rect x="44" y="64" width="540" height="252" rx="16" fill="#041026" fill-opacity="0.65" stroke="#38BDF8" stroke-opacity="0.45"/>
    <rect x="64" y="80" width="188" height="22" rx="11" fill="#2563EB" fill-opacity="0.3" stroke="#93C5FD" stroke-opacity="0.6"/>
    <circle cx="78" cy="91" r="3.5" fill="#38BDF8"/>
    <text x="89" y="95" font-family="'Fira Code', monospace" font-size="10" font-weight="700" fill="#FFFFFF">VERIFIED GITHUB DATA</text>

    <text x="64" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Contribution Streak</text>
    <text x="64" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(streak_txt)}</text>

    <text x="320" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Contribution History (12m)</text>
    <text x="320" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(contrib_txt)}</text>

    <text x="64" y="180" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Recent Public Events · Feed Latest: {esc(last_ev_txt)}</text>
    <text x="64" y="200" font-family="'Segoe UI', sans-serif" font-size="13" font-weight="600" fill="#FFFFFF">{esc(truncate(events_txt, 64))}</text>

    <text x="64" y="232" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Recent Repository Activity</text>
    <text x="64" y="253" font-family="'Fira Code', monospace" font-size="11.5" fill="#E0F2FE">{esc(repo_lines[0])}</text>
    <text x="64" y="273" font-family="'Fira Code', monospace" font-size="11.5" fill="#E0F2FE">{esc(repo_lines[1])}</text>
    <text x="64" y="293" font-family="'Fira Code', monospace" font-size="11.5" fill="#E0F2FE">{esc(repo_lines[2])}</text>

    <!-- Right Panel: Self-Reported Check-In -->
    <rect x="616" y="64" width="540" height="252" rx="16" fill="#041026" fill-opacity="0.65" stroke="#FFFFFF" stroke-opacity="0.42"/>
    <rect x="636" y="80" width="198" height="22" rx="11" fill="#FFFFFF" fill-opacity="0.14" stroke="#FFFFFF" stroke-opacity="0.5"/>
    <circle cx="650" cy="91" r="3.5" fill="#FFFFFF"/>
    <text x="661" y="95" font-family="'Fira Code', monospace" font-size="10" font-weight="700" fill="#FFFFFF">SELF-REPORTED CHECK-IN</text>
    <text x="1136" y="95" text-anchor="end" font-family="'Fira Code', monospace" font-size="10.5" fill="#BAE6FD">Date: {esc(checkin_date)}</text>

    <text x="636" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Problems Solved</text>
    <text x="636" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(prob_str)}</text>

    <text x="880" y="128" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Learning Time</text>
    <text x="880" y="148" font-family="'Segoe UI', sans-serif" font-size="15.5" font-weight="700" fill="#FFFFFF">{esc(time_str)}</text>

    <text x="636" y="180" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Learning Topics</text>
    <text x="636" y="199" font-family="'Segoe UI', sans-serif" font-size="13" fill="#FFFFFF">{esc(truncate(topics, 64))}</text>

    <text x="636" y="228" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#93C5FD">Project Milestone &amp; Creative Work</text>
    <text x="636" y="247" font-family="'Segoe UI', sans-serif" font-size="12.5" fill="#E0F2FE">• {esc(truncate(milestone, 64))}</text>
    <text x="636" y="266" font-family="'Segoe UI', sans-serif" font-size="12.5" fill="#E0F2FE">• {esc(truncate(creative, 64))}</text>

    <text x="636" y="295" font-family="'Segoe UI', sans-serif" font-size="12" font-weight="700" fill="#38BDF8">Next Priority: <tspan fill="#FFFFFF" font-weight="500">{esc(truncate(next_prio, 52))}</tspan></text>

    <text x="600" y="338" text-anchor="middle" font-family="'Fira Code', monospace" font-size="10" fill="#BAE6FD">
      Verified GitHub data (left; public events reflect a recent limited API window) is kept separate from self-reported check-ins (right).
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
    tz_name: str = "Asia/Kolkata",
    lc: dict[str, Any] | None = None,
    cc: dict[str, Any] | None = None,
) -> None:
    """Write data/weekly-review.md preserving historical self-reported entries."""
    ist_now = get_local_now(tz_name).strftime("%Y-%m-%d %H:%M IST")
    entries = progress.get("entries", [])
    recent_entries = list(reversed(entries[-7:]))

    lines: list[str] = [
        "# SD — Weekly Momentum Review",
        "",
        f"_Last generated: {ist_now}_",
        "",
        "## 1. Verified Public Platform Activity",
        "",
    ]
    if cal.get("status") == "verified":
        cal_7d = sum(int(d.get("count", 0)) for d in cal.get("days", [])[-7:])
        freshness = " (stale calendar)" if cal.get("is_stale") else ""
        lines.extend([
            f"- **GitHub Contribution Source:** {cal['source']} (through `{cal.get('latest_date')}`){freshness}",
            f"- **GitHub Current Streak:** {cal['current_streak']} day(s) ({cal['current_range']})",
            f"- **GitHub Longest Streak:** {cal['longest_streak']} day(s) ({cal['longest_range']})",
            f"- **GitHub Last 7 Days Contributions (Calendar):** {cal_7d}",
            f"- **GitHub Total Contributions (12 months):** {cal['total_contributions']} across {cal['active_days']} active days",
        ])
    else:
        lines.append(f"- **GitHub Contribution Calendar:** {cal.get('source', 'Unavailable')}")

    if lc and lc.get("status") == "verified":
        lines.append(
            f"- **LeetCode (`{lc['username']}`):** {lc['total_solved']} solved "
            f"(Easy {lc['easy'][0]}, Medium {lc['medium'][0]}, Hard {lc['hard'][0]} · Rank {lc['rank']})"
        )
    if cc and cc.get("status") == "verified":
        lines.append(
            f"- **CodeChef (`{cc['username']}`):** {cc['problems_solved']} solved · "
            f"Rating {cc['rating']} (Highest {cc['highest_rating']} · {cc['stars']})"
        )

    if act.get("status") == "verified":
        lines.extend([
            f"- **Recent Public Events (GitHub Events API limited window):** {act['events_7d']} events · {act['observed_commits_7d']} observed commits",
            f"- **Latest Event in Public Feed:** {act['last_event_ist']}",
            "",
            "**Recent Repository Activity:**",
        ])
        for r in act.get("recent_repos", []):
            lines.append(f"- `{r['name']}` ({r['language']}, pushed `{r['pushed_at']}`)")
    else:
        lines.append("- **Recent Public Events:** Unavailable")

    lines.extend([
        "",
        "## 2. Self-Reported Daily Check-Ins (Last 7 Logged Entries)",
        "",
        "> Note: The entries below are personally recorded in `data/daily-progress.json` and kept strictly separate from verified platform activity.",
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
    profile = progress.get("profile", {})
    username = profile.get("github_username", "SowmyadamodaranJ")
    tz_name = profile.get("timezone", "Asia/Kolkata")
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")

    cal = fetch_contribution_calendar(username, token=token, tz_name=tz_name)
    act = fetch_public_github_activity(username, token=token, tz_name=tz_name)
    lc = fetch_leetcode_stats(profile.get("leetcode_username", "Sowmya_damodaran"))
    cc = fetch_codechef_stats(profile.get("codechef_username", "damodaran_2007"))

    render_streak_pulse_svg(cal, STREAK_SVG_PATH, tz_name=tz_name)
    render_contribution_arcade_svg(cal, ARCADE_SVG_PATH, tz_name=tz_name)
    render_daily_momentum_svg(cal, act, progress, MOMENTUM_SVG_PATH, tz_name=tz_name)
    render_coding_profiles_svg(cal, lc, cc, CODING_SVG_PATH, tz_name=tz_name)
    render_weekly_review_md(cal, act, progress, WEEKLY_REVIEW_PATH, tz_name=tz_name, lc=lc, cc=cc)

    print(f"Calendar status: {cal['status']} ({cal['source']})")
    if cal["status"] == "verified":
        print(
            f"Current streak: {cal['current_streak']} (stale={cal['is_stale']}) | Longest: {cal['longest_streak']} | Total (12m): {cal['total_contributions']}"
        )
    print(f"LeetCode: {lc['status']} (solved={lc.get('total_solved')}) | CodeChef: {cc['status']} (solved={cc.get('problems_solved')}, rating={cc.get('rating')})")
    print(
        f"Generated: {STREAK_SVG_PATH.relative_to(ROOT)}, {ARCADE_SVG_PATH.relative_to(ROOT)}, {MOMENTUM_SVG_PATH.relative_to(ROOT)}, {CODING_SVG_PATH.relative_to(ROOT)}, {WEEKLY_REVIEW_PATH.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
