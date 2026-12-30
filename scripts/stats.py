#!/usr/bin/env python3
"""Draws the activity card from the GitHub GraphQL API. Standard library only.

Runs inside GitHub Actions (see .github/workflows/profile.yml), so the profile
does not depend on a third-party stats server staying online.

    GH_LOGIN=... GITHUB_TOKEN=... python3 scripts/stats.py dist/stats.svg
"""
import datetime
import json
import os
import sys
import urllib.request
from pathlib import Path
from xml.sax.saxutils import escape

GLYPHS = json.loads((Path(__file__).resolve().parent / "glyphs.json").read_text(encoding="utf-8"))

NIGHT, DUSK, LILAC, MUTED = "#14102B", "#2A2358", "#9D8CFF", "#8E86C4"
BEAN, SPROUT, PAPER, CHEEK = "#E8A25C", "#7CE38B", "#F2EFFF", "#FF8FA3"
BAR_COLORS = [LILAC, BEAN, SPROUT, CHEEK, "#FFE9B8"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar { totalContributions weeks { contributionDays { date contributionCount } } }
    }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC) {
      totalCount
      nodes { languages(first: 8, orderBy: {field: SIZE, direction: DESC}) { edges { size node { name } } } }
    }
  }
}
"""


def fetch(login, token):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors") or not (payload.get("data") or {}).get("user"):
        raise SystemExit(f"GitHub API error: {payload.get('errors') or 'user not found'}")
    return payload["data"]["user"]


def streaks(counts):
    """(current, longest) from a list of daily counts, oldest first."""
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    # a day that is not over yet does not break the current streak
    days = counts[:-1] if counts and counts[-1] == 0 else counts
    current = 0
    for count in reversed(days):
        if not count:
            break
        current += 1
    return current, longest


def summarize(user):
    calendar = user["contributionsCollection"]["contributionCalendar"]
    days = sorted((d for w in calendar["weeks"] for d in w["contributionDays"]), key=lambda d: d["date"])
    current, longest = streaks([d["contributionCount"] for d in days])
    sizes = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            name = edge["node"]["name"]
            sizes[name] = sizes.get(name, 0) + edge["size"]
    total = sum(sizes.values())
    top = sorted(sizes.items(), key=lambda item: -item[1])[:5]
    return {
        "contributions": calendar["totalContributions"],
        "current": current,
        "longest": longest,
        "repos": user["repositories"]["totalCount"],
        "languages": [(name, size / total) for name, size in top] if total else [],
    }


def width(text, size, font="mono"):
    table = GLYPHS[font]
    return sum(table.get(ch, table["?"])[0] for ch in text) * size / 1000


def draw(text, x, y, size, fill, font="mono", anchor="start"):
    if anchor == "middle":
        x -= width(text, size, font) / 2
    elif anchor == "end":
        x -= width(text, size, font)
    paths, pen = [], 0
    for ch in text:
        advance, data = GLYPHS[font].get(ch, GLYPHS[font]["?"])
        if data:
            paths.append(f'<path transform="translate({pen})" d="{data}"/>')
        pen += advance
    return f'<g fill="{fill}" transform="translate({x:.1f},{y}) scale({size / 1000:g})">{"".join(paths)}</g>'


def rect(x, y, w, h, fill, extra=""):
    return f'<rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" fill="{fill}" {extra}/>'


def render(data, today=None):
    today = today or datetime.date.today().isoformat()
    width_total, height = 880, 280
    parts = [draw("the last 12 months", 24, 46, 42, PAPER, "big"),
             draw("updated " + today, width_total - 24, 42, 25, MUTED, anchor="end")]
    numbers = [("contributions", data["contributions"], LILAC), ("day streak", data["current"], BEAN),
               ("best streak", data["longest"], SPROUT), ("public repos", data["repos"], CHEEK)]
    for i, (label, value, color) in enumerate(numbers):
        centre = 24 + 208 * i + 104
        parts.append(draw(f"{value:,}", centre, 132, 82, color, "big", "middle"))
        parts.append(draw(label, centre, 166, 29, PAPER, anchor="middle"))
    languages = data["languages"]
    if not languages:
        parts.append(draw("no public code yet. the bugs are still warming up.", 440, 232, 30, MUTED, anchor="middle"))
    else:
        shown = sum(share for _, share in languages)
        x = 24.0
        for i, (_, share) in enumerate(languages):
            span = 832 * share / shown
            parts.append(rect(x, 194, span, 18, BAR_COLORS[i]))
            x += span
        x, y = 24.0, 250
        for i, (name, share) in enumerate(languages):
            label = f"{name} {share * 100:.0f}%"
            needed = 22 + width(label, 29)
            if x + needed > 856:
                # long names: continue the legend on a new line instead of shrinking the text
                x, y = 24.0, y + 36
            parts.append(rect(x, y - 14, 14, 14, BAR_COLORS[i]))
            parts.append(draw(label, x + 22, y, 29, PAPER))
            x += needed + 22
        height = y + 30
    parts[:0] = [rect(4, 0, width_total - 8, height, NIGHT), rect(0, 4, width_total, height - 8, NIGHT)]
    title = escape(f"{data['contributions']} contributions in the last 12 months, "
                   f"{data['current']} day streak, {data['repos']} public repositories")
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width_total} {height}" width="{width_total}" '
            f'height="{height}" role="img"><title>{title}</title>{"".join(parts)}</svg>')


def main():
    out = Path(sys.argv[1])
    user = fetch(os.environ["GH_LOGIN"], os.environ["GITHUB_TOKEN"])
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(summarize(user)), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
