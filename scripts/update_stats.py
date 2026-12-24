"""Refresh the stats card and the terminal's recent.txt line (public repositories only)."""
import json, os, re, urllib.request
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path

import mobile_cards

SVG = Path("assets/github-stats-v3.svg")
USER = os.environ.get("STATS_USER", "KIMI-EHU25")
COLORS = ["#5B8CFF", "#FFD166", "#FF7A45", "#B388FF", "#FF4FD8"]
OTHER = "#7DF9FF"
TERMINAL = Path("assets/about-terminal-typed-v2.svg")
RECENT_DAYS, MAX_PROJECTS = 30, 3

QUERY = """
query($login: String!, $after: String, $since: DateTime!) {
  user(login: $login) {
    contributionsCollection { totalCommitContributions restrictedContributionsCount contributionCalendar { totalContributions } }
    recent: contributionsCollection(from: $since) {
      commitContributionsByRepository(maxRepositories: 100) { repository { name isPrivate } contributions { totalCount } }
    }
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(includeUserRepositories: true, privacy: PUBLIC, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, privacy: PUBLIC, first: 100, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes { name stargazerCount languages(first: 20) { edges { size node { name } } } }
    }
  }
}"""


def fetch():
    repos, after = [], None
    since = (datetime.now(timezone.utc) - timedelta(days=RECENT_DAYS)).isoformat()
    while True:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            json.dumps({"query": QUERY, "variables": {"login": USER, "after": after, "since": since}}).encode(),
            {"Authorization": "bearer " + os.environ["GH_TOKEN"]},
        )
        with urllib.request.urlopen(req, timeout=30) as res:
            body = json.load(res)
        if body.get("errors"):
            raise SystemExit(body["errors"])
        user = body["data"]["user"]
        page = user["repositories"]
        repos += page["nodes"]
        if not page["pageInfo"]["hasNextPage"]:
            return user, repos
        after = page["pageInfo"]["endCursor"]


def top_languages(repos):
    sizes = {}
    for repo in repos:
        if repo["name"].lower() == USER.lower():  # skip the profile repo itself
            continue
        for e in repo["languages"]["edges"]:
            sizes[e["node"]["name"]] = sizes.get(e["node"]["name"], 0) + e["size"]
    total = sum(sizes.values())
    if not total:
        return []
    ranked = sorted(sizes.items(), key=lambda kv: -kv[1])
    rows = [(n, s * 100 / total, COLORS[i]) for i, (n, s) in enumerate(ranked[:5])]
    rest = sum(s for _, s in ranked[5:])
    if rest:
        rows.append(("Other", rest * 100 / total, OTHER))
    return rows


def chart(rows):
    bar, legend, x = [], [], 610.0
    font = "'SF Mono',Menlo,Consolas,'Courier New',monospace"
    for i, (name, pct, color) in enumerate(rows):
        w = pct * 3.5
        bar.append(
            f'<rect x="{x:.1f}" y="96" width="0" height="12" fill="{color}"><animate attributeName="width" '
            f'values="0;0;{w:.1f};{w:.1f};0" keyTimes="0;{i * .04:.2f};{.2 + i * .04:.2f};.92;1" '
            f'dur="9s" repeatCount="indefinite"/></rect>'
        )
        x += w
        cx, cy = (616 if i % 2 == 0 else 796), 141 + 34 * (i // 2)
        label = escape("Jupyter" if name == "Jupyter Notebook" else name)
        legend.append(
            f'<circle cx="{cx}" cy="{cy}" r="5" fill="{color}" filter="url(#g1)"><animate attributeName="opacity" '
            f'values="1;.4;1" dur="2.4s" begin="{i * .3:.1f}s" repeatCount="indefinite"/></circle>'
            f'<text x="{cx + 14}" y="{cy + 5}" font-family="{font}" font-size="13" fill="#B9C0E6">{label} '
            f'<tspan fill="{color}">{pct:.2f}%</tspan></text>'
        )
    return f'<g clip-path="url(#barclip)">{"".join(bar)}</g>{"".join(legend)}'


def render(svg, user, repos):
    year = user["contributionsCollection"]
    values = iter([
        sum(r["stargazerCount"] for r in repos),
        year["totalCommitContributions"],
        user["pullRequests"]["totalCount"],
        user["issues"]["totalCount"],
        user["repositoriesContributedTo"]["totalCount"],
    ])
    svg, n = re.subn(r'(<text x="390" [^>]*>)\d+(</text>)', lambda m: f"{m[1]}{next(values)}{m[2]}", svg)
    total = year["contributionCalendar"]["totalContributions"] - year["restrictedContributionsCount"]
    svg, m_ = re.subn(r'(<tspan [^>]*>)\d+(</tspan> CONTRIBUTIONS)', lambda m: f"{m[1]}{total}{m[2]}", svg)
    svg, k = re.subn(r'<g clip-path="url\(#barclip\)">.*?(?=\n\s*<text x="500")',
                     lambda _: chart(top_languages(repos)), svg, flags=re.S)
    if (n, m_, k) != (5, 1, 1):
        raise SystemExit(f"SVG layout changed, matched {(n, m_, k)}")
    return svg


def recent_projects(user):
    rows = [
        (r["contributions"]["totalCount"], r["repository"]["name"])
        for r in user["recent"]["commitContributionsByRepository"]
        if not r["repository"]["isPrivate"] and r["repository"]["name"].lower() != USER.lower()
    ]
    names = [name for _, name in sorted(rows, key=lambda r: (-r[0], r[1]))[:MAX_PROJECTS]]
    while len(names) > 1 and len(" · ".join(names)) > 100:  # keep it on one terminal line
        names.pop()
    return " · ".join(names)[:100]


def retype(svg, text):
    """Replace the recent.txt output line, re-timing its typing animation and cursor."""
    if not text:  # nothing committed lately: keep the previous line
        return svg
    n, start, end = len(text), 0.47899, 0.52598
    widths = [f"{9.03 * k:.2f}" for k in range(1, n + 1)]
    xs = [f"{40 + 9.03 * k:.1f}" for k in range(1, n + 1)]
    times = [f"{start + (end - start) * k / max(n - 1, 1):.5f}" for k in range(n)]

    def attrs(tag, values, keys):
        tag = re.sub(r'values="[^"]*"', f'values="{";".join(values)}"', tag)
        return re.sub(r'keyTimes="[^"]*"', f'keyTimes="{";".join(keys)}"', tag)

    def clip(m):
        return attrs(m[0], ["0", *widths, widths[-1]], ["0.00000", *times, "1.00000"])

    def cursor(m):
        def one(a):
            values = re.search(r'values="([^"]*)"', a[0])[1].split(";")
            keys = re.search(r'keyTimes="([^"]*)"', a[0])[1].split(";")
            i = keys.index("0.47809")  # the frame where this output line begins
            if 'attributeName="x"' in a[0]:
                middle, tail = xs, [xs[-1], xs[-1]]
            else:
                middle, tail = [values[i]] * n, values[-2:]
            return attrs(a[0], values[:i + 1] + middle + tail, keys[:i + 1] + times + keys[-2:])

        return re.sub(r"<animate [^>]*/>", one, m[0])

    def line(m):
        head = re.sub(r'textLength="[^"]*"', f'textLength="{9.03 * n:.1f}"', m[1])
        rect = re.sub(r'<rect width="9" height="18".*?</rect>', cursor, m[3], count=1, flags=re.S)
        return head + escape(text) + rect

    svg, a = re.subn(r'<clipPath id="oc3">.*?</clipPath>', clip, svg, flags=re.S)
    svg, b = re.subn(r'(<text [^>]*clip-path="url\(#oc3\)"[^>]*>)([^<]*)(<animate .*?</rect>)', line, svg, flags=re.S)
    if (a, b) != (1, 1):
        raise SystemExit(f"Terminal layout changed, matched {(a, b)}")
    return svg


if __name__ == "__main__":
    user, repos = fetch()
    SVG.write_text(render(SVG.read_text(), user, repos))
    TERMINAL.write_text(retype(TERMINAL.read_text(), recent_projects(user)))
    mobile_cards.build()
