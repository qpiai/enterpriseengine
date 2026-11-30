"""Draw the README's animated SVGs. The fork curves come from docs/examples/fork_tank.py."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "docs/examples"))
from fork_tank import experiment  # noqa: E402

BG, PANEL, LINE, INK, MUTED = "#0d1117", "#161b22", "#30363d", "#f0f6fc", "#9aa7b4"
GREEN, RED, BLUE = "#76b900", "#ff7b72", "#79c0ff"
FONT = "font-family='ui-sans-serif,system-ui,Segoe UI,Helvetica,Arial,sans-serif'"


def text(x, y, s, size=15, fill=INK, anchor="start", extra=""):
    return f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' text-anchor='{anchor}' {extra}>{s}</text>"


def svg(width, height, title, style, body):
    return (
        f"<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 {width} {height}' role='img' {FONT}><title>{title}</title>"
        f"<style>{style}@media(prefers-reduced-motion:reduce){{*{{animation:none!important}}.dot{{display:none}}}}</style>"
        f"<rect width='{width}' height='{height}' rx='14' fill='{BG}'/>{''.join(body)}</svg>\n"
    )


def fork():
    data = experiment()
    x0, x1, y0, y1 = 70, 650, 130, 390
    low, high = 55, 82
    px = lambda m: round(x0 + (x1 - x0) * m / 600, 1)  # noqa: E731
    py = lambda t: round(y1 - (y1 - y0) * (t - low) / (high - low), 1)  # noqa: E731
    path = lambda pts: "M" + " L".join(f"{px(m)} {py(t)}" for m, t, _ in pts)  # noqa: E731
    last, at = data["shared"][-1], data["alarm"]["detected_at"]
    out = [
        text(40, 48, "One history, two decisions", 26, extra="font-weight='600'"),
        text(
            40,
            78,
            "Steam fails, the tank alarms, and the engine forks. Each branch gets a different operator.",
            16,
            MUTED,
        ),
        text(x0, 112, "Tank temperature, °C", 13, MUTED),
    ]
    for t in (60, 70, 80):
        out += [f"<path d='M{x0} {py(t)}H{x1}' stroke='{LINE}'/>", text(x0 - 10, py(t) + 5, t, 13, MUTED, "end")]
    for m in (0, 200, 400, 600):
        out.append(text(px(m), y1 + 24, f"{m} min", 13, MUTED, "middle"))
    out.append(f"<path d='M{px(at)} {y0}V{y1}' stroke='{MUTED}' stroke-dasharray='4 5'/>")
    out.append(text(px(at) + 8, y0 + 8, f"fork at minute {at}", 13, MUTED))
    out.append(
        f"<path class='a' pathLength='100' d='{path(data['shared'])}' fill='none' stroke='{INK}' stroke-width='3'/>"
    )
    for (name, color, label), y in zip(
        (("pause", GREEN, "Slow the feed"), ("continue", RED, "Change nothing")), (120, 260), strict=True
    ):
        b = data["branches"][name]
        out.append(
            f"<path class='b' pathLength='100' d='{path([last, *b['points']])}' fill='none' stroke='{color}' stroke-width='3'/>"
        )
        verdict = "released" if b["purity_L2"] >= 96 else "on hold"
        out.append(
            f"<g class='c'><rect x='680' y='{y}' width='280' height='122' rx='10' fill='{PANEL}' stroke='{color}'/>"
        )
        out.append(text(698, y + 30, label, 18, color, extra="font-weight='600'"))
        out.append(text(698, y + 56, f"Lot L2 purity {b['purity_L2']:.2f}% (needs 96%)", 14))
        out.append(text(698, y + 80, f"Lot L2 {verdict}", 14))
        out.append(text(698, y + 104, f"Order of 100: {b['short']} units short", 14) + "</g>")
    style = (
        ".a,.b{stroke-dasharray:100}.a{animation:a 12s linear -8s infinite}.b{animation:b 12s linear -8s infinite}"
        ".c{animation:c 12s linear -8s infinite}"
        "@keyframes a{0%{stroke-dashoffset:100}14%,100%{stroke-dashoffset:0}}"
        "@keyframes b{0%,16%{stroke-dashoffset:100}55%,100%{stroke-dashoffset:0}}"
        "@keyframes c{0%,54%{opacity:0}60%,96%{opacity:1}100%{opacity:1}}"
    )
    title = "A tank simulation forked at its alarm: slowing the feed fills the order, changing nothing leaves it short"
    return svg(1000, 440, title, style, out)


def architecture():
    out = [
        text(40, 48, "How a company runs", 26, extra="font-weight='600'"),
        text(
            40,
            78,
            "Records trigger people. People act in real software. Those actions become the next records.",
            16,
            MUTED,
        ),
    ]

    def box(x, y, w, h, head, sub, color=LINE):
        out.append(
            f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='10' fill='{PANEL}' stroke='{color}' stroke-width='1.5'/>"
        )
        out.append(text(x + w / 2, y + (30 if sub else h / 2 + 6), head, 16, INK, "middle", "font-weight='600'"))
        for i, s in enumerate(sub):
            out.append(text(x + w / 2, y + 54 + i * 20, s, 13, MUTED, "middle"))

    def flow(d, delay, color=GREEN):
        out.append(f"<path d='{d}' fill='none' stroke='{LINE}' stroke-width='2'/>")
        out.append(
            f"<circle class='dot' r='5' fill='{color}'><animateMotion dur='3s' begin='{delay - 3:.1f}s' "
            f"repeatCount='indefinite' path='{d}'/></circle>"
        )

    flow("M220 170H270", 0)
    flow("M450 170H500", 0.5)
    flow("M680 170H730", 1)
    flow("M820 225V290", 1.5)
    for i, x in enumerate((119, 271, 423, 575, 727, 879)):
        flow(f"M820 290H{x}V330", 1.8 + i * 0.1, BLUE)
    flow("M500 420V470", 2.6, BLUE)
    flow("M400 515H20V170H40", 0.8)
    box(40, 115, 180, 110, "Shared clock", ["Shifts, queues", "and physical plant"], GREEN)
    box(270, 115, 180, 110, "Case", ["A record needs", "someone's attention"])
    box(500, 115, 180, 110, "Decision", ["Policy and code,", "or the role's model"])
    box(730, 115, 180, 110, "Authority", ["Limits, evidence,", "stock and timing"])
    names = [
        ("ERPNext", "Orders, stock, cash"), ("QMS", "Inspections, lots"), ("InvenTree", "Design changes"),
        ("Odoo", "Factory work"), ("Gitea", "Service tickets"), ("Mail + Matrix", "Messages"),
    ]  # fmt: skip
    for i, (name, sub) in enumerate(names):
        box(50 + i * 152, 330, 138, 78, name, [sub], BLUE)
    out.append(f"<path d='M50 420H948' stroke='{LINE}' stroke-width='2'/>")
    box(400, 470, 200, 90, "Records and lake", ["Read back, then collected"])
    out.append(text(40, 590, "Role actions are read back from the application after they are written.", 14, MUTED))
    title = "Clock opens cases, roles decide, authority checks run, real software is written, records feed back"
    return svg(1000, 615, title, "", out)


if __name__ == "__main__":
    for name, draw in (("fork", fork), ("architecture", architecture)):
        (ROOT / f"docs/assets/{name}.svg").write_text(draw())
