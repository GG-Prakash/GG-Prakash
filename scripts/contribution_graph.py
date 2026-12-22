"""Keeps the contribution section of the profile up to date.

1. Reads the real numbers from GitHub.
2. Redraws assets/contributions.svg.
3. Rewrites the numbers in README.md, between the two contributions markers.

Run every day by .github/workflows/contribution-graph.yml. Standard library only.
If GitHub cannot be reached it stops with an error and changes nothing.
"""
import datetime as dt
import json
import os
import pathlib
import urllib.request

USER = "GG-Prakash"
ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "contributions.svg"
README = ROOT / "README.md"
START, END = "<!-- contributions:start -->", "<!-- contributions:end -->"
QUERY = """query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    weeks = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [[(d["date"], d["contributionCount"]) for d in w["contributionDays"]] for w in weeks]


def summarise(weeks):
    """Totals for the year, and a count for each of the last 12 calendar months."""
    days = [d for w in weeks for d in w]
    active = [d for d, c in days if c]
    stats = [
        (sum(c for _, c in days), "contributions"),
        (len(active), "active days"),
        (len({d[:7] for d in active}), "active months"),
    ]
    end = dt.date.fromisoformat(days[-1][0])
    months = []
    for back in range(11, -1, -1):  # the last 12 calendar months
        n = end.year * 12 + end.month - 1 - back
        key = f"{n // 12}-{n % 12 + 1:02d}"
        months.append((dt.date(n // 12, n % 12 + 1, 1).strftime("%b"), sum(c for d, c in days if d[:7] == key)))
    return stats, months


def render(weeks):
    stats, months = summarise(weeks)
    W, H, x0, x1, y0, y1 = 840, 420, 52, 788, 196, 352
    top = max(4, max(v for _, v in months))
    pts = [(x0 + (x1 - x0) * i / 11, y1 - (y1 - y0) * v / top) for i, (_, v) in enumerate(months)]
    line = f"M{pts[0][0]:.1f} {pts[0][1]:.1f}"
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        m = (ax + bx) / 2
        line += f"C{m:.1f} {ay:.1f} {m:.1f} {by:.1f} {bx:.1f} {by:.1f}"
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img">',
        f"<title>{stats[0][0]} public contributions on {stats[1][0]} days in the last year</title>",
        '<defs><linearGradient id="a" x1="0" y1="0" x2="0" y2="1"><stop stop-color="#1d5fbf" stop-opacity=".28"/>'
        '<stop offset="1" stop-color="#1d5fbf" stop-opacity=".04"/></linearGradient></defs>',
        "<style>text{font-family:'Segoe UI',Ubuntu,'Helvetica Neue',Arial,sans-serif}</style>",
        f'<rect x=".75" y=".75" width="{W-1.5}" height="{H-1.5}" rx="16" fill="#ffffff" stroke="#cfd9e6" stroke-width="1.5"/>',
    ]
    for i, (n, label) in enumerate(stats):
        c = ("#14213d", "#1d5fbf", "#0f766e")[i]
        s.append(f'<text x="{36+i*270}" y="80" font-size="56" font-weight="700" fill="{c}">{n}</text>'
                 f'<text x="{36+i*270}" y="116" font-size="25" fill="#46536a">{label}</text>')
    s.append(f'<path d="M{x0} {y1}H{x1}" stroke="#cfd9e6" stroke-width="1.5"/>'
             f'<path d="{line}L{x1} {y1}L{x0} {y1}Z" fill="url(#a)"/>'
             f'<path d="{line}" fill="none" stroke="#1d5fbf" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/>')
    for (x, y), (name, v) in zip(pts, months):
        s.append(f'<text x="{x:.1f}" y="390" font-size="22" fill="{"#14213d" if v else "#66738a"}" text-anchor="middle">{name}</text>')
        if v:
            s.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="7" fill="#0f766e" stroke="#ffffff" stroke-width="3"/>'
                     f'<text x="{x:.1f}" y="{y-16:.1f}" font-size="24" font-weight="700" fill="#14213d" text-anchor="middle">{v}</text>')
    return "\n".join(s) + "\n</svg>\n"


def text(weeks):
    stats, months = summarise(weeks)
    return (" · ".join(f"**{n}** {label}" for n, label in stats) + "\n\n"
            + " · ".join(f"{m} {v}" for m, v in months if v))


def update_readme(old, new_text):
    if old.count(START) != 1 or old.count(END) != 1:
        raise SystemExit("README.md must contain each contributions marker once")
    head, rest = old.split(START)
    return f"{head}{START}\n{new_text}\n{END}{rest.split(END)[1]}"


if __name__ == "__main__":
    weeks = fetch()
    svg = render(weeks)
    readme = update_readme(README.read_text(encoding="utf-8"), text(weeks))
    OUT.write_text(svg, encoding="utf-8")
    README.write_text(readme, encoding="utf-8")
    print(text(weeks))
