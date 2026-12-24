"""Build narrow (phone) versions of the two profile cards from the desktop SVGs."""
import re
import textwrap
from html import escape, unescape
from pathlib import Path

ASSETS = Path("assets")
FONT = "'SF Mono',Menlo,Consolas,'Courier New',monospace"
DUR = 24.35
WIDTH = 440


def stats_mobile(svg):
    """Reuse the desktop artwork, cropped into three stacked blocks."""
    defs = re.search(r"<defs>.*?</defs>", svg, re.S)[0]
    body = svg[svg.index('<text x="58" y="64"'):svg.index('<rect width="1000" height="28"')]
    defs = defs.replace("</defs>", f'<g id="card">{body}</g></defs>')

    def crop(y, x0, y0, w, h):
        return (f'<svg x="{(WIDTH - w) / 2:.0f}" y="{y}" width="{w}" height="{h}" '
                f'viewBox="{x0} {y0} {w} {h}"><use href="#card"/></svg>')

    h = 690
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {h}" width="{WIDTH}" height="{h}">{defs}'
        f'<rect width="{WIDTH}" height="{h}" rx="16" fill="url(#bg)"/>'
        f'<rect width="{WIDTH}" height="{h}" rx="16" fill="url(#grid)"/>'
        f'<text x="26" y="28" font-family="{FONT}" font-size="12" fill="#FF4FD8" letter-spacing="3">// GITHUB ACTIVITY</text>'
        + crop(38, 35, 40, 380, 240)
        + crop(278, 405, 85, 190, 192)
        + crop(480, 595, 40, 390, 195)
        + f'<rect x="1" y="1" width="{WIDTH - 2}" height="{h - 2}" rx="15" fill="none" stroke="#7DF9FF" stroke-opacity=".18"/></svg>'
    )


def blocks(svg):
    """(command, output) pairs, read from the desktop terminal."""
    cmds = re.findall(r'clip-path="url\(#cc\d+\)"[^>]*>([^<]*)<', svg)
    outs = re.findall(r'clip-path="url\(#oc\d+\)"[^>]*>([^<]*)<', svg)
    return [(unescape(c), unescape(o)) for c, o in zip(cmds, outs)]


def wrap(text, width=43):
    text = re.sub(r"\s+//\s+", " // ", text).replace(" · ", "\u00a0· ")
    return textwrap.wrap(text, width, break_on_hyphens=False) or [""]


def anim(attr, frames):
    """Discrete animation from [(seconds, value)], starting at 0."""
    values = ";".join(str(v) for _, v in frames)
    keys = ";".join(f"{t / DUR:.5f}" for t, _ in frames)
    return (f'<animate attributeName="{attr}" calcMode="discrete" values="{values};{frames[-1][1]}" '
            f'keyTimes="{keys};1" dur="{DUR}s" repeatCount="indefinite"/>')


def terminal_mobile(svg):
    defs = re.search(r"<defs>.*?</defs>", svg, re.S)[0]
    defs = re.sub(r"<clipPath.*?</clipPath>", "", defs, flags=re.S)
    clips, texts, cursor = [], [], []
    t, y, end = 0.5, 80, DUR * .98152

    def typed(x, y, text, size, adv, start, speed, fill):
        cid = f"m{len(clips)}"
        frames = [(0, 0)]
        for i in range(1, len(text) + 1):
            when = start + speed * i
            frames.append((when, f"{adv * i:.1f}"))
            cursor.append((when, f"{x + adv * i:.1f}", y - 14))
        clips.append(f'<clipPath id="{cid}"><rect x="{x}" y="{y - 17}" height="24" width="0">'
                     f'{anim("width", frames)}</rect></clipPath>')
        texts.append(f'<text x="{x}" y="{y}" xml:space="preserve" textLength="{adv * len(text):.1f}" '
                     f'lengthAdjust="spacingAndGlyphs" clip-path="url(#{cid})" font-family="{FONT}" '
                     f'font-size="{size}" fill="{fill}">{escape(text)}'
                     f'{anim("opacity", [(0, 0), (start, 1), (end, 0)])}</text>')
        return start + speed * len(text)

    def prompt(y, when):
        texts.append(f'<text x="20" y="{y}" textLength="115.2" lengthAdjust="spacingAndGlyphs" '
                     f'font-family="{FONT}" font-size="16" opacity="0"><tspan fill="#FF4FD8">kimi@uci</tspan>'
                     f'<tspan fill="#8892B0">:~$ </tspan>{anim("opacity", [(0, 0), (when, 1), (end, 0)])}</text>')
        cursor.append((when, "135.2", y - 14))

    for cmd, out in blocks(svg):
        prompt(y, t)
        t = typed(135.2, y, cmd, 16, 9.6, t + .3, .065, "#7DF9FF") + .35
        for line in wrap(out):
            y += 23
            t = typed(20, y, line, 15, 9.03, t, .022, "#E6E9FF")
        t += .35
        y += 30
    prompt(y, t)

    h = y + 32
    pos = [(0, "135.2", 66)] + cursor
    block = (f'<rect width="9" height="18" fill="#FF4FD8" filter="url(#g1)">'
             f'{anim("x", [(w, x) for w, x, _ in pos])}{anim("y", [(w, cy) for w, _, cy in pos])}'
             f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;.5;.5;1" dur="1s" repeatCount="indefinite"/></rect>')
    defs = defs.replace("</defs>", "".join(clips) + "</defs>")
    defs = re.sub(r'<clipPath id="clip">.*?</clipPath>', "", defs, flags=re.S)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {h}" width="{WIDTH}" height="{h}">{defs}'
        f'<rect width="{WIDTH}" height="{h}" rx="16" fill="url(#bg)"/>'
        f'<rect width="{WIDTH}" height="{h}" rx="16" fill="url(#grid)"/>'
        f'<circle cx="28" cy="22" r="6" fill="#FF5F57"/><circle cx="50" cy="22" r="6" fill="#FEBC2E"/>'
        f'<circle cx="72" cy="22" r="6" fill="#28C840"/>'
        f'<text x="{WIDTH / 2:.0f}" y="27" text-anchor="middle" font-family="{FONT}" font-size="13" fill="#8892B0">kimi@uci: ~/about</text>'
        + "".join(texts) + block
        + f'<rect x="1" y="1" width="{WIDTH - 2}" height="{h - 2}" rx="15" fill="none" stroke="#7DF9FF" stroke-opacity=".18"/></svg>'
    )


def build():
    for source, target, make in [
        ("about-terminal-typed-v2.svg", "about-terminal-mobile.svg", terminal_mobile),
        ("github-stats-v3.svg", "github-stats-mobile.svg", stats_mobile),
    ]:
        (ASSETS / target).write_text(make((ASSETS / source).read_text()))


if __name__ == "__main__":
    build()
