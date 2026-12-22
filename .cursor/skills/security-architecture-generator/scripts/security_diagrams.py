"""Generate security architecture diagrams (draw.io + Mermaid) from a JSON spec.

Derived from hlsa-generator's drawio_from_spec.py, with security notation added:
- groups may set "zone" (untrusted, third-party, edge, app, data, mgmt) to draw
  trust boundaries coloured by trust level, in both draw.io and Mermaid;
- node types "threat" (T-nn) and "control" (SC-nn) for threat/control maps.

Usage:
    python security_diagrams.py <spec.json> <output-dir>

The spec describes one or more diagrams. All of them are written to ONE
file, <output-dir>/<spec "file">.drawio, with one page (tab) per diagram in
the order given. The file opens in draw.io desktop, app.diagrams.net, or the
draw.io plugins for VS Code and IntelliJ; switch diagrams with the page tabs.
If the spec has no top-level "file", the spec's own file name is used.

The same diagrams are also written as Mermaid to <output-dir>/<file>.mermaid.md:
one heading and one ```mermaid block per page, in the same order and with the
same titles, ids and labels. Mermaid is plain text that renders on GitHub,
GitLab and most IDEs and that engineers and coding agents can read directly,
so it is the version to use for implementation work; draw.io is the version
to edit visually. Both come from the spec, so regenerate both after a change.

Two diagram kinds are supported:

1. "graph" (context, container, deployment, data-flow diagrams): nodes are
   placed on a grid by "layer" (column when direction is LR, row when TB) and
   "order" (position within the layer; decimals allowed). Groups are drawn as
   labelled boundaries around their member nodes (trust zones, VPCs, systems).

2. "sequence": participants become lifelines; messages are arrows drawn top
   to bottom in the order given. Set "reply": true for a dashed return arrow,
   "note" for a step annotation, and "alt" to start a labelled fragment band.

See the skill's references/diagram-spec.md for the schema, security notation and an example.
"""

import json
import sys
from pathlib import Path
from xml.sax.saxutils import escape

NODE_W, NODE_H = 180, 70
GAP_X, GAP_Y = 90, 60
MARGIN = 60
GROUP_PAD = 30
GROUP_LABEL_H = 26

STYLES = {
    "person": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "app": "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "service": "rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;",
    "ai": "rounded=1;whiteSpace=wrap;html=1;fillColor=#e1d5e7;strokeColor=#9673a6;",
    "datastore": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;size=12;fillColor=#fff2cc;strokeColor=#d6b656;",
    "queue": "shape=mxgraph.flowchart.delay;whiteSpace=wrap;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;direction=west;",
    "external": "rounded=0;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;fontColor=#333333;dashed=1;",
    "security": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;",
    "network": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f0f0f0;strokeColor=#999999;",
    "system": "rounded=1;whiteSpace=wrap;html=1;fillColor=#1ba1e2;strokeColor=#006EAF;fontColor=#ffffff;fontStyle=1;",
    "threat": "shape=hexagon;perimeter=hexagonPerimeter2;size=0.12;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontColor=#7a1f1c;fontStyle=1;",
    "control": "rounded=1;arcSize=40;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#2d7600;strokeWidth=2;fontColor=#1f4d00;",
}

# Trust-zone colours: a boundary's stroke shows how far its contents are trusted.
ZONES = {
    "untrusted": ("#b85450", "#fdf1f0", "Untrusted"),
    "third-party": ("#d79b00", "#fff8ec", "Third party"),
    "edge": ("#d6b656", "#fffbe6", "Edge / DMZ"),
    "app": ("#6c8ebf", "#f3f7fc", "Application (trusted)"),
    "data": ("#9673a6", "#f7f2fa", "Restricted data"),
    "mgmt": ("#666666", "#f5f5f5", "Management"),
}


def zone_style(g):
    z = g.get("zone")
    if not z:
        return ""
    if z not in ZONES:
        raise ValueError(f"group '{g['id']}': unknown zone '{z}' (use one of {sorted(ZONES)})")
    stroke, fill, _ = ZONES[z]
    return f"strokeColor={stroke};fillColor={fill};strokeWidth=2;fontColor={stroke};"
DEFAULT_TYPE = "service"
GROUP_STYLE = ("rounded=1;whiteSpace=wrap;html=1;fillColor=none;dashed=1;strokeColor=#666666;"
               "verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;container=0;")
EDGE_STYLE = "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;"
LEGEND_STYLE = "text;html=1;align=left;verticalAlign=top;whiteSpace=wrap;fontSize=11;fillColor=#ffffff;strokeColor=#cccccc;"


def attr(s):
    return escape(str(s), {'"': "&quot;", "\n": "&#xa;"})


def label_html(node):
    text = attr(node.get("label", node["id"]))
    tech = node.get("tech")
    if tech:
        text += "&lt;br&gt;&lt;font style=&quot;font-size:10px&quot;&gt;[" + attr(tech) + "]&lt;/font&gt;"
    return text


class Page:
    def __init__(self):
        self.cells = []
        self.n = 2

    def nid(self):
        self.n += 1
        return f"c{self.n}"

    def vertex(self, cid, value, style, x, y, w, h):
        self.cells.append(
            f'<mxCell id="{cid}" value="{value}" style="{style}" vertex="1" parent="1">'
            f'<mxGeometry x="{x:.0f}" y="{y:.0f}" width="{w:.0f}" height="{h:.0f}" as="geometry"/></mxCell>')

    def edge(self, value, style, src=None, tgt=None, sp=None, tp=None):
        cid = self.nid()
        s = f' source="{src}"' if src else ""
        t = f' target="{tgt}"' if tgt else ""
        pts = ""
        if sp:
            pts += f'<mxPoint x="{sp[0]:.0f}" y="{sp[1]:.0f}" as="sourcePoint"/>'
        if tp:
            pts += f'<mxPoint x="{tp[0]:.0f}" y="{tp[1]:.0f}" as="targetPoint"/>'
        self.cells.append(
            f'<mxCell id="{cid}" value="{value}" style="{style}" edge="1" parent="1"{s}{t}>'
            f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')

    def xml(self):
        return "".join(self.cells)


def build_graph(d):
    page = Page()
    lr = d.get("direction", "LR").upper() == "LR"
    nodes = d.get("nodes", [])
    ids = {n["id"] for n in nodes}
    if len(ids) != len(nodes):
        raise ValueError(f"diagram '{d['name']}': duplicate node ids")
    pos = {}
    for n in nodes:
        layer, order = float(n.get("layer", 0)), float(n.get("order", 0))
        if lr:
            x, y = MARGIN + layer * (NODE_W + GAP_X), MARGIN + order * (NODE_H + GAP_Y)
        else:
            x, y = MARGIN + order * (NODE_W + GAP_X), MARGIN + layer * (NODE_H + GAP_Y)
        pos[n["id"]] = (x + GROUP_PAD * 2, y + GROUP_PAD * 2 + GROUP_LABEL_H)

    # Groups: draw outer groups first so inner ones sit on top.
    groups = d.get("groups", [])
    gmap = {g["id"]: g for g in groups}

    def members(gid):
        direct = [n["id"] for n in nodes if n.get("group") == gid]
        for g in groups:
            if g.get("parent") == gid:
                direct += members(g["id"])
        return direct

    def depth(g):
        k, p = 0, g.get("parent")
        while p:
            k, p = k + 1, gmap[p].get("parent")
        return k

    def nest_level(gid):
        # how many group levels sit inside this group (for padding)
        kids = [g for g in groups if g.get("parent") == gid]
        return 0 if not kids else 1 + max(nest_level(k["id"]) for k in kids)

    for g in sorted(groups, key=depth):
        m = members(g["id"])
        if not m:
            continue
        pad = GROUP_PAD * (1 + nest_level(g["id"]) * 0.6)
        xs = [pos[i][0] for i in m]
        ys = [pos[i][1] for i in m]
        x0, y0 = min(xs) - pad, min(ys) - pad - GROUP_LABEL_H
        x1, y1 = max(xs) + NODE_W + pad, max(ys) + NODE_H + pad
        style = GROUP_STYLE + zone_style(g) + (g.get("style", ""))
        page.vertex(page.nid(), attr(g.get("label", g["id"])), style, x0, y0, x1 - x0, y1 - y0)

    cell_id = {}
    for n in nodes:
        cid = page.nid()
        cell_id[n["id"]] = cid
        t = n.get("type", DEFAULT_TYPE)
        if t not in STYLES:
            raise ValueError(f"diagram '{d['name']}': unknown node type '{t}' (use one of {sorted(STYLES)})")
        h = 60 if t == "person" else NODE_H
        w = 40 if t == "person" else NODE_W
        x, y = pos[n["id"]]
        if t == "person":
            x += (NODE_W - w) / 2
        page.vertex(cid, label_html(n), STYLES[t] + n.get("style", ""), x, y, w, h)

    for e in d.get("edges", []):
        for k in ("from", "to"):
            if e[k] not in cell_id:
                raise ValueError(f"diagram '{d['name']}': edge refers to unknown node '{e[k]}'")
        style = EDGE_STYLE + ("dashed=1;" if e.get("dashed") else "") + e.get("style", "")
        if e.get("both"):
            style += "startArrow=block;startFill=1;"
        page.edge(attr(e.get("label", "")), style, src=cell_id[e["from"]], tgt=cell_id[e["to"]])

    add_legend(page, d, pos)
    return page.xml()


def add_legend(page, d, pos):
    legend = d.get("legend")
    if not legend:
        return
    maxy = max((p[1] for p in pos.values()), default=0) + NODE_H + GROUP_PAD * 3
    text = "&lt;b&gt;Legend&lt;/b&gt;&lt;br&gt;" + "&lt;br&gt;".join(attr(l) for l in legend)
    page.vertex(page.nid(), text, LEGEND_STYLE, MARGIN, maxy, 420, 20 + 16 * len(legend))


def build_sequence(d):
    page = Page()
    parts = d["participants"]
    pid = {}
    col_w = NODE_W + 50
    head_y = MARGIN
    msgs = d.get("messages", [])
    step_h = 50
    # extra height for alt bands and notes
    total_steps = sum(2 if m.get("alt") else 1 for m in msgs)
    life_h = 80 + total_steps * step_h
    xcenter = {}
    for i, p in enumerate(parts):
        x = MARGIN + i * col_w
        t = p.get("type", DEFAULT_TYPE)
        style = STYLES.get(t, STYLES[DEFAULT_TYPE])
        if t == "person":
            style = STYLES["app"]
        cid = page.nid()
        pid[p["id"]] = cid
        page.vertex(cid, label_html(p), style, x, head_y, NODE_W, 50)
        xcenter[p["id"]] = x + NODE_W / 2
        page.edge("", "endArrow=none;dashed=1;html=1;strokeColor=#999999;",
                  sp=(x + NODE_W / 2, head_y + 50), tp=(x + NODE_W / 2, head_y + 50 + life_h))
    y = head_y + 50 + 40
    width = (len(parts) - 1) * col_w + NODE_W
    for i, m in enumerate(msgs, 1):
        for k in ("from", "to"):
            if m[k] not in xcenter:
                raise ValueError(f"diagram '{d['name']}': message refers to unknown participant '{m[k]}'")
        if m.get("alt"):
            page.vertex(page.nid(), attr(m["alt"]),
                        "rounded=0;html=1;fillColor=#fff2cc;strokeColor=#d6b656;align=left;spacingLeft=6;fontStyle=2;",
                        MARGIN - 10, y - 15, width + 20, 26)
            y += step_h
        num = f"{i}. " if d.get("numbered", True) else ""
        label = attr(num + m.get("label", ""))
        style = "html=1;endArrow=block;endFill=1;verticalAlign=bottom;"
        if m.get("reply"):
            style = "html=1;endArrow=open;dashed=1;verticalAlign=bottom;"
        x1, x2 = xcenter[m["from"]], xcenter[m["to"]]
        if x1 == x2:  # self call
            style += "edgeStyle=orthogonalEdgeStyle;"
            page.edge(label, style, sp=(x1, y - 10), tp=(x1, y + 10))
        else:
            page.edge(label, style, sp=(x1, y), tp=(x2, y))
        if m.get("note"):
            page.vertex(page.nid(), attr(m["note"]),
                        "shape=note;size=10;html=1;whiteSpace=wrap;fillColor=#ffffcc;strokeColor=#999999;fontSize=10;",
                        MARGIN + width + 20, y - 18, 220, 36)
        y += step_h
    return page.xml()


# ---------------------------------------------------------------- Mermaid ---

MM_SHAPES = {  # type -> (open, close)
    "person": ('(["', '"])'),
    "app": ('["', '"]'),
    "service": ('("', '")'),
    "ai": ('{{"', '"}}'),
    "datastore": ('[("', '")]'),
    "queue": ('>"', '"]'),
    "external": ('["', '"]'),
    "security": ('[["', '"]]'),
    "network": ('[/"', '"\\]'),
    "system": ('["', '"]'),
    "threat": ('{{"', '"}}'),
    "control": ('[/"', '"/]'),
}
MM_CLASSES = {
    "person": "fill:#dae8fc,stroke:#6c8ebf",
    "app": "fill:#dae8fc,stroke:#6c8ebf",
    "service": "fill:#d5e8d4,stroke:#82b366",
    "ai": "fill:#e1d5e7,stroke:#9673a6",
    "datastore": "fill:#fff2cc,stroke:#d6b656",
    "queue": "fill:#ffe6cc,stroke:#d79b00",
    "external": "fill:#f5f5f5,stroke:#666666,stroke-dasharray:5 5,color:#333333",
    "security": "fill:#f8cecc,stroke:#b85450",
    "network": "fill:#f0f0f0,stroke:#999999",
    "system": "fill:#1ba1e2,stroke:#006EAF,color:#ffffff,font-weight:bold",
    "threat": "fill:#f8cecc,stroke:#b85450,color:#7a1f1c,font-weight:bold",
    "control": "fill:#d5e8d4,stroke:#2d7600,color:#1f4d00",
}


def mm_id(raw):
    out = "".join(c if c.isalnum() or c == "_" else "_" for c in str(raw))
    if not out or not out[0].isalpha():
        out = "n_" + out
    if out.lower() in ("end", "graph", "subgraph", "flowchart", "class", "style", "click", "default"):
        out += "_"
    return out


def mm_text(t):
    """Quote-safe Mermaid label text (used inside "...")."""
    return (str(t).replace('"', "#quot;")
            .replace("<", "&lt;").replace(">", "&gt;").replace("\n", "<br/>"))


def mm_seq_text(t):
    """Sequence-diagram text: no quotes available, so escape separators."""
    return (str(t).replace(";", "#59;")
            .replace("\n", "<br/>"))


def mermaid_graph(d):
    lines = [f'flowchart {"LR" if d.get("direction", "LR").upper() == "LR" else "TB"}']
    nodes, groups = d.get("nodes", []), d.get("groups", [])
    ids = {n["id"]: mm_id(n["id"]) for n in nodes}
    gids = {g["id"]: mm_id("g_" + g["id"]) for g in groups}

    def node_line(n, ind):
        t = n.get("type", DEFAULT_TYPE)
        o, c = MM_SHAPES[t]
        label = mm_text(n.get("label", n["id"]))
        if n.get("tech"):
            label += "<br/><small>[" + mm_text(n["tech"]) + "]</small>"
        return f"{ind}{ids[n['id']]}{o}{label}{c}"

    def emit_group(g, ind):
        lines.append(f'{ind}subgraph {gids[g["id"]]}["{mm_text(g.get("label", g["id"]))}"]')
        for sub in groups:
            if sub.get("parent") == g["id"]:
                emit_group(sub, ind + "  ")
        for n in nodes:
            if n.get("group") == g["id"]:
                lines.append(node_line(n, ind + "  "))
        lines.append(f"{ind}end")

    for g in groups:
        if not g.get("parent"):
            emit_group(g, "  ")
    for n in nodes:
        if not n.get("group"):
            lines.append(node_line(n, "  "))
    for e in d.get("edges", []):
        dashed, both = e.get("dashed"), e.get("both")
        arrow = ("<-.->" if both else "-.->") if dashed else ("<-->" if both else "-->")
        lbl = f'|"{mm_text(e["label"])}"|' if e.get("label") else ""
        lines.append(f"  {ids[e['from']]} {arrow}{lbl} {ids[e['to']]}")
    used = sorted({n.get("type", DEFAULT_TYPE) for n in nodes})
    for t in used:
        lines.append(f"  classDef {t} {MM_CLASSES[t]}")
        lines.append(f"  class {','.join(ids[n['id']] for n in nodes if n.get('type', DEFAULT_TYPE) == t)} {t}")
    for g in groups:
        if g.get("zone") in ZONES:
            stroke, fill, _ = ZONES[g["zone"]]
            lines.append(f"  style {gids[g['id']]} fill:{fill},stroke:{stroke},stroke-width:2px,stroke-dasharray:6 4")
        else:
            lines.append(f"  style {gids[g['id']]} fill:none,stroke:#666666,stroke-dasharray:5 5")
    return "\n".join(lines)


def mermaid_sequence(d):
    lines = ["sequenceDiagram"]
    if d.get("numbered", True):
        lines.append("  autonumber")
    ids = {}
    for p in d["participants"]:
        ids[p["id"]] = mm_id(p["id"])
        kw = "actor" if p.get("type") == "person" else "participant"
        label = mm_seq_text(p.get("label", p["id"]))
        if p.get("tech"):
            label += "<br/>[" + mm_seq_text(p["tech"]) + "]"
        lines.append(f"  {kw} {ids[p['id']]} as {label}")
    in_alt = False
    for m in d.get("messages", []):
        if m.get("alt"):
            if in_alt:
                lines.append("  end")
            alt = str(m["alt"]).strip()
            if alt.lower().startswith("alt:"):
                alt = alt[4:].strip()
            lines.append(f"  alt {mm_seq_text(alt)}")
            in_alt = True
        ind = "    " if in_alt else "  "
        arrow = "-->>" if m.get("reply") else "->>"
        lines.append(f"{ind}{ids[m['from']]}{arrow}{ids[m['to']]}: {mm_seq_text(m.get('label', ''))}")
        if m.get("note"):
            lines.append(f"{ind}Note right of {ids[m['to']]}: {mm_seq_text(m['note'])}")
        if in_alt and m.get("alt_end"):
            lines.append("  end")
            in_alt = False
    if in_alt:
        lines.append("  end")
    return "\n".join(lines)


def mermaid_doc(spec, name):
    out = [f"# {name}: diagrams (Mermaid)", "",
           "Generated by security-architecture-generator from `security-diagrams.json`, together with "
           f"`{name}.drawio`. Same pages, same order, same ids. Regenerate both from the spec; do not edit by hand.", ""]
    for d in spec["diagrams"]:
        body = mermaid_sequence(d) if d.get("kind") == "sequence" else mermaid_graph(d)
        out += [f"## {d.get('title', d['name'])}", "", "```mermaid", body, "```", ""]
        if d.get("legend"):
            out += ["Legend:", ""] + [f"- {l}" for l in d["legend"]] + [""]
    return "\n".join(out)



def page_xml(d):
    kind = d.get("kind", "graph")
    body = build_sequence(d) if kind == "sequence" else build_graph(d)
    title = attr(d.get("title", d["name"]))
    return (f'<diagram id="{attr(d["name"])}" name="{title}">'
            '<mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" guides="1" tooltips="1" '
            'connect="1" arrows="1" fold="1" page="0" pageScale="1" math="0" shadow="0">'
            '<root><mxCell id="0"/><mxCell id="1" parent="0"/>'
            f'{body}</root></mxGraphModel></diagram>')


def build(spec, outdir, default_name="architecture"):
    """Write every diagram as a page of a single .drawio file; return its path."""
    diagrams = spec.get("diagrams") or []
    if not diagrams:
        raise ValueError("spec has no diagrams")
    names = [d["name"] for d in diagrams]
    dupes = sorted({n for n in names if names.count(n) > 1})
    if dupes:
        raise ValueError(f"duplicate diagram names (each page needs a unique name): {dupes}")
    titles = [d.get("title", d["name"]) for d in diagrams]
    dupes = sorted({t for t in titles if titles.count(t) > 1})
    if dupes:
        raise ValueError(f"duplicate page titles: {dupes}")
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    pages = "".join(page_xml(d) for d in diagrams)
    xml = f'<mxfile host="security-architecture-generator" type="device" pages="{len(diagrams)}">{pages}</mxfile>'
    name = spec.get("file") or default_name
    f = outdir / f"{name}.drawio"
    f.write_text(xml, encoding="utf-8")
    mf = outdir / f"{name}.mermaid.md"
    mf.write_text(mermaid_doc(spec, name), encoding="utf-8")
    return str(f), str(mf), titles


def main(argv):
    if len(argv) != 3:
        print(__doc__)
        return 2
    spec_path = Path(argv[1])
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    try:
        f, mf, titles = build(spec, argv[2], default_name=spec_path.stem)
    except (ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    # Well-formedness check so a broken file is caught here, not in draw.io.
    import xml.dom.minidom
    dom = xml.dom.minidom.parse(f)
    n = len(dom.getElementsByTagName("diagram"))
    print(f"wrote {f} ({n} pages)")
    for i, t in enumerate(titles, 1):
        print(f"  page {i}: {t}")
    blocks = Path(mf).read_text(encoding="utf-8").count("```mermaid")
    if blocks != n:
        print(f"ERROR: {mf} has {blocks} mermaid blocks for {n} pages", file=sys.stderr)
        return 1
    print(f"wrote {mf} ({blocks} mermaid diagrams)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
