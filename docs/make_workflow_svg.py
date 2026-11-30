"""Draw the README's workflow chart as two SVGs, one per GitHub theme.

    python3 docs/make_workflow_svg.py      -> docs/workflow-light.svg, docs/workflow-dark.svg

Hand-drawn rather than Mermaid so every box has the same size and every arrow a clear target.
"""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"

THEMES = {
    "light": dict(
        text="#1f2328", muted="#59636e", line="#818b98", group="#d1d9e0", stage="#1f2328", badge="#1f2328", badge_ink="#ffffff",
        add=("#ddf4ff", "#0969da", "#0a3069"), hub=("#ffebe9", "#cf222e", "#82071e"),
        work=("#fbefff", "#8250df", "#3e1f79"), gate=("#fff8c5", "#bf8700", "#4d2d00"),
        you=("#dafbe1", "#1a7f37", "#044f1e")),
    "dark": dict(
        text="#f0f6fc", muted="#9198a1", line="#656c76", group="#3d444d", stage="#f0f6fc", badge="#f0f6fc", badge_ink="#0d1117",
        add=("#0c2d4a", "#4493f8", "#cae8ff"), hub=("#42181c", "#f85149", "#ffdcd7"),
        work=("#2b1d4a", "#ab7df8", "#ecd8ff"), gate=("#3a2c08", "#d29922", "#fff0b3"),
        you=("#0f3420", "#3fb950", "#c6f6d5")),
}

W, H = 1000, 340
CY = 170  # the chart's centre line


def box(x, y, w, h, colours, title, sub=None, bold=True):
    fill, stroke, ink = colours
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>']
    cx = x + w / 2
    if sub:
        out.append(f'<text x="{cx}" y="{y + h / 2 - 3}" fill="{ink}" font-size="14" font-weight="{600 if bold else 400}" text-anchor="middle">{title}</text>')
        out.append(f'<text x="{cx}" y="{y + h / 2 + 14}" fill="{ink}" font-size="12" opacity="0.85" text-anchor="middle">{sub}</text>')
    else:
        out.append(f'<text x="{cx}" y="{y + h / 2 + 5}" fill="{ink}" font-size="14" font-weight="{600 if bold else 400}" text-anchor="middle">{title}</text>')
    return out


def arrow(d, t, label=None, lx=0, ly=0):
    out = [f'<path d="{d}" fill="none" stroke="{t["line"]}" stroke-width="1.6" marker-end="url(#head)"/>']
    if label:
        out.append(f'<text x="{lx}" y="{ly}" fill="{t["muted"]}" font-size="12" text-anchor="middle">{label}</text>')
    return out


def group(x, y, w, h, n, title, t):
    """A dashed stage box with a numbered badge and its title above it, centred together."""
    cx = x + w / 2
    tw = len(title) * 7.4  # about the width of 13 px semibold text
    bx = cx - (tw + 26) / 2 + 10  # the badge's centre; badge, gap and title together are centred
    return [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="none" stroke="{t["group"]}" stroke-width="1.2" stroke-dasharray="5 4"/>',
            f'<circle cx="{bx}" cy="{y - 17}" r="10" fill="{t["badge"]}"/>',
            f'<text x="{bx}" y="{y - 13}" fill="{t["badge_ink"]}" font-size="12" font-weight="700" text-anchor="middle">{n}</text>',
            f'<text x="{bx + 16}" y="{y - 12.5}" fill="{t["stage"]}" font-size="13" font-weight="600">{title}</text>']


def svg(t):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}">',
         '<defs><marker id="head" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
         f'<path d="M0,0 L10,5 L0,10 z" fill="{t["line"]}"/></marker></defs>']

    # 1  Add work: three equal boxes.
    o += group(20, 58, 180, 224, "1", "Add work", t)
    for i, (title, sub) in enumerate((("Bug hunt", "finds bugs"), ("Literature", "papers → ideas"), ("You", "your own items"))):
        o += box(40, 74 + i * 66, 140, 50, t["add"], title, sub)

    # The backlog, as a cylinder.
    fill, stroke, ink = t["hub"]
    x0, x1, top, bot, ry = 250, 400, CY - 46, CY + 46, 12
    o += [f'<path d="M{x0},{top} L{x0},{bot} A{(x1 - x0) / 2},{ry} 0 0 0 {x1},{bot} L{x1},{top}" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>',
          f'<ellipse cx="{(x0 + x1) / 2}" cy="{top}" rx="{(x1 - x0) / 2}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>',
          f'<text x="{(x0 + x1) / 2}" y="{CY + 4}" fill="{ink}" font-size="16" font-weight="700" text-anchor="middle">Backlog</text>',
          f'<text x="{(x0 + x1) / 2}" y="{CY + 24}" fill="{ink}" font-size="12" opacity="0.85" text-anchor="middle">one ranked list</text>']
    for i in range(3):
        y = 99 + i * 66
        o += arrow(f"M180,{y} C215,{y} 215,{CY} {x0 - 2},{CY}", t)

    # 2  Overnight: two agents in parallel.
    o += group(450, 58, 200, 224, "2", "Work overnight", t)
    for i, y in enumerate((92, 196)):
        o += box(470, y - 30, 160, 60, t["work"], f"Agent {i + 1}", "one task, own branch")
        o += arrow(f"M{x1},{CY} C425,{CY} 435,{y} 468,{y}", t)

    # 3  The verify gate.
    gx, gr = 735, 50
    o += group(672, 58, 126, 224, "3", "Check", t)
    fill, stroke, ink = t["gate"]
    o += [f'<path d="M{gx},{CY - gr} L{gx + gr},{CY} L{gx},{CY + gr} L{gx - gr},{CY} z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>',
          f'<text x="{gx}" y="{CY - 2}" fill="{ink}" font-size="14" font-weight="600" text-anchor="middle">verify</text>',
          f'<text x="{gx}" y="{CY + 15}" fill="{ink}" font-size="12" text-anchor="middle">passes?</text>']
    for y in (92, 196):
        o += arrow(f"M630,{y} C670,{y} 670,{CY} {gx - gr - 2},{CY}", t)
    # No: back to work, under the chart.
    o += arrow(f"M{gx},{CY + gr} C{gx},{H - 14} 550,{H - 14} 550,{196 + 32}", t, "no: back to work", 650, H - 20)

    # 4  Morning: report, then you.
    o += group(820, 58, 160, 224, "4", "Review", t)
    o += box(835, CY - 66, 130, 50, t["you"], "Report", "HTML, phone too")
    o += box(835, CY + 16, 130, 50, t["you"], "You pick", "agent merges")
    o += arrow(f"M{gx + gr},{CY} C805,{CY} 805,{CY - 41} 833,{CY - 41}", t, "yes", 810, CY + 20)
    o += arrow(f"M900,{CY - 16} L900,{CY + 14}", t)

    o.append('</svg>')
    return "\n".join(o) + "\n"


for name, theme in THEMES.items():
    with open(os.path.join(HERE, f"workflow-{name}.svg"), "w") as f:
        f.write(svg(theme))
print("wrote docs/workflow-light.svg and docs/workflow-dark.svg")
