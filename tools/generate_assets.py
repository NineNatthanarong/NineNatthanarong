#!/usr/bin/env python3
"""Render the animated SVG panels used by the profile README.

Data comes from the GitHub GraphQL API when GITHUB_TOKEN is set; otherwise the
last committed snapshot in assets/data.json is reused so the panels still build.
"""

from __future__ import annotations

import base64
import datetime
import html
import json
import math
import os
import pathlib
import random
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET

USER = "NineNatthanarong"
ROOT = pathlib.Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
SNAPSHOT = ASSETS / "data.json"
TOOLS = ROOT / "tools"

# Same palette and type as whoisnine.com: black and white, orange for attention only.
BG = "#050505"
INK = "#EDEDED"
SOFT = "#A6A6A6"
LINE = "#3A3A3A"
ORANGE = "#FF6B1A"

MONTH_LABELS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN",
                "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { contributionCount date } }
      }
      totalPullRequestContributions
    }
  }
}
"""


def fetch() -> dict | None:
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not token:
        return None
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except (urllib.error.URLError, TimeoutError):
        return None
    return payload.get("data", {}).get("user")


def summarize(user: dict) -> dict:
    collection = user["contributionsCollection"]
    calendar = collection["contributionCalendar"]
    days = [day for week in calendar["weeks"] for day in week["contributionDays"]]

    streak = best = 0
    for day in days:
        streak = streak + 1 if day["contributionCount"] else 0
        best = max(best, streak)

    return {
        "total": calendar["totalContributions"],
        "pull_requests": collection["totalPullRequestContributions"],
        "start": days[0]["date"],
        "daily": [day["contributionCount"] for day in days],
        "active_days": sum(1 for day in days if day["contributionCount"]),
        "peak_day": max(day["contributionCount"] for day in days),
        "longest_streak": best,
    }


def load_data() -> dict:
    user = fetch()
    if user:
        data = summarize(user)
        SNAPSHOT.write_text(json.dumps(data) + "\n")
        return data
    return json.loads(SNAPSHOT.read_text())


def font_face(family: str) -> str:
    data = base64.b64encode((TOOLS / "fonts" / f"{family}.woff2").read_bytes()).decode()
    return f"@font-face {{ font-family: '{family}'; src: url(data:font/woff2;base64,{data}) format('woff2'); }}"


def svg(name: str, width: int, height: int, label: str, css: str, body: str) -> None:
    # The root background and preserveAspectRatio hide the hairline between stacked panels.
    markup = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" preserveAspectRatio="none" style="background:{BG}" role="img" aria-label="{html.escape(label)}">
  <style>
    {font_face('display')}
    {font_face('mono')}
    text {{ font-family: display, -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif; fill: {INK}; }}
    .mono {{ font-family: mono, ui-monospace, Menlo, Consolas, monospace; letter-spacing: .08em; }}
    .pulse {{ fill: none; stroke: {ORANGE}; stroke-linecap: round; opacity: 0; }}
{css}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; }} }}
  </style>
  <rect width="{width}" height="{height}" fill="{BG}"/>
{body}
</svg>
"""
    ET.fromstring(markup)  # never publish a panel that will not parse
    ASSETS.mkdir(exist_ok=True)
    (ASSETS / name).write_text(markup)
    print(f"wrote assets/{name}")


def dots(points: list[tuple[float, float]]) -> str:
    """Zero-length strokes: with round caps each one draws a dot, far smaller than a <circle>."""
    return "".join(f"M{x:.4g} {y:.4g}h0" for x, y in points)


def signal(path: str, css_class: str, width: float, style: str = "") -> str:
    """An impulse on a wire: a wide faint stroke under a thin bright one stands in for a glow filter."""
    return "".join(
        f'<path class="pulse {css_class}" pathLength="1" d="{path}" stroke-width="{w}" stroke-opacity="{o}"{style}/>'
        for w, o in ((width * 3.4, 0.28), (width, 1))
    )


# The spinal cord: one fibre per skill, leaving the hero at these x positions.
def fibre_x(index: int) -> float:
    return 34 + index * 5


# --- story: every panel below the network hangs off one axon ------------------

SPINE_X = 29
SPINE_SPEED = 520  # units per second; panels are stacked, so one impulse seems to run down the page
SPINE_LOOP = 11.0
NETWORK_H, LEDE_H, CARD_H, YEAR_H, PATH_H = 700, 390, 236, 460, 520


def spine(offset: int, height: int, end: int | None = None) -> tuple[str, str]:
    """The axon through one panel, with the shared impulse timed by the panel's offset down the page."""
    path = f"M{SPINE_X} 0V{end or height}"
    share = height / SPINE_SPEED / SPINE_LOOP * 100
    dash = 90 / height
    css = f"""    .spine {{ stroke-dasharray: {dash:.3f} 2; animation: spine {SPINE_LOOP}s linear {offset / SPINE_SPEED:.2f}s infinite; }}
    @keyframes spine {{ 0% {{ stroke-dashoffset: {dash:.3f}; opacity: 1; }} {share:.2f}% {{ stroke-dashoffset: -1; opacity: 1; }} {share + 0.01:.2f}%,100% {{ stroke-dashoffset: -1; opacity: 0; }} }}"""
    return css, f'<path d="{path}" stroke="#5A5A5A" stroke-width="1.6"/>' + signal(path, "spine", 2.6)


def lede() -> None:
    css, axon = spine(NETWORK_H, LEDE_H)
    parts = ["the evidence it reads", "the database it writes to", "the person who signs off", "the budget that stops it"]
    marks = []
    for index, part in enumerate(parts):
        x, y = 80 + index % 2 * 450, 262 + index // 2 * 74
        delay = f' style="animation-delay:{index * 1.6:.1f}s"'
        marks.append(
            f'<text x="{x}" y="{y}" class="mono" font-size="19" style="fill:{ORANGE}">0{index + 1}</text>'
            f'<text x="{x + 44}" y="{y}" font-size="28">{part}</text>'
            f'<path d="M{x} {y + 18}h400" stroke="{LINE}" stroke-width="2"/>'
            f'<path class="line" pathLength="1" d="M{x} {y + 18}h400" stroke="{ORANGE}" stroke-width="3"{delay}/>'
        )
    css += """
    .line { stroke-dasharray: 1; animation: line 6.4s ease-in-out infinite; }
    @keyframes line { 0% { stroke-dashoffset: 1; } 16%,70% { stroke-dashoffset: 0; opacity: 1; } 80%,100% { stroke-dashoffset: 0; opacity: 0; } }
    .glitch { animation: glitch 5s steps(1) infinite; }
    @keyframes glitch { 0%,86%,100% { transform: none; opacity: 1; } 88% { transform: translate(7px,-3px) skewX(-14deg); opacity: .5; } 90% { transform: translate(-6px,4px); opacity: .9; } 92% { transform: translate(3px,0) skewX(20deg); opacity: .3; } 94% { transform: none; opacity: .7; } }"""
    svg("lede.svg", 1000, LEDE_H, "Anyone can make an AI demo work once. I build the system around it: " + ", ".join(parts) + ".", css, f"""  {axon}
  <text class="glitch" x="80" y="92" font-size="40" style="fill:#777">Anyone can make an AI demo work once.</text>
  <text x="80" y="150" font-size="40">I build the system around it, so it always does.</text>
  {''.join(marks)}""")


def scene_tenants() -> tuple[str, str]:
    """Businesses share one platform; no dot ever leaves its own box."""
    rand, cells = random.Random(4), []
    for cell in range(4):
        x, y = 640 + cell % 2 * 164, 34 + cell // 2 * 88
        color = ORANGE if cell == 1 else "#fff"
        movers = "".join(
            f'<g class="mx" style="animation-duration:{rand.uniform(1.6, 3.4):.2f}s;animation-delay:-{rand.uniform(0, 3):.2f}s">'
            f'<circle class="my" cx="{x + 14}" cy="{y + 14}" r="5" fill="{color}" style="animation-duration:{rand.uniform(1.1, 2.6):.2f}s;animation-delay:-{rand.uniform(0, 3):.2f}s"/></g>'
            for _ in range(6)
        )
        cells.append(f'<rect x="{x}" y="{y}" width="148" height="72" fill="none" stroke="{color}" stroke-opacity=".55" stroke-width="2"/>{movers}')
    return """    .mx, .my { animation: mx 2s linear infinite alternate; } .my { animation-name: my; }
    @keyframes mx { from { transform: translateX(0); } to { transform: translateX(120px); } }
    @keyframes my { from { transform: translateY(0); } to { transform: translateY(44px); } }""", "".join(cells)


def scene_triage() -> tuple[str, str]:
    """Alerts stream in; harmless ones close, the uncertain one goes to a person."""
    alerts = "".join(
        f'<circle class="{"ask" if k == 3 else "shut"}" cx="640" cy="82" r="8" fill="{ORANGE if k == 3 else "#fff"}" style="animation-delay:{k * 0.9 - 5.4:.1f}s"/>'
        for k in range(6)
    )
    return """    .shut, .ask { animation: shut 5.4s linear infinite; } .ask { animation-name: ask; }
    @keyframes shut { 0% { transform: none; opacity: 0; } 6% { opacity: 1; } 40% { transform: translateX(150px); opacity: 1; } 62% { transform: translateX(262px); opacity: .5; } 70%,100% { transform: translateX(280px); opacity: 0; } }
    @keyframes ask { 0% { transform: none; opacity: 0; } 6% { opacity: 1; } 40% { transform: translateX(150px); } 60%,88% { transform: translate(228px,72px); opacity: 1; } 96%,100% { transform: translate(228px,72px); opacity: 0; } }
    .check { stroke-dasharray: 1; animation: check 5.4s linear 2.7s infinite; animation-delay: -2.7s; }
    @keyframes check { 0%,62% { stroke-dashoffset: 1; } 72%,92% { stroke-dashoffset: 0; } 93%,100% { stroke-dashoffset: 1; } }""", f"""<path d="M640 82H930M790 82Q830 82 868 154" fill="none" stroke="{LINE}" stroke-width="2"/>
  <path d="M790 50l28 32l-28 32l-28 -32z" fill="{BG}" stroke="#fff" stroke-width="2.4"/>
  {alerts}
  <circle cx="916" cy="142" r="11" fill="none" stroke="{ORANGE}" stroke-width="3"/><path d="M894 180q0 -22 22 -22t22 22" fill="none" stroke="{ORANGE}" stroke-width="3"/>
  <path class="check" pathLength="1" d="M936 118l7 8l14 -18" fill="none" stroke="#fff" stroke-width="3.4"/>
  <text x="930" y="58" class="mono" font-size="18" text-anchor="end" style="fill:{SOFT}">closed</text>"""


def scene_grounded() -> tuple[str, str]:
    """A question scans the documents, three passages light up, and the answer is written from them."""
    found, rows = {2, 7, 9}, []
    for k in range(12):
        x, y = 640 + k // 6 * 82, 44 + k % 6 * 26
        rows.append(f'<path d="M{x} {y}h66" stroke="#5A5A5A" stroke-width="7"/>')
        if k in found:
            rows.append(f'<path class="hit" d="M{x} {y}h66" stroke="{ORANGE}" stroke-width="7"/>'
                        f'<path class="pull" pathLength="1" d="M{x + 66} {y}Q{820} {y} 846 109" fill="none" stroke="{ORANGE}" stroke-width="1.8"/>')
    answer = "".join(
        f'<path class="write w{k}" pathLength="1" d="M864 {74 + k * 24}h{length}" stroke="#fff" stroke-width="7"/>'
        for k, length in enumerate((84, 70, 88, 46))
    )
    return """    .scan { animation: scan 6s ease-in-out infinite; }
    @keyframes scan { 0% { transform: none; opacity: 1; } 28% { transform: translateY(150px); opacity: 1; } 30%,100% { transform: translateY(150px); opacity: 0; } }
    .hit { animation: hit 6s linear infinite; } @keyframes hit { 0%,22% { opacity: 0; } 28%,92% { opacity: 1; } 97%,100% { opacity: 0; } }
    .pull, .write { stroke-dasharray: 1; animation: pull 6s linear infinite; }
    @keyframes pull { 0%,30% { stroke-dashoffset: 1; opacity: 1; } 42%,92% { stroke-dashoffset: 0; opacity: 1; } 97%,100% { stroke-dashoffset: 0; opacity: 0; } }
""" + "\n".join(
        f"    .w{k} {{ animation-name: w{k}; }} @keyframes w{k} {{ 0%,{44 + k * 7}% {{ stroke-dashoffset: 1; opacity: 1; }} {51 + k * 7}%,92% {{ stroke-dashoffset: 0; opacity: 1; }} 97%,100% {{ stroke-dashoffset: 0; opacity: 0; }} }}"
        for k in range(4)
    ), "".join(rows) + answer + f'<path class="scan" d="M630 34h166" stroke="#fff" stroke-width="2.5"/>'


def scene_clean() -> tuple[str, str]:
    """NRAG's own example: the noise burns off and the question is left."""
    return f"""    .noise {{ fill: #4A4A4A; animation: noise 6s linear infinite; }}
    @keyframes noise {{ 0%,14% {{ fill: {INK}; }} 24%,34% {{ fill: {ORANGE}; }} 46%,94% {{ fill: #4A4A4A; }} 100% {{ fill: {INK}; }} }}
    .sweep {{ animation: sweep 6s ease-in-out infinite; }}
    @keyframes sweep {{ 0%,12% {{ transform: none; opacity: 0; }} 14% {{ opacity: 1; }} 44% {{ transform: translateX(340px); opacity: 1; }} 47%,100% {{ transform: translateX(340px); opacity: 0; }} }}
    .clean {{ animation: clean 6s linear infinite; }}
    @keyframes clean {{ 0%,46% {{ opacity: 0; transform: translateY(-34px); }} 56%,93% {{ opacity: 1; transform: none; }} 98%,100% {{ opacity: 0; transform: none; }} }}""", f"""<text x="620" y="84" font-size="25"><tspan class="noise">heyyy</tspan> where is my order<tspan class="noise">rr</tspan>??</text>
  <path class="sweep" d="M614 54v46" stroke="{ORANGE}" stroke-width="3"/>
  <path d="M632 112v22m-8 -8l8 8l8 -8" fill="none" stroke="{SOFT}" stroke-width="2.4"/>
  <text class="clean" x="620" y="176" font-size="30">where is my order??</text>"""


def scene_convert() -> tuple[str, str]:
    """Files go in one side of the tool and a PDF comes out of the other."""
    sheet = "M-22 -29h30l14 14v44h-44z"
    files = "".join(f'<g class="feed" style="animation-delay:{k * 1.6 - 4.8:.1f}s"><path transform="translate(650 112)" d="{sheet}M-10 -4h20M-10 8h20" fill="{BG}" stroke="#fff" stroke-width="2.6"/></g>' for k in range(3))
    done = "".join(f'<g class="give" style="animation-delay:{k * 1.6 - 4.8:.1f}s"><g transform="translate(810 112)"><path d="{sheet}" fill="{ORANGE}"/><text y="14" class="mono" font-size="17" text-anchor="middle" style="fill:{BG};letter-spacing:0">PDF</text></g></g>' for k in range(3))
    return """    .feed, .give { animation: feed 4.8s linear infinite; } .give { animation-name: give; }
    @keyframes feed { 0% { transform: translateX(-20px); opacity: 0; } 8% { opacity: 1; } 42% { transform: translateX(150px); opacity: 1; } 44%,100% { transform: translateX(160px); opacity: 0; } }
    @keyframes give { 0%,44% { transform: none; opacity: 0; } 46% { opacity: 1; } 84% { transform: translateX(126px); opacity: 1; } 94%,100% { transform: translateX(150px); opacity: 0; } }
    .gear { transform-origin: 810px 112px; animation: gear 4.8s linear infinite; } @keyframes gear { to { transform: rotate(360deg); } }""", f"""{files}{done}
  <rect x="762" y="62" width="96" height="100" fill="{BG}" stroke="#fff" stroke-width="2.6"/>
  <circle class="gear" cx="810" cy="112" r="24" fill="none" stroke="{ORANGE}" stroke-width="5" stroke-dasharray="12 6.85"/>"""


CARDS = [
    # file, title, two lines, label, scene
    ("saas", "AI & CRM platform", ["Many brokerage businesses, one platform,", "and none can see another's data."], "Production, under NDA", scene_tenants),
    ("security", "Security AI at Cynclair", ["AI sorts the alerts. Anything uncertain", "still goes to a person."], "Production", scene_triage),
    ("rag", "Enterprise RAG chatbot", ["Answers from a company's own documents.", "Built as Chief AI Officer, RaoChatHub."], "Outstanding Innovation Award", scene_grounded),
    ("nrag", "NRAG", ["Cleans chat messages before they are", "searched, in English and Thai."], "Open source, on PyPI", scene_clean),
    ("functions", "functions.codes", ["Free tools with no ads.", "The first is a PDF converter."], "Open source", scene_convert),
]


def card(index: int) -> None:
    name, title, lines, label, scene = CARDS[index]
    css, axon = spine(NETWORK_H + LEDE_H + index * CARD_H, CARD_H)
    scene_css, art = scene()
    branch = f"M{SPINE_X} 34Q{SPINE_X} 62 60 62"
    reach = (NETWORK_H + LEDE_H + index * CARD_H + 50) / SPINE_SPEED
    css += f"""
{scene_css}
    .wake {{ animation: wake {SPINE_LOOP}s linear {reach:.2f}s infinite; }}
    @keyframes wake {{ 0% {{ fill: #fff; r: 6px; }} 1% {{ fill: {ORANGE}; r: 13px; }} 14% {{ fill: {ORANGE}; r: 7px; }} 20%,100% {{ fill: #fff; r: 6px; }} }}"""
    body = f"""  {axon}
  <path d="{branch}" fill="none" stroke="#5A5A5A" stroke-width="1.6"/><circle class="wake" cx="60" cy="62" r="6" fill="#fff"/>
  <path d="M80 {CARD_H - 1}H960" stroke="#242424" stroke-width="2"/>
  <text x="84" y="74" font-size="36">{html.escape(title)}</text>
  <path d="M558 72l18 -18M561 54h15v15" fill="none" stroke="{ORANGE}" stroke-width="3.4"/>
  <text x="84" y="116" font-size="24" style="fill:{SOFT}">{html.escape(lines[0])}</text>
  <text x="84" y="147" font-size="24" style="fill:{SOFT}">{html.escape(lines[1])}</text>
  <text x="84" y="196" class="mono" font-size="19" style="fill:{ORANGE}">{html.escape(label)}</text>
  {art}"""
    svg(f"work-{name}.svg", 1000, CARD_H, f"{title}. {' '.join(lines)} {label}.", css, body)


STOPS = [
    ("Aug 2026 to now", "Systems & Infrastructure Engineer", "AI & CRM platform for brokerage partners"),
    ("Jun to Nov 2026", "Cybersecurity AI Engineer", "Cynclair, a subsidiary of RVCONNEX"),
    ("Oct 2025", "Chief AI Officer, team RaoChatHub", "Outstanding Innovation Award, Super AI Engineer"),
    ("2023 to 2026", "Head of Operations, BU Robotstudio", "Seven robots, Mitsubishi PLC finalist, ABB Top 8 of 40"),
    ("2023 to now", "B.Eng AI Engineering & Data Science", "Bangkok University, Tech Talent 100% scholarship"),
]


def career() -> None:
    offset = NETWORK_H + LEDE_H + len(CARDS) * CARD_H + YEAR_H
    last = 62 + (len(STOPS) - 1) * 96
    css, axon = spine(offset, PATH_H, last)
    css += f"""
    .stop, .ring {{ animation: stop {SPINE_LOOP}s linear infinite; }} .ring {{ animation-name: ring; opacity: 0; transform-box: fill-box; transform-origin: center; }}
    @keyframes stop {{ 0% {{ fill: {INK}; }} 1%,12% {{ fill: {ORANGE}; }} 20%,100% {{ fill: {INK}; }} }}
    @keyframes ring {{ 0% {{ transform: scale(.4); opacity: 1; }} 9%,100% {{ transform: scale(2.6); opacity: 0; }} }}"""
    rows = []
    for index, (when, role, where) in enumerate(STOPS):
        y = 62 + index * 96
        delay = f"animation-delay:{(offset + y * PATH_H / last) / SPINE_SPEED:.2f}s"
        rows.append(
            f'<circle cx="{SPINE_X}" cy="{y}" r="7" fill="#fff"/><circle class="ring" cx="{SPINE_X}" cy="{y}" r="9" fill="none" stroke="{ORANGE}" stroke-width="2.5" style="{delay}"/>'
            f'<text x="84" y="{y + 7}" class="mono" font-size="19" style="fill:{SOFT}">{when}</text>'
            f'<text class="stop" x="330" y="{y + 9}" font-size="29" style="{delay}">{html.escape(role)}</text>'
            f'<text x="330" y="{y + 42}" font-size="22" style="fill:{SOFT}">{html.escape(where)}</text>'
        )
    svg("path.svg", 1000, PATH_H, "Experience. " + ". ".join(", ".join(stop) for stop in STOPS), css, f"  {axon}\n  {''.join(rows)}")


# --- hero: one neuron, whose axon feeds the network below ----------------------

SOMA = (742.0, 288.0)
SOMA_R = 62.0


def grow_dendrites(rand: random.Random) -> tuple[list[tuple[float, float]], list[int]]:
    """Space colonisation: branches grow toward scattered targets, the way real dendrites fill space.

    Returns node positions and each node's parent; the first nodes sit on the cell body (parent -1).
    """
    targets = []
    while len(targets) < 620:
        x, y = rand.uniform(400, 1010), rand.uniform(-10, 585)
        beside_words = x < 575 and y > 150
        near_axon = abs(x - SOMA[0]) < 46 and y > SOMA[1]
        if not beside_words and not near_axon and math.dist((x, y), SOMA) > SOMA_R + 26:
            targets.append((x, y))

    nodes = [(SOMA[0] + math.cos(a) * SOMA_R, SOMA[1] + math.sin(a) * SOMA_R)
             for a in (math.tau * k / 11 + 0.25 for k in range(11)) if math.sin(a) < 0.93]
    parents = [-1] * len(nodes)
    nearest = [min((math.dist(t, n), i) for i, n in enumerate(nodes)) for t in targets]
    step = 13.0
    for _ in range(90):
        pulls: dict[int, list[float]] = {}
        for (x, y), (gap, i) in zip(targets, nearest):
            pull = pulls.setdefault(i, [0.0, 0.0])
            pull[0] += (x - nodes[i][0]) / gap
            pull[1] += (y - nodes[i][1]) / gap
        first_new = len(nodes)
        for i, (px, py) in pulls.items():
            size = math.hypot(px, py) or 1.0
            wobble = rand.uniform(-0.3, 0.3)
            nodes.append((nodes[i][0] + (px / size + wobble * py / size) * step,
                          nodes[i][1] + (py / size - wobble * px / size) * step))
            parents.append(i)
        kept = []
        for target, best in zip(targets, nearest):
            best = min([best] + [(math.dist(target, nodes[i]), i) for i in range(first_new, len(nodes))])
            if best[0] > 17:  # reached targets stop pulling
                kept.append((target, best))
        targets, nearest = [t for t, _ in kept], [b for _, b in kept]
        if not targets:
            break
    return nodes, parents


def hero() -> None:
    rand = random.Random(9)
    width, height, cycle = 1000, 640, BEAT * len(SKILLS)
    nodes, parents = grow_dendrites(rand)

    # Branches thicken toward the cell body with the number of tips they carry.
    load, depth = [0] * len(nodes), [0] * len(nodes)
    has_child = set(parents)
    tips = [i for i in range(len(nodes)) if i not in has_child]
    for tip in tips:
        here = tip
        while here != -1:
            load[here] += 1
            here = parents[here]
    for i, parent in enumerate(parents):
        depth[i] = depth[parent] + 1 if parent != -1 else 0

    # The tree appears ring by ring, growing out of the cell body.
    rings = max(depth) // 3 + 1
    wires: list[dict[float, list[str]]] = [{} for _ in range(rings)]
    beads: list[dict[float, list]] = [{} for _ in range(rings)]
    for i, parent in enumerate(parents):
        ring = depth[i] // 3
        thick = round(min(6.0, 1.0 + math.sqrt(load[i]) * 0.55) * 2) / 2
        if parent != -1:
            (ax, ay), (bx, by) = nodes[parent], nodes[i]
            wires[ring].setdefault(thick, []).append(f"M{ax:.4g} {ay:.4g}L{bx:.4g} {by:.4g}")
        beads[ring].setdefault(7.5 if i in tips else thick + 3, []).append(nodes[i])
    tree = "".join(
        f'<g class="grow" style="animation-delay:{ring * 0.11:.2f}s">'
        + "".join(f'<path d="{"".join(d)}" stroke="#8A8A8A" stroke-width="{w}"/>' for w, d in wires[ring].items())
        + "".join(f'<path d="{dots(d)}" stroke="#fff" stroke-width="{w}"/>' for w, d in beads[ring].items())
        + "</g>"
        for ring in range(rings)
    )

    # Impulses start at the tips and run down the real branches into the cell body.
    impulses = []
    for index, tip in enumerate(rand.sample([t for t in tips if depth[t] > 8], 24)):
        walk = [tip]
        while parents[walk[-1]] != -1:
            walk.append(parents[walk[-1]])
        path = "M" + "L".join(f"{nodes[i][0]:.4g} {nodes[i][1]:.4g}" for i in walk)
        impulses.append(signal(path, "fire", 2.4, f' style="animation-delay:{2 + index * 0.25:.2f}s"'))

    # Cell body: a turning globe of nodes. Each node swings side to side on a sine; its brightness,
    # a quarter turn behind, says whether it is on the near or the far side.
    spin, globe = 16.0, []
    count = 110
    for k in range(count):
        level = 1 - 2 * (k + 0.5) / count
        reach = math.sqrt(1 - level * level) * SOMA_R
        turn = (k * 2.39996) % math.tau
        globe.append(
            f'<g class="near" style="animation-delay:{-(turn + math.pi / 2) / math.tau * spin:.2f}s">'
            f'<path class="spin" d="M0 {level * SOMA_R:.1f}h0" style="--r:{reach:.1f}px;'
            f'transform:translateX({-math.cos(turn) * reach:.1f}px);animation-delay:{-turn / math.tau * spin:.2f}s"/></g>'
        )

    # Eight fibres leave the cell body as one axon, pass under the words and enter the network panel.
    cord, sends = [], []
    for index in range(-1, len(SKILLS)):  # -1 carries on past the network, down the page
        x0, x1, y1 = SOMA[0] - 14 + index * 4, fibre_x(index), height - 34 + index * 3
        y0 = SOMA[1] + math.sqrt(SOMA_R**2 - (x0 - SOMA[0])**2)
        path = f"M{x0:.1f} {y0:.1f}V{y1 - 40:.1f}Q{x0:.1f} {y1:.1f} {x0 - 40:.1f} {y1:.1f}H{x1 + 26:.1f}Q{x1:.1f} {y1:.1f} {x1:.1f} {height}"
        cord.append(path)
        if index >= 0:
            sends.append(signal(path, "send", 2.4, f' style="animation-delay:{index * BEAT - cycle * 0.1:.2f}s"'))

    css = f"""    .grow {{ animation: grow .7s ease-out both; }}
    @keyframes grow {{ from {{ opacity: 0; }} }}
    .fire {{ stroke-dasharray: .14 2; animation: fire 6s linear infinite; }}
    @keyframes fire {{ 0% {{ stroke-dashoffset: .14; opacity: 0; }} 2%,24% {{ opacity: 1; }} 26%,100% {{ stroke-dashoffset: -1; opacity: 0; }} }}
    .send {{ stroke-dasharray: .07 2; animation: send {cycle}s linear infinite; }}
    @keyframes send {{ 0% {{ stroke-dashoffset: .07; opacity: 1; }} 10% {{ stroke-dashoffset: -1; opacity: 1; }} 10.1%,100% {{ stroke-dashoffset: -1; opacity: 0; }} }}
    .spin {{ animation: spin {spin / 2}s cubic-bezier(.37,0,.63,1) infinite alternate; }}
    @keyframes spin {{ from {{ transform: translateX(calc(var(--r) * -1)); }} to {{ transform: translateX(var(--r)); }} }}
    .near {{ animation: near {spin / 2}s cubic-bezier(.37,0,.63,1) infinite alternate; }}
    @keyframes near {{ from {{ opacity: .22; }} to {{ opacity: 1; }} }}
    .core {{ transform-origin: {SOMA[0]}px {SOMA[1]}px; animation: core {BEAT}s ease-out {BEAT - cycle * 0.1:.2f}s infinite; }}
    @keyframes core {{ 0% {{ transform: scale(1.5); }} 60%,100% {{ transform: scale(1); }} }}
    .strike {{ animation: strike .5s 1.2s cubic-bezier(.6,0,.2,1) both; }}
    @keyframes strike {{ from {{ stroke-dashoffset: 1; }} }}"""
    body = f"""  <defs><radialGradient id="core"><stop offset="0" stop-color="{ORANGE}"/><stop offset=".3" stop-color="{ORANGE}" stop-opacity=".5"/><stop offset="1" stop-color="{ORANGE}" stop-opacity="0"/></radialGradient></defs>
  <g fill="none" stroke-linecap="round">{tree}</g>
  <path d="{''.join(cord)}" fill="none" stroke="#5A5A5A" stroke-width="1.6"/>
  {''.join(impulses)}
  {''.join(sends)}
  <circle cx="{SOMA[0]}" cy="{SOMA[1]}" r="{SOMA_R + 5}" fill="{BG}" stroke="#6A6A6A" stroke-width="1.5"/>
  <circle class="core" cx="{SOMA[0]}" cy="{SOMA[1]}" r="40" fill="url(#core)"/>
  <g transform="translate({SOMA[0]} {SOMA[1]})" fill="none" stroke="#fff" stroke-width="4.6" stroke-linecap="round">{''.join(globe)}</g>

  <g transform="translate(40 40)" fill="none" stroke-width="3.2"><path d="M8 44V8L44 44V8" stroke="{ORANGE}"/><path d="{dots([(8, 44), (8, 8), (44, 44), (44, 8)])}" stroke="#fff" stroke-width="13" stroke-linecap="round"/></g>
  <text x="112" y="80" font-size="34">Nine</text>
  <text x="40" y="244" font-size="80" letter-spacing="-2">From</text>
  <text x="40" y="332" font-size="80" letter-spacing="-2" style="fill:#777">AI slop</text>
  <path class="strike" pathLength="1" stroke-dasharray="1" d="M34 308H298" stroke="#fff" stroke-width="5"/>
  <text x="40" y="420" font-size="80" letter-spacing="-2">to <tspan fill="{ORANGE}">AI systems.</tspan></text>
  <text x="42" y="494" font-size="27">Natthanarong Tiangjit</text>
  <text x="42" y="530" class="mono" font-size="19" style="fill:{SOFT}">AI agent engineer, Bangkok</text>"""
    svg("hero.svg", width, height, "A neuron firing. Nine Natthanarong Tiangjit, AI agent engineer in Bangkok. From AI slop to AI systems.", css, body)


# --- network: skills wired to the projects that prove them ---------------------

PROJECTS = {
    "saas": "Brokerage partner platform",
    "sec": "Security AI at Cynclair",
    "rag": "Enterprise RAG chatbot",
    "nrag": "NRAG",
    "agentopia": "Agentopia",
    "onedegree": "OneDegree",
    "plc": "PLC energy robot",
    "pothole": "Pothole detection",
    "pixiebox": "PIXIEBOX",
    "functions": "functions.codes",
}
# The same skill-to-project links as whoisnine.com (app/content.ts).
SKILLS = [
    ("AI agents & RAG", ["sec", "saas", "rag", "nrag", "agentopia"]),
    ("System & data design", ["saas", "sec", "onedegree"]),
    ("Security", ["saas", "sec", "agentopia"]),
    ("Infrastructure", ["saas", "sec", "onedegree", "pixiebox", "functions"]),
    ("Integration", ["saas", "plc", "pixiebox"]),
    ("Full-stack products", ["saas", "onedegree", "pixiebox", "functions"]),
    ("Robotics & vision", ["plc", "pothole"]),
    ("Creative product thinking", ["onedegree", "pixiebox", "functions"]),
]
BEAT = 1.5  # seconds each skill holds the signal


def network() -> None:
    width, height, cycle = 1000, NETWORK_H, BEAT * len(SKILLS)
    spine_css, axon = spine(0, height)
    skill_y = [96 + index * 74 for index in range(len(SKILLS))]
    project_y = {key: 66 + index * 64 for index, key in enumerate(PROJECTS)}
    out_x, in_x = 436, 640

    wires, live, marks = [], [], []
    for index, (skill, proves) in enumerate(SKILLS):
        y, x = skill_y[index], fibre_x(index)
        delay = f' style="animation-delay:{index * BEAT:.2f}s"'
        fibre = f"M{x} 0V{y - 24}Q{x} {y} {x + 24} {y}H96"
        wires.append(fibre)
        live.append(signal(fibre, "in", 2, delay))
        for project in proves:
            target = project_y[project]
            wire = f"M{out_x} {y}C{out_x + 110} {y} {in_x - 110} {target} {in_x} {target}"
            wires.append(wire)
            live.append(f'<path class="hot" d="{wire}"{delay}/>' + signal(wire, "across", 2.6, delay))
            marks.append(f'<circle class="land" cx="{in_x}" cy="{target}" r="9"{delay}/>')
        marks.append(
            f'<circle cx="96" cy="{y}" r="6" fill="#fff"/><circle cx="{out_x}" cy="{y}" r="5" fill="#fff"/>'
            f'<circle class="glow" cx="96" cy="{y}" r="9"{delay}/>'
            f'<text x="118" y="{y + 8}" font-size="24">{html.escape(skill)}</text>'
            f'<text class="glow" x="118" y="{y + 8}" font-size="24"{delay}>{html.escape(skill)}</text>'
        )
    for key, label in PROJECTS.items():
        y = project_y[key]
        marks.insert(0, f'<circle cx="{in_x}" cy="{y}" r="6" fill="#fff"/>')
        marks.append(f'<text x="{in_x + 22}" y="{y + 8}" font-size="24">{html.escape(label)}</text>')

    css = f"""    .in, .across {{ stroke-dasharray: .3 2; animation: {cycle}s linear infinite; }}
    .in {{ animation-name: in; }} .across {{ animation-name: across; }}
    .hot {{ fill: none; stroke: {ORANGE}; stroke-width: 1.6; opacity: 0; animation: hot {cycle}s linear infinite; }}
    .glow, .land {{ fill: {ORANGE}; opacity: 0; animation: glow {cycle}s linear infinite; }}
    .land {{ animation-name: land; }}
    @keyframes in {{ 0% {{ stroke-dashoffset: .3; opacity: 1; }} 3% {{ stroke-dashoffset: -1; opacity: 1; }} 3.1%,100% {{ stroke-dashoffset: -1; opacity: 0; }} }}
    @keyframes glow {{ 0%,2.4% {{ opacity: 0; }} 3.2%,12% {{ opacity: 1; }} 15%,100% {{ opacity: 0; }} }}
    @keyframes across {{ 0%,3.4% {{ stroke-dashoffset: .3; opacity: 0; }} 3.5% {{ stroke-dashoffset: .3; opacity: 1; }} 8% {{ stroke-dashoffset: -1; opacity: 1; }} 8.1%,100% {{ stroke-dashoffset: -1; opacity: 0; }} }}
    @keyframes hot {{ 0%,4% {{ opacity: 0; }} 8%,12% {{ opacity: .75; }} 15%,100% {{ opacity: 0; }} }}
    @keyframes land {{ 0%,6.6% {{ opacity: 0; }} 7.6%,12% {{ opacity: 1; }} 15%,100% {{ opacity: 0; }} }}"""
    body = f"""  <path d="{''.join(wires)}" fill="none" stroke="#4A4A4A" stroke-width="1.6"/>
  {axon}
  {''.join(live)}
  {''.join(marks)}"""
    svg("network.svg", width, height, "A neural network wiring each skill to the projects that prove it", spine_css + "\n" + css, body)


# --- year: contributions as a spike train --------------------------------------

DIGITS = {
    "0": "01110 10001 10011 10101 11001 10001 01110", "1": "00100 01100 00100 00100 00100 00100 01110",
    "2": "01110 10001 00001 00110 01000 10000 11111", "3": "01110 10001 00001 00110 00001 10001 01110",
    "4": "00010 00110 01010 10010 11111 00010 00010", "5": "11111 10000 11110 00001 00001 10001 01110",
    "6": "00110 01000 10000 11110 10001 10001 01110", "7": "11111 00001 00010 00100 01000 01000 01000",
    "8": "01110 10001 10001 01110 10001 10001 01110", "9": "01110 10001 10001 01111 00001 00010 01100",
    ",": "00 00 00 00 00 01 01 10",
}


def year(data: dict) -> None:
    daily, start = data["daily"], datetime.date.fromisoformat(data["start"])
    width, height, left, right, base = 1000, YEAR_H, 84, 956, 380
    peak = max(daily) or 1
    step = (right - left) / len(daily)

    number, cursor, pitch = [], 88.0, 11
    for char in f"{data['total']:,}":
        rows = DIGITS[char].split()
        number += [(cursor + c * pitch, 52 + r * pitch) for r, row in enumerate(rows) for c, on in enumerate(row) if on == "1"]
        cursor += (len(rows[0]) + 1) * pitch

    # A neuron at rest, firing once per day: up, a small undershoot, back to rest.
    trace, tips = [f"M{left} {base}"], []
    for index, count in enumerate(daily):
        x = left + index * step
        if count:
            rise = math.sqrt(count / peak) * 170
            trace.append(f"L{x + step * 0.2:.1f} {base}L{x + step * 0.5:.1f} {base - rise:.1f}L{x + step * 0.8:.1f} {base + min(9, rise * 0.09):.1f}L{x + step:.1f} {base}")
            tips.append((count, x + step * 0.5, base - rise))
    trace.append(f"L{right} {base}")
    path = "".join(trace)

    months = []
    for index in range(len(daily)):
        day = start + datetime.timedelta(days=index)
        x = left + index * step
        if day.day == 1 and x < right - 40:
            months.append(f'<path d="M{x:.1f} {base + 20}v8" stroke="{SOFT}" stroke-width="2"/><text x="{x:.1f}" y="{base + 54}" class="mono" font-size="19" style="fill:{SOFT}">{MONTH_LABELS[day.month - 1].title()}</text>')

    markers = ""
    if tips:
        _, x, y = max(tips)
        markers = f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{ORANGE}"/><text x="{x - 16:.1f}" y="{y + 7:.1f}" font-size="26" text-anchor="end" style="fill:{ORANGE}">{peak} in a day</text>'

    spine_css, axon = spine(NETWORK_H + LEDE_H + len(CARDS) * CARD_H, height)
    css = spine_css + """
    .scan { stroke-dasharray: .05 2; animation: scan 9s linear infinite; }
    @keyframes scan { 0% { stroke-dashoffset: .05; opacity: 1; } 88% { stroke-dashoffset: -1; opacity: 1; } 89%,100% { stroke-dashoffset: -1; opacity: 0; } }"""
    body = f"""  <path d="{dots(number)}" fill="none" stroke="#fff" stroke-width="8.4" stroke-linecap="round"/>
  <text x="{cursor + 16:.0f}" y="92" font-size="28">contributions in the last year</text>
  <text x="{cursor + 16:.0f}" y="124" class="mono" font-size="19" style="fill:{SOFT}">{data['active_days']} active days, {data['longest_streak']} in a row</text>
  {axon}
  <path d="{path}" fill="none" stroke="{INK}" stroke-width="1.5" stroke-linejoin="round"/>
  {signal(path, "scan", 2.4)}
  {markers}
  {''.join(months)}"""
    svg("year.svg", width, height, f"{data['total']:,} contributions in the last year, drawn as a neuron's spike train with one spike per day", css, body)


def key(name: str, label: str, solid: bool = False) -> None:
    fill, ink, edge = (INK, BG, INK) if solid else (BG, INK, "#5A5A5A")
    body = f"""  <rect x="1.5" y="1.5" width="317" height="77" fill="{fill}" stroke="{edge}" stroke-width="3"/>
  <text x="24" y="48" class="mono" font-size="23" style="fill:{ink}">{label}</text>
  <path d="M276 50l20 -20M280 30h16v16" fill="none" stroke="{ORANGE}" stroke-width="3.4"/>"""
    svg(f"key-{name}.svg", 320, 80, label, "", body)


def main() -> None:
    data = load_data()
    hero()
    network()
    lede()
    for index in range(len(CARDS)):
        card(index)
    career()
    year(data)
    key("site", "whoisnine.com", solid=True)
    key("email", "Email me")
    key("linkedin", "LinkedIn")


if __name__ == "__main__":
    main()
