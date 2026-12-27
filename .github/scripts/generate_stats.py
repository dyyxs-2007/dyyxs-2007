#!/usr/bin/env python3
"""Generate custom dual-theme Bento GitHub stats SVGs matching the profile design system."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "dyyxs-2007")
TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
OUT_DIR = Path(os.environ.get("OUT_DIR", "dist"))
HIDDEN_LANGS = {"ruby"}

LANG_COLORS_DARK = {
    "Objective-C": "#E092B8",
    "Objective-C++": "#C59BE0",
    "Swift": "#E69E7A",
    "TypeScript": "#7FB08C",
    "C++": "#8BAEE0",
    "C": "#9AA5B4",
    "HTML": "#D9A679",
    "Python": "#78B8B0",
    "JavaScript": "#DFC07A",
    "Shell": "#84B596",
    "Dockerfile": "#6FA0C7",
}

LANG_COLORS_LIGHT = {
    "Objective-C": "#B45684",
    "Objective-C++": "#8756A6",
    "Swift": "#C46D42",
    "TypeScript": "#3D7050",
    "C++": "#4B74B2",
    "C": "#6B7280",
    "HTML": "#B57642",
    "Python": "#3B827A",
    "JavaScript": "#A88832",
    "Shell": "#487E5B",
    "Dockerfile": "#43759B",
}


def api_request(url: str, data: dict | None = None) -> dict | list:
    headers = {
        "User-Agent": "dyyxs-2007-profile-stats",
        "Accept": "application/vnd.github+json",
    }
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    payload = json.dumps(data).encode("utf-8") if data is not None else None
    if payload is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=payload, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_graphql_contributions(username: str) -> int | None:
    if not TOKEN:
        return None
    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
          }
        }
      }
    }
    """
    try:
        res = api_request(
            "https://api.github.com/graphql",
            {"query": query, "variables": {"login": username}},
        )
        return (
            res.get("data", {})
            .get("user", {})
            .get("contributionsCollection", {})
            .get("contributionCalendar", {})
            .get("totalContributions")
        )
    except Exception:
        return None


def fetch_profile_stats(username: str) -> dict:
    user = api_request(f"https://api.github.com/users/{username}")
    repos = api_request(
        f"https://api.github.com/users/{username}/repos?per_page=100&type=owner"
    )

    total_stars = 0
    total_forks = 0
    lang_bytes: dict[str, int] = {}

    for repo in repos:
        if repo.get("fork"):
            continue
        total_stars += int(repo.get("stargazers_count", 0))
        total_forks += int(repo.get("forks_count", 0))
        langs_url = repo.get("languages_url")
        if langs_url:
            try:
                repo_langs = api_request(langs_url)
                for lang, size in repo_langs.items():
                    if lang.lower() in HIDDEN_LANGS:
                        continue
                    lang_bytes[lang] = lang_bytes.get(lang, 0) + int(size)
            except Exception:
                pass

    total_bytes = sum(lang_bytes.values()) or 1
    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)
    top_langs = [
        {"name": name, "pct": (size / total_bytes) * 100.0}
        for name, size in sorted_langs[:5]
    ]

    contributions = fetch_graphql_contributions(username)
    if contributions is None:
        # Fallback when running locally without GITHUB_TOKEN: count recent commits via search API
        try:
            search = api_request(
                f"https://api.github.com/search/commits?q=author:{username}"
            )
            contributions = int(search.get("total_count", 0))
        except Exception:
            contributions = 0

    return {
        "stars": total_stars,
        "contributions": contributions,
        "public_repos": int(user.get("public_repos", len(repos))),
        "followers": int(user.get("followers", 0)),
        "top_langs": top_langs,
    }


def esc(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def render_svg(stats: dict, theme: str) -> str:
    is_dark = theme == "dark"
    p = (
        {
            "card_bg": "#12161E",
            "card_border": "#252C38",
            "pill_bg": "#181F2A",
            "pill_border": "#283140",
            "title": "#E092B8",
            "accent_sage": "#7FB08C",
            "accent_amber": "#D9A679",
            "text_primary": "#EEF2F7",
            "text_secondary": "#94A0AD",
            "text_muted": "#6E7885",
            "track_bg": "#1D2430",
            "divider": "#202733",
            "lang_colors": LANG_COLORS_DARK,
            "fallback_color": "#8B949E",
        }
        if is_dark
        else {
            "card_bg": "#FAF8F4",
            "card_border": "#E5E0D7",
            "pill_bg": "#FFFFFF",
            "pill_border": "#E4DFD6",
            "title": "#B45684",
            "accent_sage": "#3D7050",
            "accent_amber": "#B57642",
            "text_primary": "#1A2029",
            "text_secondary": "#57606A",
            "text_muted": "#8C8A84",
            "track_bg": "#EAE5DC",
            "divider": "#EBE6DD",
            "lang_colors": LANG_COLORS_LIGHT,
            "fallback_color": "#6E7781",
        }
    )

    # Left card metrics (4 clean rows)
    rows = [
        ("Total Stars Earned", str(stats["stars"]), "star", p["title"]),
        ("Contributions (1Y)", str(stats["contributions"]), "commit", p["accent_sage"]),
        ("Public Repositories", str(stats["public_repos"]), "repo", p["accent_amber"]),
        ("Followers", str(stats["followers"]), "users", p["accent_sage"]),
    ]

    icon_paths = {
        "star": '<path d="M8 1.5l1.85 3.75 4.15.6-3 2.92.71 4.13L8 10.95 4.29 12.9l.71-4.13-3-2.92 4.15-.6L8 1.5z" stroke="{c}" stroke-width="1.3" stroke-linejoin="round" fill="none"/>',
        "commit": '<circle cx="8" cy="8" r="2.7" stroke="{c}" stroke-width="1.35" fill="none"/><path d="M1.5 8h3.8M10.7 8h3.8" stroke="{c}" stroke-width="1.35" stroke-linecap="round"/>',
        "repo": '<path d="M3 2.5A1.5 1.5 0 0 1 4.5 1h8A1.5 1.5 0 0 1 14 2.5v11a.5.5 0 0 1-.8.4L10.5 12H4.5A1.5 1.5 0 0 1 3 10.5v-8z" stroke="{c}" stroke-width="1.3" stroke-linejoin="round" fill="none"/><path d="M6 5h5M6 8h3.5" stroke="{c}" stroke-width="1.2" stroke-linecap="round"/>',
        "users": '<circle cx="6.2" cy="5.2" r="2.3" stroke="{c}" stroke-width="1.3" fill="none"/><path d="M2 13.2c.4-2.3 2.1-3.6 4.2-3.6s3.8 1.3 4.2 3.6" stroke="{c}" stroke-width="1.3" stroke-linecap="round" fill="none"/><circle cx="11.5" cy="5.8" r="1.7" stroke="{c}" stroke-width="1.2" fill="none"/><path d="M11.6 9.8c1.4.2 2.4 1.2 2.7 2.8" stroke="{c}" stroke-width="1.2" stroke-linecap="round" fill="none"/>',
    }

    rows_svg = []
    for idx, (label, val, icon_key, color) in enumerate(rows):
        y = 66 + idx * 29
        icon_markup = icon_paths[icon_key].format(c=color)
        divider_line = (
            f'<line x1="24" y1="{y + 18}" x2="388" y2="{y + 18}" stroke="{p["divider"]}" stroke-width="1"/>'
            if idx < len(rows) - 1
            else ""
        )
        rows_svg.append(
            f"""
    <g transform="translate(24 {y - 4})">{icon_markup}</g>
    <text x="50" y="{y + 8}" class="label">{esc(label)}</text>
    <text x="388" y="{y + 8}" text-anchor="end" class="value">{esc(val)}</text>
    {divider_line}"""
        )

    # Right card stacked bar + legend
    top_langs = stats["top_langs"]
    primary_lang = top_langs[0]["name"] if top_langs else "Code"
    bar_x = 452
    bar_y = 62
    bar_w = 364
    bar_h = 9
    bar_segments = []
    cursor_x = float(bar_x)
    total_shown_pct = sum(item["pct"] for item in top_langs) or 100.0

    for idx, item in enumerate(top_langs):
        seg_w = (item["pct"] / total_shown_pct) * bar_w
        if idx == len(top_langs) - 1:
            seg_w = max(0.0, (bar_x + bar_w) - cursor_x)
        color = p["lang_colors"].get(item["name"], p["fallback_color"])
        # Ensure tiny languages remain visible as a subtle sliver
        draw_w = max(seg_w, 3.0) if seg_w > 0 else 0
        bar_segments.append(
            f'<rect x="{cursor_x:.2f}" y="{bar_y}" width="{draw_w:.2f}" height="{bar_h}" fill="{color}"/>'
        )
        cursor_x += seg_w

    legend_svg = []
    for idx, item in enumerate(top_langs):
        col = idx % 2
        row = idx // 2
        lx = 452 + col * 188
        ly = 98 + row * 28
        color = p["lang_colors"].get(item["name"], p["fallback_color"])
        legend_svg.append(
            f"""
    <circle cx="{lx + 5}" cy="{ly - 4}" r="4" fill="{color}"/>
    <text x="{lx + 16}" y="{ly}" class="lang-name">{esc(item["name"])}</text>
    <text x="{lx + 174}" y="{ly}" text-anchor="end" class="lang-pct">{item["pct"]:.1f}%</text>"""
        )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 192" width="840" height="192" fill="none" role="img" aria-label="GitHub Overview and Language Footprint">
  <defs>
    <clipPath id="bar-clip-{theme}">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4.5"/>
    </clipPath>
  </defs>

  <style>
    .card-title {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "PingFang SC", sans-serif;
      font-size: 14.5px;
      font-weight: 600;
      fill: {p["title"]};
      letter-spacing: 0.3px;
    }}
    .badge-text {{
      font-family: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, monospace;
      font-size: 9.5px;
      font-weight: 500;
      fill: {p["text_muted"]};
      letter-spacing: 0.7px;
    }}
    .label {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "PingFang SC", sans-serif;
      font-size: 12.5px;
      font-weight: 400;
      fill: {p["text_secondary"]};
    }}
    .value {{
      font-family: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, monospace;
      font-size: 13px;
      font-weight: 600;
      fill: {p["text_primary"]};
      font-variant-numeric: tabular-nums;
    }}
    .lang-name {{
      font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", sans-serif;
      font-size: 12.5px;
      font-weight: 500;
      fill: {p["text_primary"]};
    }}
    .lang-pct {{
      font-family: "SF Mono", "JetBrains Mono", ui-monospace, Menlo, monospace;
      font-size: 11.5px;
      font-weight: 500;
      fill: {p["text_secondary"]};
      font-variant-numeric: tabular-nums;
    }}
  </style>

  <!-- Left Bento Card: GitHub Overview -->
  <rect x="0.5" y="0.5" width="411" height="191" rx="16" fill="{p["card_bg"]}" stroke="{p["card_border"]}" stroke-width="1"/>
  <text x="24" y="34" class="card-title">GitHub Overview</text>
  <rect x="296" y="18" width="92" height="22" rx="11" fill="{p["pill_bg"]}" stroke="{p["pill_border"]}" stroke-width="1"/>
  <circle cx="309" cy="29" r="2.6" fill="{p["accent_sage"]}"/>
  <text x="319" y="32.4" class="badge-text">AUTO-SYNC</text>
  {"".join(rows_svg)}

  <!-- Right Bento Card: Language Footprint -->
  <rect x="428.5" y="0.5" width="411" height="191" rx="16" fill="{p["card_bg"]}" stroke="{p["card_border"]}" stroke-width="1"/>
  <text x="452" y="34" class="card-title">Language Footprint</text>
  <rect x="694" y="18" width="122" height="22" rx="11" fill="{p["pill_bg"]}" stroke="{p["pill_border"]}" stroke-width="1"/>
  <text x="755" y="32.4" text-anchor="middle" class="badge-text">{esc(primary_lang)}</text>

  <!-- Stacked progress bar -->
  <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4.5" fill="{p["track_bg"]}"/>
  <g clip-path="url(#bar-clip-{theme})">
    {"".join(bar_segments)}
  </g>

  <!-- Language legend grid -->
  {"".join(legend_svg)}
</svg>
"""


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    stats = fetch_profile_stats(USERNAME)
    print(f"Fetched stats for {USERNAME}: {json.dumps(stats, ensure_ascii=False)}")

    (OUT_DIR / "stats-dark.svg").write_text(
        render_svg(stats, "dark"), encoding="utf-8"
    )
    (OUT_DIR / "stats-light.svg").write_text(
        render_svg(stats, "light"), encoding="utf-8"
    )
    print(f"Wrote {OUT_DIR / 'stats-dark.svg'} and {OUT_DIR / 'stats-light.svg'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
