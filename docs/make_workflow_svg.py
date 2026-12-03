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

# Drawn for GitHub's README column (about 650 px wide), so the text stays readable when scaled.
W, H = 758, 282
CY = 150  # the chart's centre line
TOP, GH = 54, 192  # the stage boxes' top edge and height


def box(x, y, w, h, colours, title, sub=None):
    fill, stroke, ink = colours
    cx = x + w / 2
    out = [f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>']
    if sub:
        out.append(f'<text x="{cx}" y="{y + h / 2 - 2}" fill="{ink}" font-size="15" font-weight="600" text-anchor="middle">{title}</text>')
        out.append(f'<text x="{cx}" y="{y + h / 2 + 15}" fill="{ink}" font-size="12.5" opacity="0.85" text-anchor="middle">{sub}</text>')
    else:
        out.append(f'<text x="{cx}" y="{y + h / 2 + 5}" fill="{ink}" font-size="15" font-weight="600" text-anchor="middle">{title}</text>')
    return out


def arrow(d, t, head=True):
    """A connector. Every path that carries a head ends in a straight piece, so the head points into its box."""
    end = ' marker-end="url(#head)"' if head else ''
    return [f'<path d="{d}" fill="none" stroke="{t["line"]}" stroke-width="1.6" stroke-linecap="round"{end}/>']


def bend(x0, y0, x1, y1):
    """A smooth horizontal S-curve from (x0, y0) to (x1, y1)."""
    m = (x0 + x1) / 2
    return f"M{x0},{y0} C{m},{y0} {m},{y1} {x1},{y1}"


def group(x, w, n, title, t):
    """A dashed stage box with a numbered badge and its title above it, centred together."""
    cx = x + w / 2
    tw = len(title) * 7.9  # about the width of 14 px semibold text
    bx = cx - (tw + 26) / 2 + 10
    return [f'<rect x="{x}" y="{TOP}" width="{w}" height="{GH}" rx="14" fill="none" stroke="{t["group"]}" stroke-width="1.2" stroke-dasharray="5 4"/>',
            f'<circle cx="{bx}" cy="{TOP - 20}" r="10.5" fill="{t["badge"]}"/>',
            f'<text x="{bx}" y="{TOP - 15.5}" fill="{t["badge_ink"]}" font-size="12.5" font-weight="700" text-anchor="middle">{n}</text>',
            f'<text x="{bx + 17}" y="{TOP - 15}" fill="{t["stage"]}" font-size="14" font-weight="600">{title}</text>']


def svg(t):
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="{FONT}">',
         '<defs><marker id="head" viewBox="0 0 10 10" refX="10" refY="5" markerUnits="userSpaceOnUse" markerWidth="10" markerHeight="10" orient="auto">'
         f'<path d="M0,1 L10,5 L0,9 L2.2,5 z" fill="{t["line"]}"/></marker></defs>']

    # 1  Add work: three equal boxes.
    o += group(4, 156, "1", "Add work", t)
    rows = (CY - 60, CY, CY + 60)
    for y, (title, sub) in zip(rows, (("Bug hunt", "finds bugs"), ("Literature", "papers → ideas"), ("You", "your own items"))):
        o += box(17, y - 24, 130, 48, t["add"], title, sub)

    # The backlog, as a cylinder.
    fill, stroke, ink = t["hub"]
    x0, x1, top, bot, ry = 186, 298, CY - 42, CY + 42, 11
    cx = (x0 + x1) / 2
    o += [f'<path d="M{x0},{top} L{x0},{bot} A{(x1 - x0) / 2},{ry} 0 0 0 {x1},{bot} L{x1},{top}" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>',
          f'<ellipse cx="{cx}" cy="{top}" rx="{(x1 - x0) / 2}" ry="{ry}" fill="{fill}" stroke="{stroke}" stroke-width="2.4"/>',
          f'<text x="{cx}" y="{CY + 6}" fill="{ink}" font-size="17" font-weight="700" text-anchor="middle">Backlog</text>',
          f'<text x="{cx}" y="{CY + 25}" fill="{ink}" font-size="12.5" opacity="0.85" text-anchor="middle">one ranked list</text>']
    join = x0 - 14
    for y in rows:
        o += arrow(bend(147, y, join, CY), t, head=False)
    o += arrow(f"M{join},{CY} L{x0},{CY}", t)

    # 2  Overnight: two agents in parallel.
    o += group(322, 158, "2", "Work overnight", t)
    agents = (CY - 46, CY + 46)
    for i, y in enumerate(agents):
        o += box(332, y - 28, 138, 56, t["work"], f"Agent {i + 1}", "one task each")
        o += arrow(bend(x1, CY, 318, y) + f" L332,{y}", t)

    # 3  The verify gate.
    gx, gr = 542, 42
    fill, stroke, ink = t["gate"]
    o += group(492, 100, "3", "Check", t)
    o += [f'<path d="M{gx},{CY - gr} L{gx + gr},{CY} L{gx},{CY + gr} L{gx - gr},{CY} z" fill="{fill}" stroke="{stroke}" stroke-width="1.5"/>',
          f'<text x="{gx}" y="{CY - 1}" fill="{ink}" font-size="15" font-weight="600" text-anchor="middle">verify</text>',
          f'<text x="{gx}" y="{CY + 15}" fill="{ink}" font-size="12.5" text-anchor="middle">passes?</text>']
    gjoin = gx - gr - 12
    for y in agents:
        o += arrow(bend(470, y, gjoin, CY), t, head=False)
    o += arrow(f"M{gjoin},{CY} L{gx - gr},{CY}", t)
    # No: back to work, just under the stage boxes.
    o += arrow(f"M{gx},{CY + gr} C{gx},262 401,262 401,{agents[1] + 44} L401,{agents[1] + 28}", t)
    o.append(f'<text x="{(gx + 401) / 2}" y="{H - 8}" fill="{t["muted"]}" font-size="12.5" font-weight="600" text-anchor="middle">no: back to work</text>')

    # 4  Review: report, then you.
    o += group(604, 150, "4", "Review", t)
    # You pick, or /get-it-done takes each worker's own recommendation; either way an agent merges.
    o += box(617, CY - 87, 124, 46, t["you"], "Report", "HTML, phone too")
    o += box(617, CY - 23, 124, 46, t["you"], "You pick", "or /get-it-done")
    o += box(617, CY + 41, 124, 46, t["you"], "Merged", "agent merges")
    o += arrow(bend(gx + gr, CY, 605, CY - 64) + f" L617,{CY - 64}", t)
    o += arrow(f"M679,{CY - 41} L679,{CY - 23}", t)
    o += arrow(f"M679,{CY + 23} L679,{CY + 41}", t)

    o.append('</svg>')
    return "\n".join(o) + "\n"


for name, theme in THEMES.items():
    with open(os.path.join(HERE, f"workflow-{name}.svg"), "w") as f:
        f.write(svg(theme))
print("wrote docs/workflow-light.svg and docs/workflow-dark.svg")
