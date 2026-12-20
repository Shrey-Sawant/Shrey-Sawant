#!/usr/bin/env python3
"""Generate monochrome pixel-art stats SVGs for a GitHub profile README.

Outputs (written to ./profile/):
  telemetry.svg  - language mass (bytes by language, own non-fork repos) + flight log (repos, contributions, streaks)
  star-map.svg   - the last year of contributions as a star field (a few bright cells twinkle via SMIL)

Usage:
  GH_TOKEN=... GH_USER=... python scripts/telemetry.py     # live data (GitHub GraphQL)
  python scripts/telemetry.py --placeholder                # empty "awaiting first scan" cards
  python scripts/telemetry.py --mock                       # random demo data (for previews)

Only the standard library is used. Text is drawn as vector pixels from a built-in 3x5 font,
so the SVGs need no web fonts and render identically as GitHub <img> embeds.
"""
import datetime as dt
import json
import os
import random
import sys
import urllib.request

OUT_DIR = os.environ.get("OUT_DIR", "profile")

FONT = {
    "A": "111,101,111,101,101", "B": "110,101,110,101,110", "C": "111,100,100,100,111",
    "D": "110,101,101,101,110", "E": "111,100,110,100,111", "F": "111,100,110,100,100",
    "G": "111,100,101,101,111", "H": "101,101,111,101,101", "I": "111,010,010,010,111",
    "J": "001,001,001,101,111", "K": "101,101,110,101,101", "L": "100,100,100,100,111",
    "M": "101,111,111,101,101", "N": "111,101,101,101,101", "O": "111,101,101,101,111",
    "P": "111,101,111,100,100", "Q": "111,101,101,111,001", "R": "111,101,110,101,101",
    "S": "111,100,111,001,111", "T": "111,010,010,010,010", "U": "101,101,101,101,111",
    "V": "101,101,101,101,010", "W": "101,101,111,111,101", "X": "101,101,010,101,101",
    "Y": "101,101,010,010,010", "Z": "111,001,010,100,111",
    "0": "111,101,101,101,111", "1": "010,110,010,010,111", "2": "111,001,111,100,111",
    "3": "111,001,111,001,111", "4": "101,101,111,001,001", "5": "111,100,111,001,111",
    "6": "111,100,111,101,111", "7": "111,001,001,010,010", "8": "111,101,111,101,111",
    "9": "111,101,111,001,111",
    ".": "000,000,000,000,010", "%": "101,001,010,100,101", "/": "001,001,010,100,100",
    "-": "000,000,111,000,000", ":": "000,010,000,010,000", "+": "000,010,111,010,000",
    "#": "010,111,010,111,010", " ": "000,000,000,000,000", "_": "000,000,000,000,111",
}

BG, LINE, DIM, MID, HI = "#000000", "#262626", "#7d7d7d", "#b8b8b8", "#f2f2f2"
LEVELS = ["#141414", "#3b3b3b", "#6f6f6f", "#b0b0b0", "#ffffff"]


def tw(s):
    return len(s) * 4 - 1 if s else 0


def text(s, x, y, color):
    """Return <rect> markup for a 3x5 pixel string, merging horizontal runs."""
    rects = []
    for i, ch in enumerate(s.upper()):
        rows = FONT.get(ch, FONT[" "]).split(",")
        for ry, row in enumerate(rows):
            c = 0
            while c < 3:
                if row[c] == "1":
                    start = c
                    while c < 3 and row[c] == "1":
                        c += 1
                    rects.append('<rect x="%d" y="%d" width="%d" height="1"/>' % (x + i * 4 + start, y + ry, c - start))
                else:
                    c += 1
    return '<g fill="%s">%s</g>' % (color, "".join(rects))


def box(x, y, w, h, color):
    return ('<g fill="%s"><rect x="%d" y="%d" width="%d" height="1"/><rect x="%d" y="%d" width="%d" height="1"/>'
            '<rect x="%d" y="%d" width="1" height="%d"/><rect x="%d" y="%d" width="1" height="%d"/></g>'
            % (color, x, y, w, x, y + h - 1, w, x, y, h, x + w - 1, y, h))


def svg(w, h, body, title, desc):
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
            'shape-rendering="crispEdges" role="img" aria-label="%s"><title>%s</title><desc>%s</desc>'
            '<rect width="%d" height="%d" fill="%s"/>%s</svg>'
            % (w, h, w * 5, h * 5, title, title, desc, w, h, BG, body))


# ---------------------------------------------------------------- data
def gql(token, query, variables):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": "bearer " + token, "Content-Type": "application/json", "User-Agent": "profile-telemetry"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.load(r)
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]


QUERY = """
query($login:String!){ user(login:$login){
  contributionsCollection{ contributionCalendar{ totalContributions weeks{ contributionDays{ date contributionCount } } } }
  repositories(privacy:PUBLIC, isFork:false, ownerAffiliations:OWNER, first:100){
    totalCount
    nodes{ languages(first:10, orderBy:{field:SIZE, direction:DESC}){ edges{ size node{ name } } } }
  }
}}"""


def live(user, token):
    u = gql(token, QUERY, {"login": user})["user"]
    cal = u["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for wk in cal["weeks"] for d in wk["contributionDays"]]
    langs = {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return dict(days=days, total=cal["totalContributions"], repos=u["repositories"]["totalCount"], langs=langs)


def mock():
    rnd = random.Random(7)
    start = dt.date(2026, 12, 19) - dt.timedelta(days=370)
    start -= dt.timedelta(days=(start.weekday() + 1) % 7)  # back to a Sunday
    days, d = [], start
    while d <= dt.date(2026, 12, 19):
        busy = 0.55 if d.month in (8, 9, 10, 11, 12) else 0.25
        days.append((d.isoformat(), rnd.choice([0, 0, 1, 2, 4, 7, 11]) if rnd.random() < busy else 0))
        d += dt.timedelta(days=1)
    return dict(days=days, total=sum(c for _, c in days), repos=17,
                langs={"JavaScript": 61000, "TypeScript": 38000, "Python": 22000, "C#": 4000, "HTML": 3000, "CSS": 2500})


def streaks(days):
    counts = [c for _, c in days]
    best = run = 0
    for c in counts:
        run = run + 1 if c > 0 else 0
        best = max(best, run)
    cur, i = 0, len(counts) - 1
    if i >= 0 and counts[i] == 0:
        i -= 1  # today may not have commits yet
    while i >= 0 and counts[i] > 0:
        cur += 1
        i -= 1
    return cur, best


# ---------------------------------------------------------------- renderers
def telemetry(data):
    W, H = 184, 65
    parts = [box(0, 0, W, H, LINE)]
    parts.append(text("LANGUAGE MASS", 5, 5, DIM))
    parts.append(text("FLIGHT LOG", 122, 5, DIM))
    for x in range(5, W - 5):
        if x % 2 == 0:
            parts.append('<rect x="%d" y="12" width="1" height="1" fill="%s"/>' % (x, LINE))
    if data is None:
        parts.append(text("AWAITING FIRST SCAN", 5, 22, MID))
        for i, lab in enumerate(["REPOS", "CONTRIB", "STREAK", "BEST"]):
            parts.append(text(lab, 122, 16 + i * 8, DIM))
            parts.append(text("-", 172, 16 + i * 8, HI))
        parts.append(text("RUN THE ACTION TO POPULATE", 5, 58, DIM))
    else:
        langs = sorted(data["langs"].items(), key=lambda kv: -kv[1])[:5]
        total = sum(data["langs"].values()) or 1
        for i, (name, size) in enumerate(langs):
            y = 16 + i * 8
            pct = 100.0 * size / total
            filled = max(1, round(pct / 100 * 16))
            parts.append(text(name[:10], 5, y, MID))
            cells = "".join('<rect x="%d" y="%d" width="2" height="5" fill="%s"/>' % (47 + c * 3, y, HI if c < filled else LEVELS[0])
                            for c in range(16))
            parts.append(cells)
            parts.append(text("%d%%" % round(pct), 98, y, DIM))
        cur, best = streaks(data["days"])
        rows = [("REPOS", data["repos"]), ("CONTRIB", data["total"]), ("STREAK", cur), ("BEST", best)]
        for i, (lab, val) in enumerate(rows):
            y = 16 + i * 8
            parts.append(text(lab, 122, y, DIM))
            v = str(val)
            parts.append(text(v, 176 - tw(v) + 1, y, HI))
        parts.append(text("SCAN " + dt.date.today().isoformat(), 5, 58, DIM))
    return svg(W, H, "".join(parts), "Language mass and flight log",
               "Monochrome pixel card: most-used languages and contribution summary for the GitHub profile.")


def star_map(data):
    W, H = 220, 54
    parts = []
    left = 4
    top = 16
    weeks = []
    if data:
        days = data["days"]
        counts = sorted(c for _, c in days if c > 0)
        q = [counts[int(len(counts) * f)] if counts else 1 for f in (0.25, 0.5, 0.75)]

        def lvl(c):
            if c == 0:
                return 0
            return 1 + sum(c > t for t in q)
        # group into weeks of 7 (calendar starts on Sunday)
        for i in range(0, len(days), 7):
            weeks.append(days[i:i + 7])
        weeks = weeks[-53:]
        parts.append(text("%d CONTRIBUTIONS / 12 MONTHS" % data["total"], 4, 2, DIM))
        last_label_x = -99
        prev_month = None
        for wi, wk in enumerate(weeks):
            m = int(wk[0][0][5:7])
            if m != prev_month:
                x = left + wi * 4
                if x - last_label_x >= 14 and wi < 50:
                    parts.append(text(["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"][m - 1], x, 9, LEVELS[1]))
                    last_label_x = x
                prev_month = m
        n = 0
        for wi, wk in enumerate(weeks):
            for di, (d, c) in enumerate(wk):
                l = lvl(c)
                x, y = left + wi * 4, top + di * 4
                if l >= 4 and n < 14:
                    parts.append('<rect x="%d" y="%d" width="3" height="3" fill="%s"><animate attributeName="opacity" values="1;0.35;1" dur="%ds" begin="%.2fs" repeatCount="indefinite"/></rect>'
                                 % (x, y, LEVELS[l], 3 + n % 4, (n * 0.37) % 3))
                    n += 1
                else:
                    parts.append('<rect x="%d" y="%d" width="3" height="3" fill="%s"/>' % (x, y, LEVELS[l]))
        lx = W - 4 - (5 * 4 + 20 + 14)
        parts.append(text("LESS", lx, 2, LEVELS[1]))
        for i in range(5):
            parts.append('<rect x="%d" y="2" width="3" height="3" fill="%s"/>' % (lx + 18 + i * 4, LEVELS[i]))
        parts.append(text("MORE", lx + 18 + 5 * 4 + 2, 2, LEVELS[1]))
    else:
        parts.append(text("CONSTELLATION MAP  //  AWAITING FIRST SCAN", 4, 2, DIM))
        for wi in range(53):
            for di in range(7):
                parts.append('<rect x="%d" y="%d" width="3" height="3" fill="%s"/>' % (left + wi * 4, top + di * 4, LEVELS[0]))
    return svg(W, H, "".join(parts), "Contribution star map",
               "Monochrome pixel heat-map of the last year of GitHub contributions, drawn as a star field.")


def write(name, content):
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, name), "w", encoding="utf-8") as f:
        f.write(content)
    print("wrote", os.path.join(OUT_DIR, name), len(content), "bytes")


if __name__ == "__main__":
    if "--placeholder" in sys.argv:
        data = None
    elif "--mock" in sys.argv:
        data = mock()
    else:
        user, token = os.environ.get("GH_USER"), os.environ.get("GH_TOKEN")
        if not user or not token:
            sys.exit("GH_USER and GH_TOKEN are required (or pass --placeholder / --mock)")
        data = live(user, token)
    write("telemetry.svg", telemetry(data))
    write("star-map.svg", star_map(data))
