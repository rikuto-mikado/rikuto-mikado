#!/usr/bin/env python3
"""Generate a unified dark-theme GitHub Stats & Top Languages SVG.

Uses only the Python standard library so it runs reliably in GitHub Actions
with zero third-party dependencies.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.request
from xml.sax.saxutils import escape

GRAPHQL_ENDPOINT = "https://api.github.com/graphql"

USER_OVERVIEW_QUERY = """
query($login: String!) {
  user(login: $login) {
    createdAt
    pullRequests(states: [OPEN, CLOSED, MERGED]) {
      totalCount
    }
    issues {
      totalCount
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
      pageInfo {
        hasNextPage
        endCursor
      }
    }
  }
}
"""

REPOS_PAGE_QUERY = """
query($login: String!, $cursor: String!) {
  user(login: $login) {
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, after: $cursor) {
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
      pageInfo {
        hasNextPage
        endCursor
      }
    }
  }
}
"""

YEAR_CONTRIBUTIONS_QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def graphql_request(query: str, variables: dict, token: str) -> dict:
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        GRAPHQL_ENDPOINT,
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "rikuto-mikado-profile-stats",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        raise RuntimeError(f"GitHub GraphQL HTTP {exc.code}: {detail}") from exc

    if "errors" in body:
        raise RuntimeError(f"GitHub GraphQL errors: {body['errors']}")
    return body["data"]


def fetch_github_stats(username: str, token: str) -> dict:
    overview = graphql_request(USER_OVERVIEW_QUERY, {"login": username}, token)["user"]
    if not overview:
        raise RuntimeError(f"GitHub user '{username}' not found")

    created_year = int(overview["createdAt"][:4])
    now_utc = dt.datetime.now(dt.timezone.utc)
    current_year = now_utc.year

    # Aggregate repositories, stars, and language bytes
    repos_conn = overview["repositories"]
    repo_count = repos_conn["totalCount"]
    all_nodes = list(repos_conn["nodes"])

    while repos_conn["pageInfo"]["hasNextPage"]:
        cursor = repos_conn["pageInfo"]["endCursor"]
        page = graphql_request(
            REPOS_PAGE_QUERY, {"login": username, "cursor": cursor}, token
        )
        repos_conn = page["user"]["repositories"]
        all_nodes.extend(repos_conn["nodes"])

    total_stars = 0
    lang_bytes: dict[str, int] = {}
    lang_colors: dict[str, str] = {}

    for repo in all_nodes:
        if not repo:
            continue
        total_stars += repo.get("stargazerCount", 0)
        edges = (repo.get("languages") or {}).get("edges") or []
        for edge in edges:
            size = edge.get("size", 0)
            node = edge.get("node") or {}
            name = node.get("name")
            if not name or size <= 0:
                continue
            lang_bytes[name] = lang_bytes.get(name, 0) + size
            if node.get("color"):
                lang_colors[name] = node["color"]

    # Fetch year-by-year contributions for accurate totals & streaks
    total_commits = 0
    daily_counts: dict[str, int] = {}

    for year in range(created_year, current_year + 1):
        start = f"{year}-01-01T00:00:00Z"
        end = (
            now_utc.strftime("%Y-%m-%dT%H:%M:%SZ")
            if year == current_year
            else f"{year}-12-31T23:59:59Z"
        )
        data = graphql_request(
            YEAR_CONTRIBUTIONS_QUERY,
            {"login": username, "from": start, "to": end},
            token,
        )
        cc = data["user"]["contributionsCollection"]
        total_commits += cc.get("totalCommitContributions", 0) + cc.get(
            "restrictedContributionsCount", 0
        )
        for week in cc["contributionCalendar"]["weeks"]:
            for day in week["contributionDays"]:
                date_str = day["date"]
                count = day["contributionCount"]
                daily_counts[date_str] = max(daily_counts.get(date_str, 0), count)

    total_contributions = sum(daily_counts.values())
    current_streak, longest_streak = compute_streaks(daily_counts, now_utc.date())

    sorted_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:8]
    top_total = sum(size for _, size in sorted_langs) or 1
    languages = [
        {
            "name": name,
            "pct": (size / top_total) * 100.0,
            "color": lang_colors.get(name, "#8B949E"),
        }
        for name, size in sorted_langs
    ]

    return {
        "username": username,
        "updated": now_utc.strftime("%Y-%m-%d"),
        "commits": total_commits,
        "stars": total_stars,
        "prs": overview["pullRequests"]["totalCount"],
        "issues": overview["issues"]["totalCount"],
        "repos": repo_count,
        "total_contributions": total_contributions,
        "current_streak": current_streak,
        "longest_streak": longest_streak,
        "languages": languages,
    }


def compute_streaks(daily_counts: dict[str, int], today: dt.date) -> tuple[int, int]:
    if not daily_counts:
        return 0, 0

    active_dates = sorted(
        dt.date.fromisoformat(d) for d, c in daily_counts.items() if c > 0
    )
    if not active_dates:
        return 0, 0

    # Longest streak
    longest = 1
    run = 1
    for i in range(1, len(active_dates)):
        if (active_dates[i] - active_dates[i - 1]).days == 1:
            run += 1
            if run > longest:
                longest = run
        else:
            run = 1

    # Current streak (grace period if today has 0 but yesterday had > 0)
    active_set = set(active_dates)
    cursor = today if today in active_set else today - dt.timedelta(days=1)
    current = 0
    while cursor in active_set:
        current += 1
        cursor -= dt.timedelta(days=1)

    return current, longest


def fmt_num(n: int) -> str:
    return f"{n:,}"


def truncate(text: str, max_len: int = 14) -> str:
    return text if len(text) <= max_len else text[: max_len - 1] + "…"


def render_svg(stats: dict) -> str:
    w = 900
    h = 264
    card_w = 441
    right_x = 459

    # Left card metrics (2x2 grid)
    metrics = [
        ("TOTAL COMMITS", fmt_num(stats["commits"]), "#58A6FF"),
        ("PUBLIC REPOS", fmt_num(stats["repos"]), "#E6EDF3"),
        ("PULL REQUESTS", fmt_num(stats["prs"]), "#E6EDF3"),
        ("STARS EARNED", fmt_num(stats["stars"]), "#E3B341"),
    ]

    metric_cells = []
    for idx, (label, val, color) in enumerate(metrics):
        col = idx % 2
        row = idx // 2
        x = 24 + col * 204
        y = 54 + row * 56
        metric_cells.append(
            f'    <g transform="translate({x},{y})">\n'
            f'      <rect width="189" height="46" rx="8" fill="#0D1117" stroke="#21262D"/>\n'
            f'      <text class="mono" x="12" y="18" font-size="9.5" letter-spacing="1.4" fill="#6E7681">{escape(label)}</text>\n'
            f'      <text class="mono" x="12" y="37" font-size="16" font-weight="600" fill="{color}">{escape(val)}</text>\n'
            f'    </g>'
        )

    # Streak footer on left card (3 columns)
    streak_items = [
        ("CURRENT STREAK", f'{stats["current_streak"]}d', "#58A6FF"),
        ("LONGEST STREAK", f'{stats["longest_streak"]}d', "#E6EDF3"),
        ("CONTRIBUTIONS", fmt_num(stats["total_contributions"]), "#3FB950"),
    ]
    streak_cells = []
    for idx, (label, val, color) in enumerate(streak_items):
        x = 24 + idx * 134
        streak_cells.append(
            f'    <g transform="translate({x},184)">\n'
            f'      <text class="mono" x="0" y="12" font-size="9.5" letter-spacing="1.2" fill="#6E7681">{escape(label)}</text>\n'
            f'      <text class="sans" x="0" y="38" font-size="22" font-weight="700" fill="{color}">{escape(val)}</text>\n'
            f'    </g>'
        )

    # Right card: Top Languages stacked bar + 2x4 legend
    bar_w = 393
    bar_segments = []
    legend_items = []
    langs = stats["languages"]

    if langs:
        cursor_x = 0.0
        for idx, lang in enumerate(langs):
            seg_w = (bar_w - cursor_x) if idx == len(langs) - 1 else (lang["pct"] / 100.0) * bar_w
            seg_w = max(seg_w, 2.0) if lang["pct"] > 0 else 0.0
            bar_segments.append(
                f'      <rect x="{cursor_x:.2f}" y="0" width="{seg_w:.2f}" height="10" fill="{escape(lang["color"])}"/>'
            )
            cursor_x += seg_w

            col = idx % 2
            row = idx // 2
            lx = 24 + col * 204
            ly = 96 + row * 36
            name_str = escape(truncate(lang["name"]))
            pct_str = f'{lang["pct"]:.1f}%'
            legend_items.append(
                f'    <g transform="translate({lx},{ly})">\n'
                f'      <circle cx="5" cy="11" r="4.5" fill="{escape(lang["color"])}"/>\n'
                f'      <text class="sans" x="18" y="15" font-size="13" font-weight="500" fill="#E6EDF3">{name_str}</text>\n'
                f'      <text class="mono" x="189" y="15" text-anchor="end" font-size="12" fill="#8B949E">{pct_str}</text>\n'
                f'    </g>'
            )
    else:
        bar_segments.append(
            f'      <rect x="0" y="0" width="{bar_w}" height="10" fill="#21262D"/>'
        )
        legend_items.append(
            '    <text class="mono" x="24" y="120" font-size="12" fill="#6E7681">No language data available yet</text>'
        )

    aria_label = (
        f'GitHub Stats for {stats["username"]}: '
        f'{stats["commits"]} commits, {stats["repos"]} repositories, '
        f'{stats["current_streak"]} day current streak, {stats["longest_streak"]} day longest streak.'
    )

    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria_label)}">
  <defs>
    <linearGradient id="edge" x1="0" x2="1" y1="0" y2="0">
      <stop offset="0" stop-color="#58A6FF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#58A6FF" stop-opacity="0.7"/>
      <stop offset="1" stop-color="#58A6FF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="bg" x1="0" x2="0" y1="0" y2="1">
      <stop offset="0" stop-color="#161B22"/>
      <stop offset="1" stop-color="#0D1117"/>
    </linearGradient>
    <clipPath id="langBarClip">
      <rect x="0" y="0" width="{bar_w}" height="10" rx="5"/>
    </clipPath>
    <style>
      .mono {{ font-family: ui-monospace, SFMono-Regular, "SF Mono", Menlo, Consolas, "Liberation Mono", monospace; }}
      .sans {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif; }}
    </style>
  </defs>

  <!-- Left Card: GitHub Activity & Streak -->
  <g transform="translate(0,0)">
    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="12" fill="url(#bg)" stroke="#30363D"/>
    <rect x="76" y="0" width="288" height="1" fill="url(#edge)"/>
    <text class="mono" x="24" y="34" font-size="11" letter-spacing="2" fill="#6E7681">GITHUB ACTIVITY</text>
    <text class="mono" x="417" y="34" text-anchor="end" font-size="10" letter-spacing="0.8" fill="#484F58">UPDATED {escape(stats["updated"])}</text>
{chr(10).join(metric_cells)}
    <line x1="24" y1="168" x2="417" y2="168" stroke="#21262D" stroke-width="1"/>
{chr(10).join(streak_cells)}
  </g>

  <!-- Right Card: Top Languages -->
  <g transform="translate({right_x},0)">
    <rect x="0.5" y="0.5" width="{card_w - 1}" height="{h - 1}" rx="12" fill="url(#bg)" stroke="#30363D"/>
    <rect x="76" y="0" width="288" height="1" fill="url(#edge)"/>
    <text class="mono" x="24" y="34" font-size="11" letter-spacing="2" fill="#6E7681">TOP LANGUAGES</text>
    <text class="mono" x="417" y="34" text-anchor="end" font-size="10" letter-spacing="0.8" fill="#484F58">{stats["repos"]} REPOS</text>
    <g transform="translate(24,58)" clip-path="url(#langBarClip)">
{chr(10).join(bar_segments)}
    </g>
{chr(10).join(legend_items)}
  </g>
</svg>
"""


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    username = os.environ.get("GITHUB_USERNAME", "rikuto-mikado").strip()
    output_path = os.environ.get("OUTPUT_PATH", "assets/stats.svg").strip()

    if not token:
        print("Error: GITHUB_TOKEN environment variable is required.", file=sys.stderr)
        return 1

    stats = fetch_github_stats(username, token)
    svg = render_svg(stats)

    out_dir = os.path.dirname(output_path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(svg)

    print(
        f"Generated {output_path} for {username} "
        f"(commits={stats['commits']}, repos={stats['repos']}, "
        f"streak={stats['current_streak']}d/{stats['longest_streak']}d, "
        f"langs={len(stats['languages'])})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
