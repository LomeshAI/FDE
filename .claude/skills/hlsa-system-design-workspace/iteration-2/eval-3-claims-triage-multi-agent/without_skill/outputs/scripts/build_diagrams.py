"""Build the HLSA diagram pack for Commercial Claims Triage.

1. Extracts every ```mermaid block in section 3 of the HLSA doc into mermaid/NN-name.mmd.
2. Generates diagrams/commercial-claims-triage-hlsa.drawio: one draw.io file, one page per diagram.

Usage: python scripts/build_diagrams.py   (run from the outputs folder or anywhere)
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
DOC = ROOT / "HLSA-commercial-claims-triage.md"
MMD_DIR = ROOT / "mermaid"
DRAWIO = ROOT / "diagrams" / "commercial-claims-triage-hlsa.drawio"

MMD_NAMES = [
    "01-system-context", "02-containers", "03-agent-graph", "04-sequence-simple-claim",
    "05-sequence-complex-claim-approval", "06-run-lifecycle", "07-data-model",
    "08-deployment", "09-trust-boundaries",
]

# --------------------------------------------------------------------------- mermaid
def extract_mermaid() -> None:
    text = DOC.read_text(encoding="utf-8")
    section3 = text.split("## 3. Diagrams", 1)[1].split("\n## 4.", 1)[0]
    blocks = re.findall(r"```mermaid\n(.*?)```", section3, flags=re.S)
    assert len(blocks) == len(MMD_NAMES), f"expected {len(MMD_NAMES)} mermaid blocks, got {len(blocks)}"
    MMD_DIR.mkdir(exist_ok=True)
    for name, body in zip(MMD_NAMES, blocks):
        (MMD_DIR / f"{name}.mmd").write_text(body, encoding="utf-8")


# --------------------------------------------------------------------------- draw.io
STYLES = {
    "actor": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "system": "rounded=1;whiteSpace=wrap;html=1;fillColor=#1f4e79;fontColor=#ffffff;strokeColor=#1f4e79;fontStyle=1;",
    "service": "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "ext": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;fontColor=#333333;dashed=1;",
    "db": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=12;fillColor=#fff2cc;strokeColor=#d6b656;",
    "queue": "shape=process;whiteSpace=wrap;html=1;backgroundOutline=1;fillColor=#e1d5e7;strokeColor=#9673a6;",
    "llm": "rounded=1;whiteSpace=wrap;html=1;fillColor=#fbe5d6;strokeColor=#c55a11;fontStyle=1;",
    "decision": "rhombus;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;",
    "gate": "shape=hexagon;perimeter=hexagonPerimeter2;whiteSpace=wrap;html=1;size=0.15;fillColor=#f8cecc;strokeColor=#b85450;fontStyle=1;",
    "worker": "rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;",
    "fail": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;",
    "terminal": "ellipse;whiteSpace=wrap;html=1;fillColor=#000000;fontColor=#ffffff;",
    "note": "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#ffffcc;strokeColor=#999999;align=left;spacingLeft=6;",
    "state": "rounded=1;arcSize=40;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "title": "text;html=1;fontSize=18;fontStyle=1;align=left;verticalAlign=middle;",
}
GROUP_STYLE = ("rounded=0;whiteSpace=wrap;html=1;fillColor=none;dashed=1;strokeColor={c};verticalAlign=top;"
               "align=left;spacingLeft=8;fontStyle=1;fontColor={c};container=1;")
EDGE_STYLE = "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;fontSize=10;labelBackgroundColor=#ffffff;"


class Page:
    def __init__(self, name: str, title: str):
        self.name, self.title = name, title
        self.cells: list[str] = []
        self.ids: set[str] = set()
        self._n = 0
        self.node(f"title", title, 20, 10, 900, 30, "title")

    def _id(self, base: str) -> str:
        self._n += 1
        return base if base not in self.ids else f"{base}_{self._n}"

    def group(self, gid, label, x, y, w, h, color="#6c8ebf"):
        self.ids.add(gid)
        self.cells.append(
            f'<mxCell id="{gid}" value="{escape(label, {chr(34): "&quot;"})}" style="{GROUP_STYLE.format(c=color)}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def node(self, nid, label, x, y, w=160, h=60, kind="service"):
        assert nid not in self.ids, nid
        self.ids.add(nid)
        val = escape(label, {'"': "&quot;"}).replace("\n", "&lt;br&gt;")
        self.cells.append(
            f'<mxCell id="{nid}" value="{val}" style="{STYLES[kind]}" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')

    def edge(self, s, t, label="", dashed=False, both=False, extra=""):
        assert s in self.ids and t in self.ids, (s, t)
        eid = self._id(f"e_{s}_{t}")
        self.ids.add(eid)
        style = EDGE_STYLE + ("dashed=1;" if dashed else "") + ("startArrow=block;startFill=1;" if both else "") + extra
        self.cells.append(
            f'<mxCell id="{eid}" value="{escape(label, {chr(34): "&quot;"})}" style="{style}" edge="1" parent="1" source="{s}" target="{t}">'
            f'<mxGeometry relative="1" as="geometry"/></mxCell>')

    def free_edge(self, x1, y1, x2, y2, label="", dashed=False, extra=""):
        eid = self._id(f"m{self._n}")
        self.ids.add(eid)
        style = "html=1;endArrow=block;endFill=1;fontSize=10;labelBackgroundColor=#ffffff;" + ("dashed=1;" if dashed else "") + extra
        self.cells.append(
            f'<mxCell id="{eid}" value="{escape(label, {chr(34): "&quot;"})}" style="{style}" edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1}" y="{y1}" as="sourcePoint"/>'
            f'<mxPoint x="{x2}" y="{y2}" as="targetPoint"/></mxGeometry></mxCell>')

    def xml(self, idx: int) -> str:
        body = "".join(self.cells)
        return (f'<diagram id="page{idx}" name="{escape(self.name)}"><mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" '
                f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1654" '
                f'pageHeight="1169" math="0" shadow="0"><root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}'
                f'</root></mxGraphModel></diagram>')


# ---- page builders ---------------------------------------------------------
def p1_context() -> Page:
    p = Page("1 System Context", "1. System context - Commercial Claims Triage")
    for i, (nid, lbl) in enumerate([("adj", "Claims adjuster"), ("siu", "SIU investigator"), ("ops", "Claims ops manager"),
                                    ("comp", "Compliance reviewer"), ("eng", "FDE / platform engineer")]):
        p.node(nid, lbl, 60, 80 + i * 130, 40, 70, "actor")
    p.node("cts", "Commercial Claims Triage System\n(route, triage, draft, approval gate)", 480, 330, 300, 120, "system")
    ext = [("legacy", "Legacy claims system\n(system of record)", "db", 980, 60),
           ("pas", "Policy administration system", "db", 980, 190),
           ("docs", "Claim document repository", "db", 980, 320),
           ("fraud", "Fraud data sources", "db", 980, 450),
           ("claude", "Claude API (Anthropic)", "llm", 980, 590),
           ("wq", "Adjuster work-queue tool", "ext", 500, 620),
           ("idp", "Identity provider (SSO/OIDC)", "ext", 500, 110)]
    for nid, lbl, k, x, y in ext:
        p.node(nid, lbl, x, y, 200, 80 if k == "db" else 60, k)
    p.edge("legacy", "cts", "new claims (poll / events)")
    p.edge("cts", "legacy", "approved outcome write-back", dashed=True)
    p.edge("cts", "pas", "read policy terms")
    p.edge("cts", "docs", "read documents")
    p.edge("cts", "fraud", "read fraud indicators")
    p.edge("cts", "claude", "LLM inference (HTTPS)")
    p.edge("cts", "wq", "approval + manual-queue tasks")
    p.edge("idp", "cts", "SSO tokens")
    for nid, lbl in [("adj", "review / approve / edit / reject"), ("siu", "fraud referrals"), ("ops", "dashboards, alerts"),
                     ("comp", "traces, audit records"), ("eng", "operate, replay")]:
        p.edge(nid, "cts", lbl)
    return p


def p2_containers() -> Page:
    p = Page("2 Containers", "2. Container / logical architecture")
    p.group("g_ext", "External / existing systems", 1240, 60, 260, 620, "#666666")
    for i, (nid, lbl, k) in enumerate([("legacy", "Legacy claims system", "db"), ("pas", "Policy admin system", "db"),
                                       ("docrepo", "Document repository", "db"), ("fraudsrc", "Fraud data sources", "db"),
                                       ("claude", "Claude API", "llm")]):
        p.node(nid, lbl, 1280, 100 + i * 115, 180, 80 if k == "db" else 60, k)
    p.group("g_int", "Integration layer", 20, 60, 300, 620, "#9673a6")
    p.node("adapter", "Legacy Claims Adapter\npoll/CDC, rate limit, backoff", 50, 110, 240, 70)
    p.node("retryq", "Intake retry queue + DLQ", 50, 230, 240, 50, "queue")
    p.node("bus", "Claim event queue\n(ClaimReceived)", 50, 330, 240, 60, "queue")
    p.node("publisher", "Outcome Publisher\noutbox relay, approval-gated", 50, 560, 240, 70)
    p.group("g_core", "Triage runtime (LangGraph workers, Python)", 360, 60, 520, 420, "#6c8ebf")
    p.node("api", "Triage API\nstart / resume / status", 390, 110, 200, 60)
    p.node("tgraph", "Triage Graph\nrouter, simple workflow,\ncomplex orchestrator + workers,\napproval gate", 390, 220, 220, 110, "system")
    p.node("guard", "Guardrails\ncaps, token budgets, retries", 650, 110, 200, 60, "fail")
    p.node("tools", "Tool Gateway\npolicy, documents, fraud, OCR", 650, 240, 200, 60)
    p.node("llm", "LLM Client\nmodel tiering, cost metering", 650, 370, 200, 60, "llm")
    p.group("g_hum", "Human-in-the-loop", 360, 520, 520, 160, "#b85450")
    p.node("wb", "Adjuster Workbench\nweb UI + BFF", 390, 580, 200, 60, "worker")
    p.node("wq", "Work-queue tool\napproval + manual queues", 650, 580, 200, 60, "ext")
    p.group("g_data", "Data and observability", 20, 720, 1480, 180, "#d6b656")
    data = [("ckpt", "Postgres\nLangGraph checkpointer"), ("opdb", "Postgres operational DB\nruns, decisions, outbox"),
            ("obj", "Object storage\ndocument text cache"), ("trace", "Trace store\nOTel / LangSmith"),
            ("audit", "Append-only audit store\n(WORM)"), ("mart", "Reporting mart\ndashboards, alerts")]
    for i, (nid, lbl) in enumerate(data):
        p.node(nid, lbl, 60 + i * 240, 770, 190, 90, "db")
    p.edge("legacy", "adapter", "new claims")
    p.edge("adapter", "retryq", "transient failure")
    p.edge("retryq", "adapter", "retry", dashed=True)
    p.edge("adapter", "bus", "ClaimReceived")
    p.edge("bus", "api", "start run")
    p.edge("api", "tgraph")
    p.edge("tgraph", "guard")
    p.edge("tgraph", "tools")
    p.edge("tgraph", "llm")
    p.edge("llm", "claude", "HTTPS")
    for t in ("pas", "docrepo", "fraudsrc"):
        p.edge("tools", t, "read-only")
    p.edge("tools", "obj", "cache")
    p.edge("tgraph", "ckpt", "checkpoint every node", both=True)
    p.edge("tgraph", "opdb", "runs, decisions, outbox")
    p.edge("tgraph", "wq", "interrupt: approval task")
    p.edge("wb", "wq", both=True)
    p.edge("wb", "api", "decision (resume)")
    p.edge("opdb", "publisher", "outbox rows")
    p.edge("publisher", "adapter", "approved outcome")
    p.edge("tgraph", "trace", "spans", dashed=True)
    p.edge("opdb", "audit", "CDC", dashed=True)
    p.edge("opdb", "mart", "ETL", dashed=True)
    p.edge("trace", "mart", "cost, latency", dashed=True)
    return p


def p3_graph() -> Page:
    p = Page("3 Agent Graph", "3. Triage graph - router, simple workflow, orchestrator-workers (LangGraph)")
    p.node("start", "start", 620, 60, 60, 40, "terminal")
    p.node("load", "load_claim\nnormalize intake", 570, 130, 160, 50)
    p.node("route", "router\nrules then classifier", 565, 210, 170, 100, "decision")
    p.group("g_s", "Simple path - fixed workflow", 40, 340, 420, 470, "#82b366")
    p.node("ex", "simple.extract", 160, 380, 180, 50, "worker")
    p.node("v1", "validate\nextraction", 185, 455, 130, 70, "decision")
    p.node("cov", "simple.check_coverage\ncite policy sections", 160, 555, 180, 55, "worker")
    p.node("v2", "validate\ncoverage", 185, 635, 130, 70, "decision")
    p.node("dr", "simple.draft", 160, 735, 180, 50, "worker")
    p.group("g_c", "Complex path - orchestrator-workers", 520, 340, 760, 470, "#6c8ebf")
    p.node("orch", "complex.orchestrator\nplan structured handoffs", 800, 380, 200, 60, "system")
    p.node("wd", "worker.documents\nwrites state.documents", 550, 500, 200, 60, "worker")
    p.node("wc", "worker.coverage\nwrites state.coverage", 800, 500, 200, 60, "worker")
    p.node("wf", "worker.fraud_signals\nwrites state.fraud", 1050, 500, 200, 60, "worker")
    p.node("merge", "complex.merge\n(orchestrator only)", 800, 620, 200, 55, "system")
    p.node("wdr", "worker.drafting\nwrites state.draft", 800, 730, 200, 55, "worker")
    p.node("gate", "approval_gate\ninterrupt() - wait for adjuster", 520, 860, 260, 70, "gate")
    p.node("rec", "record_decision\n+ enqueue outbox", 380, 980, 180, 55)
    p.node("back", "return_to_adjuster_queue", 740, 980, 200, 55)
    p.node("manual", "manual_queue\nreason + last step", 1340, 620, 180, 60, "fail")
    p.node("end", "end", 620, 1080, 60, 40, "terminal")
    p.node("guard", "Guardrail check on every node:\niteration cap, token budget,\nretries exhausted", 1320, 380, 220, 80, "note")
    p.edge("start", "load"); p.edge("load", "route")
    p.edge("route", "ex", "simple, confidence >= threshold")
    p.edge("route", "orch", "complex OR low confidence")
    p.edge("route", "manual", "cannot classify", dashed=True)
    p.edge("ex", "v1"); p.edge("v1", "cov", "pass"); p.edge("cov", "v2"); p.edge("v2", "dr", "pass")
    p.edge("v1", "manual", "fail", dashed=True); p.edge("v2", "manual", "fail", dashed=True)
    for w in ("wd", "wc", "wf"):
        p.edge("orch", w, "Send (parallel)")
        p.edge(w, "merge")
    p.edge("merge", "wdr")
    p.edge("dr", "gate"); p.edge("wdr", "gate")
    p.edge("gate", "rec", "approve / edit"); p.edge("gate", "back", "reject")
    p.edge("rec", "end"); p.edge("back", "end"); p.edge("manual", "end")
    p.edge("guard", "manual", "breach", dashed=True)
    return p


def sequence_page(name, title, parts, msgs, notes=(), frames=()) -> Page:
    """parts: [(id,label)], msgs: [(from,to,label,reply)], frames: [(label, first_msg_idx, last_msg_idx)]."""
    p = Page(name, title)
    gap, x0, y0, step = 170, 40, 70, 42
    xs = {}
    height = 120 + step * (len(msgs) + 2)
    for i, (pid, lbl) in enumerate(parts):
        x = x0 + i * gap
        xs[pid] = x + 70
        p.ids.add(pid)
        p.cells.append(
            f'<mxCell id="{pid}" value="{escape(lbl)}" style="shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;'
            f'container=0;collapsible=0;recursiveResize=0;outlineConnect=0;size=50;fillColor=#dae8fc;strokeColor=#6c8ebf;" '
            f'vertex="1" parent="1"><mxGeometry x="{x}" y="{y0}" width="140" height="{height}" as="geometry"/></mxCell>')
    for idx, (a, b, lbl, reply) in enumerate(msgs):
        y = y0 + 80 + idx * step
        label = f"{idx + 1}. {lbl}"
        if a == b:
            p.free_edge(xs[a], y, xs[a] + 1, y + 20, label,
                        extra=f"edgeStyle=none;curved=0;align=left;spacingLeft=4;")
            # self-call: draw as small loop using waypoints
            p.cells[-1] = p.cells[-1].replace('<mxGeometry relative="1" as="geometry">',
                                              f'<mxGeometry relative="1" as="geometry"><Array as="points"><mxPoint x="{xs[a] + 40}" y="{y}"/>'
                                              f'<mxPoint x="{xs[a] + 40}" y="{y + 20}"/></Array>')
        else:
            p.free_edge(xs[a], y, xs[b], y, label, dashed=reply,
                        extra="verticalAlign=bottom;" + ("endArrow=open;endFill=0;" if reply else ""))
    for (lbl, i1, i2) in frames:
        top = y0 + 80 + i1 * step - 24
        bot = y0 + 80 + i2 * step + 14
        p.node(p._id("frame"), lbl, x0 + 40, top, gap * len(parts) - 60, bot - top,
               "note")
        p.cells[-1] = p.cells[-1].replace(STYLES["note"],
                                          "shape=umlFrame;whiteSpace=wrap;html=1;width=150;height=24;fillColor=none;strokeColor=#9673a6;")
    for (lbl, after_idx, pa, pb) in notes:
        y = y0 + 80 + after_idx * step + 14
        x1, x2 = sorted((xs[pa], xs[pb]))
        p.node(p._id("note"), lbl, x1 - 60, y, x2 - x1 + 120, 34, "note")
    return p


def p4_seq_simple() -> Page:
    parts = [("L", "Legacy claims system"), ("A", "Legacy adapter"), ("Q", "Claim event queue"), ("G", "Triage graph"),
             ("C", "Checkpointer (Postgres)"), ("T", "Tool gateway"), ("M", "Claude API"), ("W", "Work queue / Workbench")]
    msgs = [("A", "L", "poll new claims (rate limited)", False), ("L", "A", "claim + document refs", True),
            ("A", "Q", "ClaimReceived (idempotency key = claim_id)", False), ("Q", "G", "start run, thread_id = claim_id", False),
            ("G", "C", "checkpoint (load_claim)", False), ("G", "M", "router classification (small tier)", False),
            ("M", "G", "simple, confidence 0.97, reason", True), ("G", "C", "checkpoint (router)", False),
            ("G", "T", "fetch documents and text", False), ("G", "M", "extract claim fields (structured output)", False),
            ("G", "G", "validate extraction", False), ("G", "C", "checkpoint (extract)", False),
            ("G", "T", "get policy coverages", False), ("G", "M", "coverage check with cited sections", False),
            ("G", "C", "checkpoint (check_coverage)", False), ("G", "M", "draft outcome", False),
            ("G", "C", "checkpoint (draft)", False), ("G", "W", "create approval task", False),
            ("G", "C", "checkpoint (interrupt, run paused)", False)]
    notes = [("Run sleeps at checkpoint; no compute held while waiting for the adjuster", len(msgs) - 1, "G", "W")]
    return sequence_page("4 Seq Simple", "4. Sequence - simple claim to approval gate", parts, msgs, notes)


def p5_seq_complex() -> Page:
    parts = [("G", "Orchestrator node"), ("D", "Documents worker"), ("V", "Coverage worker"), ("F", "Fraud-signal worker"),
             ("R", "Drafting worker"), ("C", "Checkpointer"), ("W", "Adjuster Workbench"), ("O", "Operational DB + outbox"),
             ("P", "Outcome publisher"), ("L", "Legacy claims system")]
    msgs = [("G", "C", "checkpoint (plan: 3 handoffs)", False),
            ("G", "D", "Handoff(task, inputs, return schema)", False), ("D", "G", "state.documents", True),
            ("G", "V", "Handoff(task, inputs, return schema)", False), ("V", "G", "state.coverage", True),
            ("G", "F", "Handoff(task, inputs, return schema)", False), ("F", "G", "state.fraud (indicators + evidence)", True),
            ("G", "C", "checkpoint (merge; missing = incomplete)", False), ("G", "R", "Handoff(merged findings)", False),
            ("R", "G", "state.draft", True), ("G", "C", "checkpoint (draft)", False),
            ("G", "W", "approval task (evidence, fraud flags, SIU flag)", False),
            ("W", "G", "resume(thread_id, approve with edits)", False),
            ("G", "O", "insert decision + outbox row (1 txn)", False), ("G", "C", "checkpoint (record_decision)", False),
            ("P", "O", "poll outbox", False), ("P", "L", "write approved outcome (idempotent)", False),
            ("L", "P", "ack", True), ("P", "O", "mark outbox row sent", False)]
    frames = [("par - parallel fan-out (Send)", 1, 6)]
    notes = [("interrupt() - run paused at checkpoint", 11, "G", "C")]
    return sequence_page("5 Seq Complex", "5. Sequence - complex claim, approval and write-back", parts, msgs, notes, frames)


def p6_lifecycle() -> Page:
    p = Page("6 Run Lifecycle", "6. Claim triage run lifecycle (state machine)")
    p.node("s0", "", 80, 300, 30, 30, "terminal")
    st = [("Received", 160, 290), ("IntakeRetry", 160, 450), ("Routing", 380, 290), ("SimpleTriage", 600, 180),
          ("ComplexTriage", 600, 400), ("ManualQueue", 600, 590), ("AwaitingApproval", 840, 290), ("Escalated", 840, 120),
          ("Approved", 1080, 220), ("Rejected", 1080, 380), ("WrittenBack", 1300, 220)]
    for nid, x, y in st:
        p.node(nid, nid, x, y, 150, 50, "fail" if nid == "ManualQueue" else "state")
    p.node("s1", "", 1340, 450, 30, 30, "terminal")
    for a, b, l in [("s0", "Received", ""), ("Received", "Routing", "run started"), ("Received", "IntakeRetry", "adapter failure"),
                    ("IntakeRetry", "Received", "retry succeeds"), ("IntakeRetry", "ManualQueue", "retries exhausted"),
                    ("Routing", "SimpleTriage", "simple and confident"), ("Routing", "ComplexTriage", "complex or low confidence"),
                    ("SimpleTriage", "AwaitingApproval", "draft ready"), ("ComplexTriage", "AwaitingApproval", "draft ready"),
                    ("SimpleTriage", "ManualQueue", "validation failed"), ("ComplexTriage", "ManualQueue", "cap / budget / API failure"),
                    ("AwaitingApproval", "Approved", "approve or edit"), ("AwaitingApproval", "Rejected", "reject with reason"),
                    ("AwaitingApproval", "Escalated", "deadline near"), ("Escalated", "AwaitingApproval", "reassigned"),
                    ("Approved", "WrittenBack", "outbox delivered"), ("Rejected", "s1", ""), ("ManualQueue", "s1", ""),
                    ("WrittenBack", "s1", "")]:
        p.edge(a, b, l)
    return p


def p7_data() -> Page:
    p = Page("7 Data Model", "7. Operational data model")
    ent = {
        "CLAIM_INTAKE": ["PK claim_id", "policy_ref", "loss_details (json)", "document_refs (json)", "received_at", "regulatory_due_at"],
        "TRIAGE_RUN": ["PK run_id", "FK claim_id", "thread_id", "path", "status", "iteration_count", "tokens_used", "cost_usd", "trace_id"],
        "ROUTING_DECISION": ["PK/FK run_id", "route", "confidence", "reason", "rules_version", "model_version"],
        "ROUTING_LABEL": ["PK/FK run_id", "corrected_route", "adjuster_id"],
        "WORKER_RESULT": ["PK id", "FK run_id", "worker", "status", "payload (json)", "model_version"],
        "FRAUD_INDICATOR": ["PK id", "FK worker_result_id", "indicator", "score", "evidence_ref (json)"],
        "DRAFT_OUTCOME": ["PK id", "FK run_id", "recommendation", "amount", "draft_text", "cited_sections (json)", "siu_flag"],
        "ADJUSTER_DECISION": ["PK id", "FK draft_id", "adjuster_id", "decision", "edits (json)", "reason", "decided_at"],
        "OUTBOX_EVENT": ["PK id", "FK decision_id (NOT NULL)", "status", "attempts"],
        "MANUAL_QUEUE_ITEM": ["PK id", "FK run_id", "reason", "last_step"],
        "COST_LEDGER": ["PK id", "FK run_id", "node", "model", "input_tokens", "output_tokens", "cost_usd"],
    }
    pos = {"CLAIM_INTAKE": (40, 80), "TRIAGE_RUN": (340, 80), "ROUTING_DECISION": (660, 60), "ROUTING_LABEL": (980, 60),
           "WORKER_RESULT": (660, 300), "FRAUD_INDICATOR": (980, 300), "DRAFT_OUTCOME": (340, 420),
           "ADJUSTER_DECISION": (660, 520), "OUTBOX_EVENT": (980, 540), "MANUAL_QUEUE_ITEM": (40, 420), "COST_LEDGER": (40, 620)}
    for name, fields in ent.items():
        x, y = pos[name]
        body = "<b>" + name + "</b><hr>" + "<br>".join(fields)
        p.ids.add(name)
        p.cells.append(
            f'<mxCell id="{name}" value="{escape(body, {chr(34): "&quot;"})}" style="rounded=0;whiteSpace=wrap;html=1;align=left;'
            f'verticalAlign=top;spacingLeft=6;fillColor=#ffffff;strokeColor=#6c8ebf;fontSize=11;" vertex="1" parent="1">'
            f'<mxGeometry x="{x}" y="{y}" width="250" height="{30 + 16 * len(fields)}" as="geometry"/></mxCell>')
    er = "endArrow=ERmany;startArrow=ERmandOne;endFill=0;startFill=0;"
    er1 = "endArrow=ERzeroToOne;startArrow=ERmandOne;endFill=0;startFill=0;"
    for a, b, l, s in [("CLAIM_INTAKE", "TRIAGE_RUN", "triaged by", er), ("TRIAGE_RUN", "ROUTING_DECISION", "has", er1),
                       ("ROUTING_DECISION", "ROUTING_LABEL", "corrected by", er1), ("TRIAGE_RUN", "WORKER_RESULT", "produces", er),
                       ("WORKER_RESULT", "FRAUD_INDICATOR", "contains", er), ("TRIAGE_RUN", "DRAFT_OUTCOME", "produces", er1),
                       ("DRAFT_OUTCOME", "ADJUSTER_DECISION", "decided by", er1), ("ADJUSTER_DECISION", "OUTBOX_EVENT", "emits", er1),
                       ("TRIAGE_RUN", "MANUAL_QUEUE_ITEM", "falls back to", er), ("TRIAGE_RUN", "COST_LEDGER", "meters", er)]:
        p.edge(a, b, l, extra=s)
    p.node("ckpt_note", "LangGraph checkpoint tables (checkpoints, checkpoint_writes, checkpoint_blobs) are library-managed, keyed by thread_id = claim_id.",
           980, 700, 300, 80, "note")
    return p


def p8_deploy() -> Page:
    p = Page("8 Deployment", "8. Deployment view (cloud-neutral, Kubernetes in private VPC - assumption)")
    p.group("g_corp", "Carrier corporate network", 20, 60, 300, 620, "#666666")
    p.node("users", "Adjusters, SIU, ops, compliance", 140, 90, 40, 70, "actor")
    p.node("idp", "Identity provider (OIDC)", 60, 220, 220, 50, "ext")
    p.node("legacy", "Legacy claims system", 60, 320, 220, 80, "db")
    p.node("pas", "Policy admin system", 60, 440, 220, 80, "db")
    p.node("docrepo", "Document repository", 60, 560, 220, 80, "db")
    p.group("g_vpc", "Private cloud VPC", 360, 60, 1000, 820, "#6c8ebf")
    p.group("g_k8s", "Kubernetes cluster", 390, 100, 560, 440, "#82b366")
    p.node("ing", "Internal ingress / WAF", 410, 140, 160, 50)
    p.node("wbpod", "workbench-ui + bff\n(2+ replicas)", 600, 140, 160, 50)
    p.node("apipod", "triage-api\n(2+ replicas)", 780, 140, 150, 50)
    p.node("adapterpod", "legacy-adapter\n(leader-elected poller)", 410, 260, 160, 60)
    p.node("workers", "triage-workers\nLangGraph runtime\nHPA on queue depth", 640, 260, 180, 70, "system")
    p.node("pubpod", "outcome-publisher\n(2 replicas)", 410, 410, 160, 50)
    p.node("otel", "otel-collector", 780, 430, 150, 50)
    p.node("mq", "Managed message queue\nevents, retry, DLQ", 400, 590, 200, 60, "queue")
    p.node("pg", "Managed Postgres HA\ncheckpointer + operational DB", 640, 580, 200, 90, "db")
    p.node("s3", "Object storage\nSSE AES-256", 1000, 140, 160, 80, "db")
    p.node("audit", "WORM audit bucket", 1000, 260, 160, 80, "db")
    p.node("dw", "Reporting warehouse + BI", 1000, 380, 160, 80, "db")
    p.node("kms", "KMS / secrets manager", 1000, 510, 160, 50, "ext")
    p.node("egress", "Egress proxy\n(allow-list)", 1000, 620, 160, 50, "fail")
    p.node("claude", "Claude API", 1420, 620, 160, 60, "llm")
    for a, b, l, d in [("users", "ing", "HTTPS", False), ("idp", "ing", "OIDC", True), ("ing", "wbpod", "", False),
                       ("wbpod", "apipod", "", False), ("apipod", "workers", "resume", False),
                       ("adapterpod", "legacy", "poll / write-back", False), ("adapterpod", "mq", "ClaimReceived", False),
                       ("mq", "workers", "consume", False), ("workers", "pg", "checkpoints, state", False),
                       ("workers", "s3", "doc text cache", False), ("workers", "pas", "read-only", False),
                       ("workers", "docrepo", "read-only", False), ("workers", "egress", "", False),
                       ("egress", "claude", "TLS 1.2+", False), ("pubpod", "pg", "outbox", False),
                       ("pubpod", "adapterpod", "approved outcome", False), ("workers", "otel", "spans", True),
                       ("otel", "dw", "metrics, cost", True), ("pg", "audit", "CDC", True), ("kms", "workers", "secrets, keys", True)]:
        p.edge(a, b, l, dashed=d)
    return p


def p9_trust() -> Page:
    p = Page("9 Trust Boundaries", "9. Security and trust boundaries")
    p.group("tb1", "TB1: Corporate users (SSO, RBAC)", 20, 60, 220, 520, "#6c8ebf")
    for i, (nid, lbl) in enumerate([("adj", "Adjuster"), ("siu", "SIU"), ("comp", "Compliance (read-only)")]):
        p.node(nid, lbl, 110, 110 + i * 160, 40, 70, "actor")
    p.group("tb2", "TB2: Triage platform (private VPC)", 300, 60, 560, 520, "#82b366")
    p.node("wb", "Workbench BFF\nauthZ per claim", 330, 120, 200, 60)
    p.node("appr", "Approval service\nONLY path to outbox", 330, 300, 200, 60, "gate")
    p.node("rt", "Triage runtime", 620, 120, 200, 60, "system")
    p.node("tg", "Tool gateway\nread-only, allow-listed tools", 620, 300, 200, 60)
    p.node("red", "PII minimiser / redactor", 620, 460, 200, 60, "fail")
    p.group("tb3", "TB3: Systems of record (corporate)", 920, 60, 260, 400, "#666666")
    p.node("legacy", "Legacy claims", 960, 100, 180, 80, "db")
    p.node("pas", "Policy admin", 960, 220, 180, 80, "db")
    p.node("fraud", "Fraud data", 960, 340, 180, 80, "db")
    p.group("tb4", "TB4: External AI provider", 920, 500, 260, 120, "#c55a11")
    p.node("claude", "Claude API\nzero data retention terms", 960, 540, 180, 60, "llm")
    p.edge("adj", "wb", "OIDC + MFA, TLS 1.2+")
    p.edge("siu", "wb", "OIDC, SIU role")
    p.edge("comp", "wb", "OIDC, auditor role")
    p.edge("wb", "appr", "decision + adjuster identity")
    p.edge("rt", "tg", "read-only service account")
    p.edge("tg", "pas"); p.edge("tg", "fraud")
    p.edge("rt", "red"); p.edge("red", "claude", "TLS, minimum necessary data")
    p.edge("appr", "legacy", "approved outcomes only, mTLS")
    p.edge("rt", "legacy", "NO write path", dashed=True, extra="endArrow=cross;strokeColor=#b85450;fontColor=#b85450;")
    return p


def build_drawio() -> None:
    pages = [p1_context(), p2_containers(), p3_graph(), p4_seq_simple(), p5_seq_complex(), p6_lifecycle(),
             p7_data(), p8_deploy(), p9_trust()]
    xml = ('<?xml version="1.0" encoding="UTF-8"?>\n<mxfile host="app.diagrams.net" agent="build_diagrams.py" version="24.0.0">'
           + "".join(pg.xml(i + 1) for i, pg in enumerate(pages)) + "</mxfile>\n")
    ET.fromstring(xml.split("\n", 1)[1])  # well-formedness check
    DRAWIO.parent.mkdir(exist_ok=True)
    DRAWIO.write_text(xml, encoding="utf-8")
    print(f"wrote {DRAWIO} with {len(pages)} pages")


if __name__ == "__main__":
    extract_mermaid()
    build_drawio()
    print(f"wrote {len(MMD_NAMES)} mermaid files to {MMD_DIR}")
