#!/usr/bin/env python3
"""Build a multi-page draw.io file AND matching Mermaid diagrams from one JSON spec.

One spec -> both formats, so the draw.io pages and the Mermaid code never drift apart.

Usage
-----
  python build_diagrams.py SPEC.json --drawio OUT.drawio --mermaid-dir DIR [--embed DOC.md]

  --drawio       write a single .drawio file, one page per diagram in the spec
  --mermaid-dir  write one <id>.mmd file per diagram
  --embed        replace placeholders in a Markdown file with ```mermaid blocks:
                     <!-- diagram:ID -->            (first run)
                     <!-- diagram:ID --> ... <!-- /diagram:ID -->   (re-runs, idempotent)
  --check        validate the spec only

Spec format: see references/diagram-spec.md in this skill.
Exit code 1 on any validation error (messages list every problem found).
"""
import argparse
import html
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

# --------------------------------------------------------------------------------------
# Styles
# --------------------------------------------------------------------------------------
FONT = "fontFamily=Helvetica;"
NODE_STYLES = {
    # C4-ish palette: blue = ours, grey = external, purple = AI/LLM, orange = human gates
    "person": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor=#08427B;strokeColor=#073B6F;fontColor=#000000;",
    "system": "rounded=1;whiteSpace=wrap;html=1;fillColor=#1168BD;strokeColor=#0B4884;fontColor=#ffffff;arcSize=8;",
    "external": "rounded=1;whiteSpace=wrap;html=1;fillColor=#999999;strokeColor=#6B6B6B;fontColor=#ffffff;arcSize=8;",
    "container": "rounded=1;whiteSpace=wrap;html=1;fillColor=#438DD5;strokeColor=#3C7FC0;fontColor=#ffffff;arcSize=8;",
    "component": "rounded=1;whiteSpace=wrap;html=1;fillColor=#85BBF0;strokeColor=#5D82A8;fontColor=#000000;arcSize=8;",
    "ui": "rounded=1;whiteSpace=wrap;html=1;fillColor=#438DD5;strokeColor=#3C7FC0;fontColor=#ffffff;arcSize=20;",
    "ai": "rounded=1;whiteSpace=wrap;html=1;fillColor=#6B4FBB;strokeColor=#4E3A8A;fontColor=#ffffff;arcSize=8;",
    "database": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#438DD5;strokeColor=#3C7FC0;fontColor=#ffffff;",
    "queue": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;direction=south;fillColor=#438DD5;strokeColor=#3C7FC0;fontColor=#ffffff;",
    "storage": "shape=document;whiteSpace=wrap;html=1;boundedLbl=1;fillColor=#438DD5;strokeColor=#3C7FC0;fontColor=#ffffff;size=0.15;",
    "gate": "rhombus;whiteSpace=wrap;html=1;fillColor=#F5A623;strokeColor=#B57A14;fontColor=#000000;",
    "human": "rounded=1;whiteSpace=wrap;html=1;fillColor=#FFE6CC;strokeColor=#D79B00;fontColor=#000000;arcSize=30;",
    "note": "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#FFF2CC;strokeColor=#D6B656;fontColor=#000000;align=left;spacingLeft=6;",
    "infra": "rounded=0;whiteSpace=wrap;html=1;fillColor=#F5F5F5;strokeColor=#666666;fontColor=#333333;",
    # state-diagram kinds
    "state": "rounded=1;whiteSpace=wrap;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;fontColor=#000000;arcSize=40;",
    "start": "ellipse;html=1;fillColor=#000000;strokeColor=#000000;",
    "end": "ellipse;html=1;shape=doubleEllipse;fillColor=#000000;strokeColor=#000000;",
}
GROUP_STYLES = {
    "boundary": "rounded=1;whiteSpace=wrap;html=1;dashed=1;fillColor=none;strokeColor=#1168BD;fontColor=#1168BD;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;container=1;collapsible=0;arcSize=3;",
    "trust": "rounded=1;whiteSpace=wrap;html=1;dashed=1;dashPattern=8 4;fillColor=none;strokeColor=#CC0000;strokeWidth=2;fontColor=#CC0000;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;container=1;collapsible=0;arcSize=3;",
    "zone": "rounded=0;whiteSpace=wrap;html=1;fillColor=#F8F8F8;strokeColor=#999999;fontColor=#333333;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;container=1;collapsible=0;",
    "external": "rounded=1;whiteSpace=wrap;html=1;dashed=1;fillColor=none;strokeColor=#999999;fontColor=#666666;verticalAlign=top;align=left;spacingLeft=8;fontStyle=1;container=1;collapsible=0;arcSize=3;",
}
EDGE_STYLES = {
    "sync": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor=#555555;fontSize=10;labelBackgroundColor=#ffffff;",
    "async": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=open;endFill=0;dashed=1;strokeColor=#555555;fontSize=10;labelBackgroundColor=#ffffff;",
    "data": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;strokeColor=#2E7D32;strokeWidth=2;fontSize=10;labelBackgroundColor=#ffffff;",
    "return": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=open;endFill=0;dashed=1;strokeColor=#888888;fontSize=10;labelBackgroundColor=#ffffff;",
}
SEQ_EDGE = {
    "sync": "html=1;verticalAlign=bottom;endArrow=block;endFill=1;fontSize=10;",
    "async": "html=1;verticalAlign=bottom;endArrow=open;endFill=0;fontSize=10;",
    "return": "html=1;verticalAlign=bottom;endArrow=open;endFill=0;dashed=1;fontSize=10;",
}
# ER cardinality tokens -> (drawio arrow, mermaid left, mermaid right)
ER_CARD = {
    "1": ("ERmandOne", "||", "||"),
    "0..1": ("ERzeroToOne", "|o", "o|"),
    "N": ("ERzeroToMany", "}o", "o{"),
    "0..N": ("ERzeroToMany", "}o", "o{"),
    "1..N": ("ERoneToMany", "}|", "|{"),
}
MERMAID_SHAPE = {  # (open, close) around the quoted label
    "person": ('(["', '"])'), "database": ('[("', '")]'), "queue": ('[/"', '"/]'),
    "storage": ('[/"', '"\\]'), "gate": ('{"', '"}'), "human": ('(["', '"])'),
    "note": ('>"', '"]'), "external": ('[["', '"]]'), "state": ('("', '")'),
}
MERMAID_CLASS = {
    "person": "fill:#08427B,stroke:#073B6F,color:#fff", "system": "fill:#1168BD,stroke:#0B4884,color:#fff",
    "external": "fill:#999999,stroke:#6B6B6B,color:#fff", "container": "fill:#438DD5,stroke:#3C7FC0,color:#fff",
    "component": "fill:#85BBF0,stroke:#5D82A8,color:#000", "ui": "fill:#438DD5,stroke:#3C7FC0,color:#fff",
    "ai": "fill:#6B4FBB,stroke:#4E3A8A,color:#fff", "database": "fill:#438DD5,stroke:#3C7FC0,color:#fff",
    "queue": "fill:#438DD5,stroke:#3C7FC0,color:#fff", "storage": "fill:#438DD5,stroke:#3C7FC0,color:#fff",
    "gate": "fill:#F5A623,stroke:#B57A14,color:#000", "human": "fill:#FFE6CC,stroke:#D79B00,color:#000",
    "note": "fill:#FFF2CC,stroke:#D6B656,color:#000", "infra": "fill:#F5F5F5,stroke:#666666,color:#333",
}
GRAPH_TYPES = {"graph", "state", "er"}
ALL_TYPES = GRAPH_TYPES | {"sequence"}
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
# words Mermaid reads as syntax when used as a bare node/participant id
RESERVED = {"end", "graph", "flowchart", "subgraph", "style", "class", "classdef", "click", "linkstyle",
            "direction", "state", "note", "participant", "actor", "loop", "alt", "else", "opt", "par", "and",
            "rect", "critical", "break", "default"}


# --------------------------------------------------------------------------------------
# Validation
# --------------------------------------------------------------------------------------
def validate(spec):
    errs = []
    if not isinstance(spec.get("diagrams"), list) or not spec["diagrams"]:
        return ["spec must have a non-empty 'diagrams' list"]
    seen_d = set()
    for d in spec["diagrams"]:
        did = d.get("id", "?")
        where = f"diagram '{did}'"
        if not ID_RE.match(str(did)):
            errs.append(f"{where}: id must match {ID_RE.pattern}")
        if did in seen_d:
            errs.append(f"{where}: duplicate diagram id")
        seen_d.add(did)
        if d.get("type") not in ALL_TYPES:
            errs.append(f"{where}: type must be one of {sorted(ALL_TYPES)}")
            continue
        if not d.get("title"):
            errs.append(f"{where}: missing title")
        if d["type"] == "sequence":
            ps = d.get("participants", [])
            pids = [p.get("id") for p in ps]
            for p in ps:
                if not ID_RE.match(str(p.get("id"))) or str(p.get("id")).lower() in RESERVED:
                    errs.append(f"{where}: participant id '{p.get('id')}' invalid or a Mermaid keyword")
            if len(set(pids)) != len(pids):
                errs.append(f"{where}: duplicate participant ids")
            if not d.get("steps"):
                errs.append(f"{where}: sequence needs 'steps'")
            _validate_steps(d.get("steps", []), set(pids), where, errs)
            continue
        nodes = d.get("nodes", [])
        nids = [n.get("id") for n in nodes]
        if not nodes:
            errs.append(f"{where}: needs at least one node")
        if len(set(nids)) != len(nids):
            dups = sorted({x for x in nids if nids.count(x) > 1})
            errs.append(f"{where}: duplicate node ids {dups}")
        gids = {g.get("id") for g in d.get("groups", [])}
        for n in nodes:
            if not ID_RE.match(str(n.get("id"))):
                errs.append(f"{where}: node id '{n.get('id')}' invalid (letters, digits, _; start with letter)")
            elif str(n.get("id")).lower() in RESERVED:
                errs.append(f"{where}: node id '{n.get('id')}' is a Mermaid keyword; rename it (e.g. '{n.get('id')}_node')")
            k = n.get("kind", "entity" if d["type"] == "er" else "state" if d["type"] == "state" else "container")
            if d["type"] == "graph" and k not in NODE_STYLES:
                errs.append(f"{where}: node '{n.get('id')}' unknown kind '{k}'")
            if n.get("group") and n["group"] not in gids:
                errs.append(f"{where}: node '{n.get('id')}' references unknown group '{n['group']}'")
        for g in d.get("groups", []):
            if not ID_RE.match(str(g.get("id"))) or str(g.get("id")).lower() in RESERVED:
                errs.append(f"{where}: group id '{g.get('id')}' invalid or a Mermaid keyword")
            elif g.get("id") in nids:
                errs.append(f"{where}: group id '{g.get('id')}' clashes with a node id")
            if g.get("style", "boundary") not in GROUP_STYLES:
                errs.append(f"{where}: group '{g.get('id')}' unknown style")
        for e in d.get("edges", []):
            for end in ("from", "to"):
                if e.get(end) not in nids:
                    errs.append(f"{where}: edge {e.get('from')}->{e.get('to')} unknown '{end}' node")
            if d["type"] == "graph" and e.get("kind", "sync") not in EDGE_STYLES:
                errs.append(f"{where}: edge {e.get('from')}->{e.get('to')} unknown kind")
            if d["type"] == "er":
                card = str(e.get("card", "1:N")).split(":")
                if len(card) != 2 or any(c not in ER_CARD for c in card):
                    errs.append(f"{where}: edge {e.get('from')}->{e.get('to')} card must be like '1:N' using {list(ER_CARD)}")
    return errs


def _validate_steps(steps, pids, where, errs):
    for s in steps:
        if "msg" in s:
            if s.get("from") not in pids or s.get("to") not in pids:
                errs.append(f"{where}: message '{s.get('msg')}' has unknown from/to")
            if s.get("kind", "sync") not in SEQ_EDGE:
                errs.append(f"{where}: message '{s.get('msg')}' unknown kind")
        elif "note" in s:
            for p in s.get("over", []):
                if p not in pids:
                    errs.append(f"{where}: note over unknown participant '{p}'")
            if not s.get("over"):
                errs.append(f"{where}: note needs 'over' list")
        elif "block" in s:
            if s["block"] not in ("alt", "opt", "loop", "par"):
                errs.append(f"{where}: block kind must be alt/opt/loop/par")
            if not s.get("branches"):
                errs.append(f"{where}: block needs 'branches'")
            for b in s.get("branches", []):
                _validate_steps(b.get("steps", []), pids, where, errs)
        else:
            errs.append(f"{where}: step must contain msg, note or block: {s}")


# --------------------------------------------------------------------------------------
# draw.io helpers
# --------------------------------------------------------------------------------------
def esc(t):
    return html.escape(str(t), quote=False)


def node_html(n):
    parts = [f"<b>{esc(n.get('label') or n.get('id', ''))}</b>"]
    if n.get("tech"):
        parts.append(f"<i>[{esc(n['tech'])}]</i>")
    if n.get("desc"):
        parts.append(f"<font style=\"font-size:10px\">{esc(n['desc'])}</font>")
    return "<br>".join(parts)


def node_size(n, kind):
    if kind == "person":
        return 40, 60
    if kind in ("start", "end"):
        return 30, 30
    if kind == "gate":
        return 160, 100
    text = len(n.get("label", "")) + len(n.get("tech", "")) + len(n.get("desc", ""))
    w = 200
    lines = 2 + (1 if n.get("tech") else 0) + max(0, -(-len(n.get("desc", "")) // 32))
    h = max(70, 16 * lines + 20)
    if kind in ("database", "queue"):
        h += 20
    return w, min(h, 200) if text else h


def ranks_for(nodes, edges, direction_hint=None):
    """Longest-path layering with cycle breaking (DFS back edges ignored)."""
    ids = [n["id"] for n in nodes]
    adj = {i: [] for i in ids}
    for e in edges:
        if e["from"] != e["to"]:
            adj[e["from"]].append(e["to"])
    # remove back edges
    state, back = {}, set()

    def dfs(u):
        state[u] = 1
        for v in adj[u]:
            if state.get(v) == 1:
                back.add((u, v))
            elif v not in state:
                dfs(v)
        state[u] = 2

    sys.setrecursionlimit(10000)
    for i in ids:
        if i not in state:
            dfs(i)
    rank = {i: 0 for i in ids}
    changed, guard = True, 0
    while changed and guard < len(ids) + 2:
        changed, guard = False, guard + 1
        for u in ids:
            for v in adj[u]:
                if (u, v) in back:
                    continue
                if rank[v] < rank[u] + 1:
                    rank[v] = rank[u] + 1
                    changed = True
    for n in nodes:  # explicit override
        if "layer" in n:
            rank[n["id"]] = int(n["layer"])
    return rank


def layout_graph(d):
    """Return {node_id: (x, y, w, h)} and {group_id: (x, y, w, h)} in absolute coords.

    Nodes are layered along the flow direction (longest path). Each group, and each
    ungrouped node, is a "band" that spans a range of layers. Bands are packed across the
    flow: a band sits as close as possible to the barycentre of the nodes feeding it,
    without colliding with any band that shares one of its layers. Group boxes therefore
    never overlap, and edges stay short and mostly straight.
    """
    nodes, edges = d["nodes"], d.get("edges", [])
    lr = d.get("direction", "LR") == "LR"
    rank = ranks_for(nodes, edges)
    sizes = {}
    kind_default = "entity" if d["type"] == "er" else "state" if d["type"] == "state" else "container"
    for n in nodes:
        if d["type"] == "er":
            sizes[n["id"]] = (220, 30 + 22 * max(1, len(n.get("fields", []))))
        else:
            sizes[n["id"]] = node_size(n, n.get("kind", kind_default))
    max_rank = max(rank.values()) if rank else 0
    GAP_CROSS, PAD, HEAD, BAND_GAP = 40, 30, 36, 50
    msz = lambda nid: sizes[nid][0] if lr else sizes[nid][1]   # size along the flow
    csz = lambda nid: sizes[nid][1] if lr else sizes[nid][0]   # size across the flow

    # positions along the flow: one slot per layer, as wide as its widest node
    main_size = [60] * (max_rank + 1)
    for n in nodes:
        main_size[rank[n["id"]]] = max(main_size[rank[n["id"]]], msz(n["id"]))
    main_pos, acc = [], 60
    for r in range(max_rank + 1):
        main_pos.append(acc)
        acc += main_size[r] + (90 if lr else 80)

    # bands: groups (in spec order) + one band per ungrouped node
    order_idx = {n["id"]: i for i, n in enumerate(nodes)}
    bands = []
    for g in d.get("groups", []):
        mem = [n["id"] for n in nodes if n.get("group") == g["id"]]
        if mem:
            bands.append({"id": g["id"], "group": True, "members": mem})
    for n in nodes:
        if not n.get("group"):
            bands.append({"id": n["id"], "group": False, "members": [n["id"]]})
    preds = {n["id"]: [] for n in nodes}
    for e in edges:
        if e["from"] != e["to"] and rank[e["from"]] < rank[e["to"]]:
            preds[e["to"]].append(e["from"])
    for b in bands:
        b["r0"] = min(rank[m] for m in b["members"])
        b["r1"] = max(rank[m] for m in b["members"])
    # place bands in flow order so predecessors are usually placed first
    bands.sort(key=lambda b: (b["r0"], min(order_idx[m] for m in b["members"])))

    center = {}      # node id -> absolute cross-axis centre (once placed)
    placed = []      # (r0, r1, cross_start, cross_end)
    rel = {}         # node id -> (main, cross offset within band)
    gbox = {}
    for b in bands:
        head = HEAD if b["group"] else 0
        pad = PAD if b["group"] else 0
        # stack members per layer, ordered by barycentre of already-placed predecessors
        extent = 0
        for r in range(b["r0"], b["r1"] + 1):
            at_r = [m for m in b["members"] if rank[m] == r]
            def bary(m):
                ps = [center[p] for p in preds[m] if p in center]
                return (sum(ps) / len(ps) if ps else float("inf"),
                        next((n.get("order", 0) for n in nodes if n["id"] == m), 0), order_idx[m])
            at_r.sort(key=bary)
            c = head + pad
            for m in at_r:
                rel[m] = (main_pos[r] + (main_size[r] - msz(m)) / 2, c)
                c += csz(m) + GAP_CROSS
            extent = max(extent, c - GAP_CROSS + pad)
        extent = max(extent, head + 2 * pad)
        # preferred start: align the band's members with their predecessors
        anchors = [(center[p], rel[m][1] + csz(m) / 2) for m in b["members"] for p in preds[m] if p in center]
        pref = (sum(a - o for a, o in anchors) / len(anchors)) if anchors else 40
        pref = max(40, pref)
        clash = [(s, e) for (r0, r1, s, e) in placed if not (b["r1"] < r0 or r1 < b["r0"])]
        cands = [pref, 40] + [e + BAND_GAP for (_, e) in clash] + [s - BAND_GAP - extent for (s, _) in clash]
        ok = [c for c in cands if c >= 40 and all(c + extent <= s or c >= e for (s, e) in clash)]
        start = min(ok, key=lambda c: (abs(c - pref), c))
        placed.append((b["r0"], b["r1"], start, start + extent))
        for m in b["members"]:
            mpos, coff = rel[m]
            cross = start + coff
            center[m] = cross + csz(m) / 2
            w, h = sizes[m]
            rel[m] = (mpos, cross)
        if b["group"]:
            m0 = min(main_pos[rank[m]] + (main_size[rank[m]] - msz(m)) / 2 for m in b["members"]) - PAD
            m1 = max(main_pos[rank[m]] + (main_size[rank[m]] + msz(m)) / 2 for m in b["members"]) + PAD
            if lr:
                gbox[b["id"]] = (m0, start, m1 - m0, extent)
            else:
                gbox[b["id"]] = (start, m0 - HEAD, extent, m1 - m0 + HEAD)
    pos = {}
    for n in nodes:
        mpos, cross = rel[n["id"]]
        w, h = sizes[n["id"]]
        pos[n["id"]] = (mpos, cross, w, h) if lr else (cross, mpos, w, h)
    return pos, gbox


def add_cell(root, **attrs):
    geo = attrs.pop("geometry", None)
    c = ET.SubElement(root, "mxCell", {k: str(v) for k, v in attrs.items()})
    if geo is not None:
        c.append(geo)
    return c


def geom(x=None, y=None, w=None, h=None, relative=False):
    a = {"as": "geometry"}
    if relative:
        a["relative"] = "1"
    for k, v in (("x", x), ("y", y), ("width", w), ("height", h)):
        if v is not None:
            a[k] = str(round(v))
    return ET.Element("mxGeometry", a)


def page_graph(root, d, pfx):
    pos, gbox = layout_graph(d)
    kind_default = "entity" if d["type"] == "er" else "state" if d["type"] == "state" else "container"
    gstyle = {g["id"]: g.get("style", "boundary") for g in d.get("groups", [])}
    glabel = {g["id"]: g.get("label", g["id"]) for g in d.get("groups", [])}
    for gid, (x, y, w, h) in gbox.items():
        add_cell(root, id=f"{pfx}g_{gid}", value=esc(glabel[gid]), style=GROUP_STYLES[gstyle[gid]] + FONT,
                 vertex="1", parent="1", geometry=geom(x, y, w, h))
    for n in d["nodes"]:
        x, y, w, h = pos[n["id"]]
        parent = "1"
        if n.get("group") and n["group"] in gbox:
            gx, gy, _, _ = gbox[n["group"]]
            parent, x, y = f"{pfx}g_{n['group']}", x - gx, y - gy
        k = n.get("kind", kind_default)
        if d["type"] == "er":
            tid = f"{pfx}n_{n['id']}"
            add_cell(root, id=tid, value=esc(n.get("label", n["id"])),
                     style="swimlane;fontStyle=1;childLayout=stackLayout;horizontal=1;startSize=26;horizontalStack=0;resizeParent=1;resizeParentMax=0;resizeLast=0;collapsible=1;marginBottom=0;html=1;fillColor=#DAE8FC;strokeColor=#6C8EBF;" + FONT,
                     vertex="1", parent=parent, geometry=geom(x, y, w, h))
            for i, f in enumerate(n.get("fields", [])):
                keys = " ".join(k for k in (f.get("key") or "").split(",") if k)
                txt = f"{f['name']}: {f.get('type', '')}" + (f"  ({keys})" if keys else "")
                add_cell(root, id=f"{tid}_f{i}", value=esc(txt),
                         style="text;strokeColor=none;fillColor=none;align=left;verticalAlign=middle;spacingLeft=6;html=1;" + ("fontStyle=4;" if "PK" in keys else ""),
                         vertex="1", parent=tid, geometry=geom(0, 26 + 22 * i, w, 22))
            continue
        if k in ("start", "end"):
            value = ""
        elif k == "state":
            value = node_html({"label": n.get("label", n["id"]), "desc": n.get("desc", "")})
        else:
            value = node_html(n)
        add_cell(root, id=f"{pfx}n_{n['id']}", value=value, style=NODE_STYLES[k] + FONT,
                 vertex="1", parent=parent, geometry=geom(x, y, w, h))
    for i, e in enumerate(d.get("edges", [])):
        lbl = esc(e.get("label", ""))
        if e.get("tech"):
            lbl += f"<br><i>[{esc(e['tech'])}]</i>"
        if d["type"] == "er":
            l, r = str(e.get("card", "1:N")).split(":")
            style = f"edgeStyle=entityRelationEdgeStyle;html=1;fontSize=10;startArrow={ER_CARD[l][0]};endArrow={ER_CARD[r][0]};startFill=0;endFill=0;"
        elif d["type"] == "state":
            style = EDGE_STYLES["sync"]
        else:
            style = EDGE_STYLES[e.get("kind", "sync")]
        add_cell(root, id=f"{pfx}e{i}", value=lbl, style=style + FONT, edge="1", parent="1",
                 source=f"{pfx}n_{e['from']}", target=f"{pfx}n_{e['to']}", geometry=geom(relative=True))
    if d.get("legend", True) and d["type"] == "graph":
        used = []
        for n in d["nodes"]:
            k = n.get("kind", "container")
            if k not in used and k not in ("note",):
                used.append(k)
        maxx = max((p[0] + p[2] for p in pos.values()), default=0)
        maxx = max([maxx] + [g[0] + g[2] for g in gbox.values()])
        lx = maxx + 80
        add_cell(root, id=f"{pfx}legend", value="<b>Legend</b>", style="text;html=1;align=left;" + FONT,
                 vertex="1", parent="1", geometry=geom(lx, 40, 160, 24))
        names = {"person": "Person / actor", "system": "System in scope", "external": "External system",
                 "container": "Service / container", "component": "Component", "ui": "User interface",
                 "ai": "AI / LLM component", "database": "Data store", "queue": "Queue / topic",
                 "storage": "File / object store", "gate": "Decision / gate", "human": "Human step",
                 "infra": "Infrastructure"}
        for j, k in enumerate(used):
            st = NODE_STYLES[k]
            w, h = (20, 30) if k == "person" else (40, 24)
            add_cell(root, id=f"{pfx}lg{j}", value="", style=st, vertex="1", parent="1",
                     geometry=geom(lx, 74 + 40 * j, w, h))
            add_cell(root, id=f"{pfx}lgt{j}", value=esc(names.get(k, k)), style="text;html=1;align=left;fontSize=11;" + FONT,
                     vertex="1", parent="1", geometry=geom(lx + 50, 74 + 40 * j, 150, 24))


def page_sequence(root, d, pfx):
    ps = d["participants"]
    COLW, TOP, ROW = 220, 40, 44
    xcenter = {p["id"]: 60 + COLW * i + 80 for i, p in enumerate(ps)}
    ops = []  # flattened drawing ops with y

    y = TOP + 80

    def walk(steps, depth):
        nonlocal y
        for s in steps:
            if "msg" in s:
                y += ROW
                ops.append(("msg", s, y))
            elif "note" in s:
                y += ROW
                ops.append(("note", s, y))
                y += 10
            else:
                y += 30
                start = y - 20
                dividers = []
                for bi, b in enumerate(s["branches"]):
                    if bi > 0:
                        y += 20
                        dividers.append((y - 10, b.get("label", "")))
                    walk(b.get("steps", []), depth + 1)
                y += 24
                ops.append(("block", s, start, y, dividers, depth))

    walk(d["steps"], 0)
    height = y + 60 - TOP
    for p in ps:
        style = "shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=1;collapsible=0;recursiveResize=0;outlineConnect=0;size=50;"
        if p.get("kind") == "actor":
            style += "participant=umlActor;verticalLabelPosition=bottom;verticalAlign=top;"
        elif p.get("kind") == "ai":
            style += "fillColor=#6B4FBB;fontColor=#ffffff;strokeColor=#4E3A8A;"
        elif p.get("kind") == "external":
            style += "fillColor=#999999;fontColor=#ffffff;strokeColor=#6B6B6B;"
        elif p.get("kind") == "database":
            style += "fillColor=#DAE8FC;strokeColor=#6C8EBF;"
        else:
            style += "fillColor=#438DD5;fontColor=#ffffff;strokeColor=#3C7FC0;"
        w = 30 if p.get("kind") == "actor" else 160
        add_cell(root, id=f"{pfx}p_{p['id']}", value=esc(p.get("label", p["id"])), style=style + FONT,
                 vertex="1", parent="1", geometry=geom(xcenter[p["id"]] - w / 2, TOP, w, height))
    minx = min(xcenter.values()) - 100
    maxx = max(xcenter.values()) + 100
    k, msgno = 0, 0
    for op in ops:
        k += 1
        if op[0] == "msg":
            msgno += 1
            s, yy = op[1], op[2]
            num = f"{msgno}. " if d.get("autonumber", True) else ""
            x1, x2 = xcenter[s["from"]], xcenter[s["to"]]
            g = ET.Element("mxGeometry", {"relative": "1", "as": "geometry", "width": "80"})
            if x1 == x2:
                ET.SubElement(g, "mxPoint", {"x": str(x1), "y": str(yy - 14), "as": "sourcePoint"})
                ET.SubElement(g, "mxPoint", {"x": str(x1), "y": str(yy + 6), "as": "targetPoint"})
                arr = ET.SubElement(g, "Array", {"as": "points"})
                ET.SubElement(arr, "mxPoint", {"x": str(x1 + 40), "y": str(yy - 14)})
                ET.SubElement(arr, "mxPoint", {"x": str(x1 + 40), "y": str(yy + 6)})
                style = SEQ_EDGE[s.get("kind", "sync")] + "align=left;spacingLeft=44;"
            else:
                ET.SubElement(g, "mxPoint", {"x": str(x1), "y": str(yy), "as": "sourcePoint"})
                ET.SubElement(g, "mxPoint", {"x": str(x2), "y": str(yy), "as": "targetPoint"})
                style = SEQ_EDGE[s.get("kind", "sync")]
            add_cell(root, id=f"{pfx}m{k}", value=esc(num + s["msg"]), style=style + FONT, edge="1",
                     parent="1", geometry=g)
        elif op[0] == "note":
            s, yy = op[1], op[2]
            xs = [xcenter[p] for p in s["over"]]
            x0, x1 = min(xs) - 80, max(xs) + 80
            add_cell(root, id=f"{pfx}nt{k}", value=esc(s["note"]), style=NODE_STYLES["note"] + "fontSize=10;" + FONT,
                     vertex="1", parent="1", geometry=geom(x0, yy - 18, x1 - x0, 30))
        else:
            s, y0, y1, dividers, depth = op[1], op[2], op[3], op[4], op[5]
            inset = 12 * depth
            first = s["branches"][0].get("label", "")
            add_cell(root, id=f"{pfx}b{k}", value=esc(f"{s['block']} [{first}]" if first else s["block"]),
                     style="shape=umlFrame;whiteSpace=wrap;html=1;width=200;height=22;fillColor=none;strokeColor=#888888;fontSize=10;align=left;spacingLeft=4;" + FONT,
                     vertex="1", parent="1", geometry=geom(minx + inset, y0, maxx - minx - 2 * inset, y1 - y0))
            for di, (dy, lbl) in enumerate(dividers):
                g = ET.Element("mxGeometry", {"relative": "1", "as": "geometry"})
                ET.SubElement(g, "mxPoint", {"x": str(minx + inset), "y": str(dy), "as": "sourcePoint"})
                ET.SubElement(g, "mxPoint", {"x": str(maxx - inset), "y": str(dy), "as": "targetPoint"})
                word = {"alt": "else", "par": "and"}.get(s["block"], "")
                add_cell(root, id=f"{pfx}b{k}d{di}", value=esc(f"{word} [{lbl}]" if lbl else word),
                         style="endArrow=none;dashed=1;html=1;strokeColor=#888888;fontSize=10;align=left;verticalAlign=top;labelBackgroundColor=#ffffff;" + FONT,
                         edge="1", parent="1", geometry=g)


def build_drawio(spec):
    mxfile = ET.Element("mxfile", {"host": "app.diagrams.net", "agent": "hlsa-system-design build_diagrams.py",
                                   "type": "device", "pages": str(len(spec["diagrams"]))})
    for idx, d in enumerate(spec["diagrams"], 1):
        dia = ET.SubElement(mxfile, "diagram", {"id": f"page-{d['id']}", "name": f"{idx}. {d['title']}"[:80]})
        model = ET.SubElement(dia, "mxGraphModel", {"dx": "1400", "dy": "900", "grid": "1", "gridSize": "10",
                                                    "guides": "1", "tooltips": "1", "connect": "1", "arrows": "1",
                                                    "fold": "1", "page": "1", "pageScale": "1", "pageWidth": "1654",
                                                    "pageHeight": "1169", "math": "0", "shadow": "0"})
        root = ET.SubElement(model, "root")
        ET.SubElement(root, "mxCell", {"id": "0"})
        ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
        pfx = f"{d['id']}_"
        # title
        add_cell(root, id=f"{pfx}title", value=f"<b>{esc(d['title'])}</b>" + (f"<br><font style=\"font-size:11px\">{esc(d['caption'])}</font>" if d.get("caption") else ""),
                 style="text;html=1;align=left;verticalAlign=top;fontSize=16;" + FONT, vertex="1", parent="1",
                 geometry=geom(40, -10 if d["type"] != "sequence" else -30, 900, 40))
        if d["type"] == "sequence":
            page_sequence(root, d, pfx)
        else:
            page_graph(root, d, pfx)
    ET.indent(mxfile, space="  ")
    return ET.tostring(mxfile, encoding="unicode")


# --------------------------------------------------------------------------------------
# Mermaid
# --------------------------------------------------------------------------------------
def mq(t):
    """Text safe inside a quoted Mermaid label."""
    return str(t).replace('"', "#quot;").replace("\n", " ")


def mseq(t):
    """Text safe in a sequence message/note (no ; or # which Mermaid treats specially)."""
    return str(t).replace(";", ",").replace("#", "No.").replace("\n", " ").strip()


def mermaid_graph(d):
    direction = d.get("direction", "LR")
    out = [f"flowchart {direction}"]
    if d.get("caption"):
        out.insert(0, f"%% {d['title']}: {d['caption']}")
    else:
        out.insert(0, f"%% {d['title']}")

    def node_line(n):
        k = n.get("kind", "container")
        lbl = mq(n.get("label", n["id"]))
        if n.get("tech"):
            lbl += f"<br/><i>[{mq(n['tech'])}]</i>"
        o, c = MERMAID_SHAPE.get(k, ('["', '"]'))
        return f"{n['id']}{o}{lbl}{c}:::{k}"

    grouped = {}
    for n in d["nodes"]:
        grouped.setdefault(n.get("group"), []).append(n)
    for n in grouped.get(None, []):
        out.append("    " + node_line(n))
    for g in d.get("groups", []):
        out.append(f'    subgraph {g["id"]}["{mq(g.get("label", g["id"]))}"]')
        for n in grouped.get(g["id"], []):
            out.append("        " + node_line(n))
        out.append("    end")
    arrows = {"sync": "-->", "async": "-.->", "data": "==>", "return": "-.->"}
    for e in d.get("edges", []):
        a = arrows[e.get("kind", "sync")]
        lbl = e.get("label", "")
        if e.get("tech"):
            lbl = f"{lbl} [{e['tech']}]".strip()
        out.append(f'    {e["from"]} {a}|"{mq(lbl)}"| {e["to"]}' if lbl else f"    {e['from']} {a} {e['to']}")
    used = sorted({n.get("kind", "container") for n in d["nodes"]})
    for k in used:
        if k in MERMAID_CLASS:
            out.append(f"    classDef {k} {MERMAID_CLASS[k]}")
    for g in d.get("groups", []):
        if g.get("style") == "trust":
            out.append(f"    style {g['id']} stroke:#CC0000,stroke-width:2px,stroke-dasharray:6 3,fill:none")
    return "\n".join(out) + "\n"


def mermaid_state(d):
    out = [f"%% {d['title']}", "stateDiagram-v2"]
    if d.get("direction") == "LR":
        out.append("    direction LR")
    kinds = {n["id"]: n.get("kind", "state") for n in d["nodes"]}
    for n in d["nodes"]:
        if kinds[n["id"]] == "state":
            out.append(f'    state "{mq(n.get("label", n["id"]))}" as {n["id"]}')
    for e in d.get("edges", []):
        a = "[*]" if kinds[e["from"]] in ("start", "end") else e["from"]
        b = "[*]" if kinds[e["to"]] in ("start", "end") else e["to"]
        lbl = f" : {mseq(e['label']).replace(':', ' -')}" if e.get("label") else ""
        out.append(f"    {a} --> {b}{lbl}")
    return "\n".join(out) + "\n"


def mermaid_er(d):
    out = [f"%% {d['title']}", "erDiagram"]
    for n in d["nodes"]:
        name = n["id"]
        out.append(f"    {name} {{")
        for f in n.get("fields", []):
            t = re.sub(r"[^A-Za-z0-9_]", "_", f.get("type", "string")) or "string"
            fname = re.sub(r"[^A-Za-z0-9_]", "_", f["name"])
            keys = ",".join(k.strip() for k in (f.get("key") or "").split(",") if k.strip() in ("PK", "FK", "UK"))
            line = f"        {t} {fname}"
            if keys:
                line += f" {keys}"
            if f.get("note"):
                line += f' "{mq(f["note"])}"'
            out.append(line)
        out.append("    }")
    for e in d.get("edges", []):
        l, r = str(e.get("card", "1:N")).split(":")
        rel = f"{ER_CARD[l][1]}--{ER_CARD[r][2]}"
        out.append(f'    {e["from"]} {rel} {e["to"]} : "{mq(e.get("label", "relates"))}"')
    return "\n".join(out) + "\n"


def mermaid_sequence(d):
    out = [f"%% {d['title']}", "sequenceDiagram"]
    if d.get("autonumber", True):
        out.append("    autonumber")
    for p in d["participants"]:
        word = "actor" if p.get("kind") == "actor" else "participant"
        out.append(f"    {word} {p['id']} as {mseq(p.get('label', p['id']))}")
    arrows = {"sync": "->>", "async": "-)", "return": "-->>"}

    def walk(steps, ind):
        pad = "    " * ind
        for s in steps:
            if "msg" in s:
                out.append(f"{pad}{s['from']}{arrows[s.get('kind', 'sync')]}{s['to']}: {mseq(s['msg'])}")
            elif "note" in s:
                over = ",".join(s["over"][:2])
                out.append(f"{pad}Note over {over}: {mseq(s['note'])}")
            else:
                word2 = {"alt": "else", "par": "and"}.get(s["block"])
                for bi, b in enumerate(s["branches"]):
                    lbl = mseq(b.get("label", ""))
                    if bi == 0:
                        out.append(f"{pad}{s['block']} {lbl}".rstrip())
                    elif word2:
                        out.append(f"{pad}{word2} {lbl}".rstrip())
                    walk(b.get("steps", []), ind + 1)
                out.append(f"{pad}end")

    walk(d["steps"], 1)
    return "\n".join(out) + "\n"


def build_mermaid(d):
    return {"graph": mermaid_graph, "state": mermaid_state, "er": mermaid_er, "sequence": mermaid_sequence}[d["type"]](d)


def embed(md_path, mermaid):
    text = Path(md_path).read_text(encoding="utf-8")
    missing = []
    for did, code in mermaid.items():
        block = f"<!-- diagram:{did} -->\n```mermaid\n{code}```\n<!-- /diagram:{did} -->"
        pat_full = re.compile(rf"<!-- diagram:{did} -->.*?<!-- /diagram:{did} -->", re.S)
        pat_open = re.compile(rf"<!-- diagram:{did} -->(?!\s*```mermaid)")
        if pat_full.search(text):
            text = pat_full.sub(lambda _m: block, text)
        elif pat_open.search(text):
            text = pat_open.sub(lambda _m: block, text, count=1)
        else:
            missing.append(did)
    Path(md_path).write_text(text, encoding="utf-8")
    return missing


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--drawio")
    ap.add_argument("--mermaid-dir")
    ap.add_argument("--embed")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    errs = validate(spec)
    if errs:
        print("SPEC INVALID:")
        for e in errs:
            print("  -", e)
        sys.exit(1)
    print(f"spec OK: {len(spec['diagrams'])} diagrams")
    if a.check:
        return
    if a.drawio:
        xml = build_drawio(spec)
        ET.fromstring(xml)  # sanity: well-formed
        Path(a.drawio).parent.mkdir(parents=True, exist_ok=True)
        Path(a.drawio).write_text(xml, encoding="utf-8")
        print(f"wrote {a.drawio} ({len(spec['diagrams'])} pages)")
    mermaid = {d["id"]: build_mermaid(d) for d in spec["diagrams"]}
    if a.mermaid_dir:
        out = Path(a.mermaid_dir)
        out.mkdir(parents=True, exist_ok=True)
        for i, d in enumerate(spec["diagrams"], 1):
            (out / f"{i:02d}-{d['id']}.mmd").write_text(mermaid[d["id"]], encoding="utf-8")
        print(f"wrote {len(mermaid)} .mmd files to {out}")
    if a.embed:
        missing = embed(a.embed, mermaid)
        print(f"embedded diagrams into {a.embed}" + (f"; NO placeholder for: {missing}" if missing else ""))


if __name__ == "__main__":
    main()
