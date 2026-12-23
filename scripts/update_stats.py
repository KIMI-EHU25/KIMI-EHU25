"""Refresh the numbers and language chart in assets/github-stats-v3.svg."""
import json, os, re, urllib.request
from html import escape
from pathlib import Path

SVG = Path("assets/github-stats-v3.svg")
USER = os.environ.get("STATS_USER", "KIMI-EHU25")
COLORS = ["#5B8CFF", "#FFD166", "#FF7A45", "#B388FF", "#FF4FD8"]
OTHER = "#7DF9FF"

QUERY = """
query($login: String!, $after: String) {
  user(login: $login) {
    contributionsCollection { totalCommitContributions contributionCalendar { totalContributions } }
    pullRequests { totalCount }
    issues { totalCount }
    repositoriesContributedTo(includeUserRepositories: true, contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, after: $after) {
      pageInfo { hasNextPage endCursor }
      nodes { name stargazerCount languages(first: 20) { edges { size node { name } } } }
    }
  }
}"""


def fetch():
    repos, after = [], None
    while True:
        req = urllib.request.Request(
            "https://api.github.com/graphql",
            json.dumps({"query": QUERY, "variables": {"login": USER, "after": after}}).encode(),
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
    total = year["contributionCalendar"]["totalContributions"]
    svg, m_ = re.subn(r'(<tspan [^>]*>)\d+(</tspan> CONTRIBUTIONS)', lambda m: f"{m[1]}{total}{m[2]}", svg)
    svg, k = re.subn(r'<g clip-path="url\(#barclip\)">.*?(?=\n\s*<text x="500")',
                     lambda _: chart(top_languages(repos)), svg, flags=re.S)
    if (n, m_, k) != (5, 1, 1):
        raise SystemExit(f"SVG layout changed, matched {(n, m_, k)}")
    return svg


if __name__ == "__main__":
    SVG.write_text(render(SVG.read_text(), *fetch()))
