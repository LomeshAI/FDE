"""Generate the multi-page draw.io file for the Invoice Extraction Service HLSA.

Usage:  python generate_drawio.py [output_path]
Each page is one diagram. Re-run after editing the page definitions below.
"""
import sys
from pathlib import Path
from xml.sax.saxutils import escape

# ---------------------------------------------------------------- styles
S = {
    "person": "shape=umlActor;verticalLabelPosition=bottom;verticalAlign=top;html=1;outlineConnect=0;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "system": "rounded=1;whiteSpace=wrap;html=1;fillColor=#1f4e79;fontColor=#ffffff;strokeColor=#1f4e79;fontStyle=1;arcSize=8;",
    "container": "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;arcSize=8;",
    "component": "rounded=0;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;",
    "stretch": "rounded=1;whiteSpace=wrap;html=1;fillColor=#e1d5e7;strokeColor=#9673a6;dashed=1;arcSize=8;",
    "external": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f5f5f5;strokeColor=#666666;fontColor=#333333;arcSize=8;",
    "store": "shape=cylinder3;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=10;fillColor=#fff2cc;strokeColor=#d6b656;",
    "config": "shape=note;whiteSpace=wrap;html=1;size=14;fillColor=#fff2cc;strokeColor=#d6b656;",
    "boundary": "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=none;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;strokeColor=#1f4e79;fontStyle=1;",
    "zone_red": "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#f8cecc;opacity=40;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;strokeColor=#b85450;fontStyle=1;",
    "zone_amber": "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#ffe6cc;opacity=50;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;strokeColor=#d79b00;fontStyle=1;",
    "zone_green": "rounded=0;whiteSpace=wrap;html=1;dashed=1;fillColor=#d5e8d4;opacity=50;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;strokeColor=#82b366;fontStyle=1;",
    "node": "rounded=0;whiteSpace=wrap;html=1;fillColor=none;verticalAlign=top;align=left;spacingLeft=8;spacingTop=4;strokeColor=#333333;fontStyle=1;strokeWidth=2;",
    "gate": "rhombus;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;fontStyle=1;",
    "state": "rounded=1;whiteSpace=wrap;html=1;fillColor=#dae8fc;strokeColor=#6c8ebf;arcSize=30;",
    "state_ok": "rounded=1;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;arcSize=30;fontStyle=1;",
    "state_bad": "rounded=1;whiteSpace=wrap;html=1;fillColor=#f8cecc;strokeColor=#b85450;arcSize=30;fontStyle=1;",
    "start": "ellipse;html=1;fillColor=#000000;strokeColor=#000000;",
    "end": "ellipse;html=1;shape=endState;fillColor=#000000;strokeColor=#000000;",
    "entity": "rounded=0;whiteSpace=wrap;html=1;align=left;verticalAlign=top;spacingLeft=6;fillColor=#ffffff;strokeColor=#1f4e79;",
    "lifeline": "shape=umlLifeline;perimeter=lifelinePerimeter;whiteSpace=wrap;html=1;container=0;collapsible=0;recursiveResize=0;outlineConnect=0;size=40;fillColor=#dae8fc;strokeColor=#6c8ebf;",
    "frame": "shape=umlFrame;whiteSpace=wrap;html=1;width=150;height=24;fillColor=none;strokeColor=#9673a6;",
    "note": "shape=note;whiteSpace=wrap;html=1;size=12;fillColor=#ffffcc;strokeColor=#999999;align=left;spacingLeft=6;fontSize=11;",
    "title": "text;html=1;fontSize=18;fontStyle=1;align=left;verticalAlign=middle;",
    "legend": "text;html=1;fontSize=11;align=left;verticalAlign=top;whiteSpace=wrap;",
}
E = {
    "sync": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;fontSize=11;",
    "dash": "edgeStyle=orthogonalEdgeStyle;rounded=1;html=1;endArrow=block;endFill=1;dashed=1;fontSize=11;",
    "straight": "html=1;endArrow=block;endFill=1;fontSize=11;",
    "straight_dash": "html=1;endArrow=block;endFill=1;dashed=1;fontSize=11;",
    "msg": "html=1;endArrow=block;endFill=1;fontSize=11;align=left;verticalAlign=bottom;",
    "ret": "html=1;endArrow=open;endFill=0;dashed=1;fontSize=11;verticalAlign=bottom;",
    "assoc": "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERmany;startArrow=ERmandOne;endFill=0;fontSize=11;",
    "assoc1": "edgeStyle=entityRelationEdgeStyle;html=1;endArrow=ERzeroToOne;startArrow=ERmandOne;endFill=0;fontSize=11;",
}


class Page:
    def __init__(self, pid, name):
        self.pid, self.name, self.cells, self.n = pid, name, [], 0

    def _id(self):
        self.n += 1
        return f"{self.pid}-{self.n}"

    def node(self, label, x, y, w, h, style, cid=None, parent="1"):
        cid = cid or self._id()
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(label, {chr(34): "&quot;"})}" style="{S.get(style, style)}" vertex="1" parent="{parent}">'
            f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>'
        )
        return cid

    def edge(self, src, tgt, label="", style="sync", points=None):
        cid = self._id()
        pts = ""
        if points:
            pts = "<Array as=\"points\">" + "".join(f'<mxPoint x="{px}" y="{py}"/>' for px, py in points) + "</Array>"
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(label, {chr(34): "&quot;"})}" style="{E.get(style, style)}" edge="1" parent="1" source="{src}" target="{tgt}">'
            f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>'
        )
        return cid

    def free_edge(self, x1, y1, x2, y2, label="", style="msg"):
        """Edge defined by coordinates (used for sequence-diagram messages)."""
        cid = self._id()
        pts = ""
        if x1 == x2:  # self-call: loop out to the right
            pts = f'<Array as="points"><mxPoint x="{x1 + 40}" y="{y1}"/><mxPoint x="{x1 + 40}" y="{y2}"/></Array>'
        self.cells.append(
            f'<mxCell id="{cid}" value="{escape(label, {chr(34): "&quot;"})}" style="{E.get(style, style)}" edge="1" parent="1">'
            f'<mxGeometry relative="1" as="geometry"><mxPoint x="{x1}" y="{y1}" as="sourcePoint"/>'
            f'<mxPoint x="{x2}" y="{y2}" as="targetPoint"/>{pts}</mxGeometry></mxCell>'
        )

    def xml(self):
        body = "".join(self.cells)
        return (
            f'<diagram id="{self.pid}" name="{escape(self.name)}"><mxGraphModel dx="1400" dy="900" grid="1" gridSize="10" '
            f'guides="1" tooltips="1" connect="1" arrows="1" fold="1" page="1" pageScale="1" pageWidth="1654" pageHeight="1169" math="0" shadow="0">'
            f'<root><mxCell id="0"/><mxCell id="1" parent="0"/>{body}</root></mxGraphModel></diagram>'
        )


def legend(p, x, y, extra=""):
    p.node(
        "<b>Legend</b><br>Blue = in-scope service / container<br>Grey = external system<br>"
        "Yellow cylinder = data store / file output<br>Purple dashed = stretch goal (Could: FR-022..FR-024)" + extra,
        x, y, 330, 100, "legend",
    )


pages = []

# ---------------------------------------------------------------- 1. System context
p = Page("ctx", "01 System Context")
p.node("Invoice Extraction Service - System Context (C4 L1)", 40, 20, 900, 40, "title")
clerk = p.node("AP Clerk<br><i>resolves needs_review items</i>", 90, 160, 40, 70, "person")
fde = p.node("FDE / Operator<br><i>runs CLI, tunes model &amp; prices</i>", 90, 420, 40, 70, "person")
fin = p.node("Finance / Ops Owner<br><i>reads cost summary</i>", 90, 650, 40, 70, "person")
svc = p.node("<b>Invoice Extraction Service</b><br><br>Reads PDF &amp; scanned invoices, extracts fields via a forced Claude tool call, "
             "validates schema + business rules (Pydantic), retries once, routes failures to needs_review, logs tokens &amp; cost.",
             560, 370, 340, 170, "system")
src = p.node("<b>Supplier invoice source</b><br>Configured input folder<br>(PDF, PNG, JPEG)", 560, 120, 340, 80, "external")
api = p.node("<b>Anthropic Claude Messages API</b><br>api.anthropic.com<br>vision + tool use (Sonnet -&gt; Haiku)", 1100, 330, 300, 90, "external")
bat = p.node("<b>Claude Message Batches API</b><br>(stretch, FR-024)", 1100, 500, 300, 70, "stretch")
erp = p.node("<b>Downstream ERP / AP workflow</b><br>consumes valid records only<br><i>posting &amp; payment out of scope (BR-007)</i>", 560, 720, 340, 90, "external")
http = p.node("<b>Integrating system</b><br>HTTP client (stretch, FR-022)", 1100, 120, 300, 70, "stretch")
p.edge(src, svc, "reads invoice files (FR-001)")
p.edge(svc, api, "HTTPS: messages.create<br>tool_choice=record_invoice<br>(1-2 calls / invoice)")
p.edge(svc, bat, "submit / poll batch", "dash")
p.edge(http, svc, "POST /invoices (file)", "dash")
p.edge(svc, erp, "valid JSON records (FR-016)")
p.edge(fde, svc, "runs batch CLI,<br>configures models/prices")
p.edge(svc, clerk, "needs_review entries<br>with reasons + raw output")
p.edge(svc, fin, "run cost summary (FR-020)")
legend(p, 1100, 700)
pages.append(p)

# ---------------------------------------------------------------- 2. Containers
p = Page("cont", "02 Container / Logical Architecture")
p.node("Container / Logical Architecture (C4 L2)", 40, 20, 900, 40, "title")
p.node("Invoice Extraction Service (single Python 3.11+ deployable)", 260, 90, 900, 640, "boundary")
inp = p.node("<b>Input folder</b><br>input/*.pdf|png|jpg", 40, 200, 170, 90, "store")
cli = p.node("<b>CLI Runner</b><br>[Python, argparse]<br>iterates folder, one invoice at a time, prints summary", 300, 150, 230, 100, "container")
web = p.node("<b>HTTP API</b><br>[FastAPI + uvicorn]<br>POST /invoices<br>(stretch FR-022)", 300, 300, 230, 100, "stretch")
batch = p.node("<b>Batch Runner</b><br>[Python]<br>submit + poll Batches API<br>(stretch FR-024)", 300, 450, 230, 100, "stretch")
core = p.node("<b>Extraction Pipeline (core library)</b><br>[Python, anthropic SDK, Pydantic v2]<br>block builder - Claude client - validator - retry controller - router - cost tracker",
              620, 270, 300, 150, "container")
cfg = p.node("<b>Configuration</b><br>config.yaml: model IDs, prices/MTok, TOL, max_tokens, paths<br>env: ANTHROPIC_API_KEY", 620, 120, 300, 90, "config")
valid = p.node("<b>valid/</b><br>validated invoice JSON", 1000, 170, 140, 90, "store")
rev = p.node("<b>needs_review/</b><br>errors + attempts + raw response", 1000, 310, 140, 100, "store")
log = p.node("<b>logs/</b><br>usage_cost.jsonl<br>raw_calls.jsonl", 1000, 460, 140, 90, "store")
api = p.node("<b>Claude Messages API</b>", 1250, 270, 200, 70, "external")
bapi = p.node("<b>Message Batches API</b><br>(stretch)", 1250, 450, 200, 70, "stretch")
p.edge(inp, cli, "list files")
p.edge(cli, core, "process(file)")
p.edge(web, core, "process(upload)", "dash")
p.edge(batch, core, "validate + route results", "dash")
p.edge(cfg, core, "load at start-up", "dash")
p.edge(core, valid, "write")
p.edge(core, rev, "write")
p.edge(core, log, "append per call")
p.edge(core, api, "HTTPS 443")
p.edge(batch, bapi, "HTTPS 443", "dash", points=[(560, 580), (1350, 580)])
p.node("Process model: synchronous, sequential per invoice (NFR-003: max 2 model calls). Stateless between invoices; "
       "all state is on the file system, so the CLI, FastAPI and batch entry points share one pipeline and one set of validation rules (NFR-010).",
       300, 620, 840, 60, "note")
legend(p, 40, 760)
pages.append(p)

# ---------------------------------------------------------------- 3. Components
p = Page("comp", "03 Component View - Extraction Pipeline")
p.node("Component View - Extraction Pipeline (C4 L3)", 40, 20, 900, 40, "title")
p.node("Extraction Pipeline (package: invoice_extractor)", 40, 80, 1360, 640, "boundary")
loader = p.node("<b>InvoiceLoader</b><br>discover files, detect type (magic bytes), reject unsupported/blank -&gt; review (FR-001, FR-017)", 70, 130, 240, 90, "component")
blk = p.node("<b>ContentBlockBuilder</b><br>PDF -&gt; document block (base64)<br>image -&gt; base64 image block (FR-002)", 70, 280, 240, 90, "component")
prm = p.node("<b>PromptBuilder</b><br>system prompt (extract as printed, null if absent), record_invoice tool schema, cache_control (FR-004/006/023)", 70, 430, 240, 100, "component")
orch = p.node("<b>InvoiceProcessor (orchestrator)</b><br>per-invoice state machine, attempt counter, error isolation", 420, 270, 260, 110, "container")
cc = p.node("<b>ClaudeClient</b><br>anthropic SDK; tool_choice={type:tool,name:record_invoice}; finds tool_use block by type; stop_reason=max_tokens -&gt; failure; SDK retries for 429/5xx (FR-005/007/008)",
            790, 130, 280, 120, "component")
val = p.node("<b>InvoiceValidator</b><br>Pydantic Invoice / LineItem; BR-001 lines=subtotal, BR-002 subtotal+tax=total, BR-003 PO present, BR-004 types (FR-009..012)", 790, 290, 280, 110, "component")
rty = p.node("<b>RetryController</b><br>max 1 retry; builds tool_result is_error=true with all errors (FR-013)", 790, 440, 280, 80, "component")
rtr = p.node("<b>OutputRouter</b><br>writes valid/ or needs_review/, never both (FR-014..016)", 790, 560, 280, 80, "component")
cost = p.node("<b>UsageCostTracker</b><br>per-call tokens x price/MTok, cache read/write split (FR-018/019, BR-008)", 1130, 130, 240, 100, "component")
summ = p.node("<b>RunSummaryReporter</b><br>count, valid, review, tokens, total &amp; avg cost (FR-020)", 1130, 290, 240, 90, "component")
audit = p.node("<b>AuditLogger</b><br>raw request metadata + raw response, key redaction (FR-021, NFR-007)", 1130, 440, 240, 90, "component")
bsub = p.node("<b>BatchSubmitter</b><br>build batch requests, poll, feed results to validator (FR-024)", 420, 560, 260, 80, "stretch")
cfgc = p.node("<b>Settings</b><br>pydantic-settings: models, prices, TOL, paths", 420, 130, 260, 70, "config")
p.edge(orch, loader, "1 load")
p.edge(orch, blk, "2 build block")
p.edge(orch, prm, "3 build request")
p.edge(orch, cc, "4 extract(attempt n)")
p.edge(orch, val, "5 validate")
p.edge(orch, rty, "6 on failure, n=1")
p.edge(rty, cc, "re-call with tool_result", points=[(1100, 480), (1100, 190)])
p.edge(orch, rtr, "7 route")
p.edge(cc, cost, "usage")
p.edge(cc, audit, "raw call", points=[(1100, 230), (1100, 485)])
p.edge(cost, summ, "aggregate")
p.edge(bsub, val, "batch results", "dash")
p.edge(cfgc, orch, "", "dash")
pages.append(p)

# ---------------------------------------------------------------- 4. Sequence sync
p = Page("seq1", "04 Sequence - Extract, Validate, Retry, Route")
p.node("Sequence - synchronous extraction with one self-correcting retry", 40, 20, 1000, 40, "title")
parts = ["CLI Runner", "InvoiceProcessor", "ContentBlockBuilder", "ClaudeClient", "Claude Messages API", "InvoiceValidator", "UsageCostTracker", "OutputRouter"]
X = {}
for i, name in enumerate(parts):
    x = 40 + i * 170
    p.node(name, x, 80, 140, 1020, "lifeline")
    X[name] = x + 70
msgs = [
    ("CLI Runner", "InvoiceProcessor", "process(file)", "msg"),
    ("InvoiceProcessor", "ContentBlockBuilder", "build_block(file)", "msg"),
    ("ContentBlockBuilder", "InvoiceProcessor", "document | image block", "ret"),
    ("InvoiceProcessor", "ClaudeClient", "extract(block, attempt=1)", "msg"),
    ("ClaudeClient", "Claude Messages API", "messages.create(system, tools=[record_invoice], tool_choice)", "msg"),
    ("Claude Messages API", "ClaudeClient", "content[tool_use], usage, stop_reason", "ret"),
    ("ClaudeClient", "UsageCostTracker", "log(invoice, attempt 1, tokens, cost)", "msg"),
    ("ClaudeClient", "InvoiceProcessor", "tool_use.input (or failure)", "ret"),
    ("InvoiceProcessor", "InvoiceValidator", "validate(input)", "msg"),
    ("InvoiceValidator", "InvoiceProcessor", "Invoice | errors[]", "ret"),
]
y = 150
for a, b, lab, st in msgs:
    p.free_edge(X[a], y, X[b], y, lab, st)
    y += 45
# alt frame
fy = y
p.node("alt [errors after attempt 1]", 200, fy, 1100, 280, "frame")
y += 40
retry = [
    ("InvoiceProcessor", "ClaudeClient", "retry(tool_result is_error=true, errors)", "msg"),
    ("ClaudeClient", "Claude Messages API", "messages.create(history + tool_result)", "msg"),
    ("Claude Messages API", "ClaudeClient", "content[tool_use], usage", "ret"),
    ("ClaudeClient", "UsageCostTracker", "log(invoice, attempt 2)", "msg"),
    ("InvoiceProcessor", "InvoiceValidator", "validate(input2)", "msg"),
    ("InvoiceValidator", "InvoiceProcessor", "Invoice | errors[] (no 3rd attempt)", "ret"),
]
for a, b, lab, st in retry:
    p.free_edge(X[a], y, X[b], y, lab, st)
    y += 40
y = fy + 300
p.node("alt [valid] / [still invalid or unrecoverable]", 200, y, 1300, 130, "frame")
y += 40
p.free_edge(X["InvoiceProcessor"], y, X["OutputRouter"], y, "write_valid(record)  -> valid/", "msg")
y += 45
p.free_edge(X["InvoiceProcessor"], y, X["OutputRouter"], y, "write_review(file, errors, attempts, raw)  -> needs_review/", "msg")
y += 70
p.free_edge(X["CLI Runner"], y, X["UsageCostTracker"], y, "after last invoice: summary()  -> printed cost summary", "msg")
pages.append(p)

# ---------------------------------------------------------------- 5. Sequence batch (stretch)
p = Page("seq2", "05 Sequence - Batch Mode (stretch)")
p.node("Sequence - Message Batches API mode (stretch, FR-024 / NFR-010)", 40, 20, 1000, 40, "title")
parts = ["Batch Runner", "BatchSubmitter", "Message Batches API", "InvoiceValidator", "RetryController", "OutputRouter"]
X = {}
for i, name in enumerate(parts):
    x = 40 + i * 200
    p.node(name, x, 80, 160, 640, "lifeline")
    X[name] = x + 80
y = 150
for a, b, lab, st in [
    ("Batch Runner", "BatchSubmitter", "submit(all invoices)", "msg"),
    ("BatchSubmitter", "Message Batches API", "batches.create(requests, custom_id=invoice_id)", "msg"),
    ("Message Batches API", "BatchSubmitter", "batch_id", "ret"),
    ("BatchSubmitter", "Message Batches API", "poll status until ended", "msg"),
    ("Message Batches API", "BatchSubmitter", "results (per custom_id, usage)", "ret"),
    ("BatchSubmitter", "InvoiceValidator", "validate(each result)", "msg"),
    ("InvoiceValidator", "BatchSubmitter", "Invoice | errors[]", "ret"),
    ("BatchSubmitter", "RetryController", "failed items -> retry once (sync or 2nd batch)", "msg"),
    ("RetryController", "InvoiceValidator", "validate(retry result)", "msg"),
    ("BatchSubmitter", "OutputRouter", "route valid / needs_review", "msg"),
    ("Batch Runner", "BatchSubmitter", "summary incl. batch discount", "msg"),
]:
    p.free_edge(X[a], y, X[b], y, lab, st)
    y += 48
p.node("Same validation, retry cap and routing as synchronous mode (US-009 AC2). Cost tracker applies batch price multiplier from config.", 40, 740, 700, 50, "note")
pages.append(p)

# ---------------------------------------------------------------- 6. State lifecycle
p = Page("state", "06 Invoice Processing State Lifecycle")
p.node("Invoice processing lifecycle (per invoice)", 40, 20, 900, 40, "title")
st0 = p.node("", 60, 245, 30, 30, "start")
rec = p.node("Received", 140, 230, 130, 60, "state")
ld = p.node("Loaded<br>(block built)", 330, 230, 130, 60, "state")
ex1 = p.node("Extracting<br>attempt 1", 520, 230, 130, 60, "state")
va1 = p.node("Validating<br>attempt 1", 710, 230, 130, 60, "state")
ex2 = p.node("Retrying<br>attempt 2<br>(tool_result is_error)", 710, 420, 150, 70, "state")
va2 = p.node("Validating<br>attempt 2", 960, 420, 130, 60, "state")
ok = p.node("VALID<br>written to valid/", 960, 230, 150, 60, "state_ok")
nr = p.node("NEEDS_REVIEW<br>written to needs_review/", 520, 600, 190, 60, "state_bad")
endn = p.node("", 1200, 245, 30, 30, "end")
p.edge(st0, rec, "")
p.edge(rec, ld, "supported type")
p.edge(rec, nr, "unsupported / unreadable / blank", points=[(205, 630)])
p.edge(ld, ex1, "")
p.edge(ex1, va1, "tool_use returned")
p.edge(ex1, ex2, "API error after SDK retries / max_tokens", points=[(585, 455)])
p.edge(va1, ok, "passes all rules")
p.edge(va1, ex2, "schema or BR errors")
p.edge(ex2, va2, "tool_use returned")
p.edge(ex2, nr, "API error / max_tokens", points=[(785, 630)])
p.edge(va2, ok, "passes")
p.edge(va2, nr, "still failing (BR-006)", points=[(1025, 630)])
p.edge(ok, endn, "")
p.edge(nr, endn, "", points=[(1215, 630)])
p.node("Every transition into Extracting/Retrying produces one usage &amp; cost log entry. Terminal states are mutually exclusive (US-006).", 140, 720, 700, 40, "note")
pages.append(p)

# ---------------------------------------------------------------- 7. Data model
p = Page("data", "07 Data Model")
p.node("Logical data model (Pydantic models / JSON records)", 40, 20, 900, 40, "title")
inv = p.node("<b>Invoice</b> (tool schema + Pydantic)<hr>vendor_name: str (req)<br>invoice_number: str (req)<br>invoice_date: date | null<br>po_number: str | null (BR-003 required)<br>"
             "currency: str (ISO 4217) | null<br>subtotal: Decimal | null<br>tax: Decimal | null<br>total: Decimal (req)<br>line_items: list[LineItem]<hr>"
             "@model_validator: BR-001 sum(lines)=subtotal +/- TOL<br>BR-002 subtotal+tax=total +/- TOL", 60, 90, 330, 300, "entity")
li = p.node("<b>LineItem</b><hr>description: str<br>quantity: Decimal | null<br>unit_price: Decimal | null<br>amount: Decimal", 60, 470, 330, 120, "entity")
vr = p.node("<b>ValidRecord</b> (valid/&lt;invoice_id&gt;.json)<hr>invoice_id: str<br>source_file: str<br>run_id: str<br>attempts: int (1|2)<br>model: str<br>invoice: Invoice<br>extracted_at: datetime", 500, 90, 320, 190, "entity")
rv = p.node("<b>ReviewEntry</b> (needs_review/&lt;invoice_id&gt;.json)<hr>invoice_id: str<br>source_file: str<br>run_id: str<br>reason: enum(validation_failed, unreadable, unsupported, api_error, max_tokens)<br>"
            "errors: list[str]<br>attempts: int<br>raw_response: json | null<br>created_at: datetime", 500, 330, 320, 210, "entity")
at = p.node("<b>ApiCallLog</b> (logs/usage_cost.jsonl)<hr>run_id, invoice_id, attempt: int<br>model: str<br>input_tokens, output_tokens: int<br>cache_write_tokens, cache_read_tokens: int<br>"
            "stop_reason: str<br>cost: Decimal (4 dp)<br>status: ok | error<br>error: str | null<br>request_id: str<br>ts: datetime", 930, 90, 330, 230, "entity")
rs = p.node("<b>RunSummary</b> (printed + logs/run_&lt;id&gt;.json)<hr>run_id, started_at, ended_at<br>invoice_count, valid_count, review_count<br>total_input_tokens, total_output_tokens<br>total_cost, avg_cost_per_invoice", 930, 380, 330, 140, "entity")
pc = p.node("<b>PriceConfig</b> (config.yaml)<hr>model_id: str<br>p_in, p_out, p_cache_write, p_cache_read: Decimal per MTok<br>batch_multiplier: Decimal<br>tolerance (TOL): Decimal = 0.01", 930, 570, 330, 120, "entity")
p.edge(inv, li, "1 .. *", "straight")
p.edge(vr, inv, "contains 1", "straight")
p.edge(at, vr, "1..2 calls per invoice", "straight_dash")
p.edge(at, rv, "0..2 calls per invoice", "straight_dash")
p.edge(rs, at, "aggregates", "straight")
p.edge(pc, at, "prices cost", "straight_dash")
p.node("Join key across all records: invoice_id (hash of source file path + content) and run_id -&gt; NFR-009 traceability.", 60, 640, 700, 40, "note")
pages.append(p)

# ---------------------------------------------------------------- 8. Deployment
p = Page("dep", "08 Deployment View")
p.node("Deployment view - core release (CLI) and optional service mode", 40, 20, 900, 40, "title")
p.node("FDE workstation / AP-team VM (access-controlled, NFR-008)", 40, 80, 760, 520, "node")
p.node("Python 3.11+ virtualenv (anthropic, pydantic, pydantic-settings; fastapi+uvicorn optional)", 70, 130, 420, 280, "node")
cli = p.node("<b>invoice-extract CLI</b><br>python -m invoice_extractor run --input input/", 100, 180, 360, 70, "container")
fa = p.node("<b>uvicorn invoice_extractor.api:app</b><br>localhost:8000 (stretch)", 100, 290, 360, 70, "stretch")
fs = p.node("<b>Local file system</b><br>input/ valid/ needs_review/ logs/", 540, 150, 220, 110, "store")
cf = p.node("<b>config.yaml</b> + env<br>ANTHROPIC_API_KEY (from secret store / .env not committed)", 540, 300, 220, 90, "config")
p.node("Optional: same image as a container (Docker) on internal host; volumes mounted for input/ and outputs.", 70, 450, 700, 50, "note")
ant = p.node("<b>Anthropic API</b><br>https://api.anthropic.com<br>/v1/messages, /v1/messages/batches", 1000, 200, 280, 90, "external")
erp = p.node("<b>ERP / AP workflow</b><br>(picks up valid/ files, out of scope)", 1000, 420, 280, 80, "external")
p.edge(cli, fs, "read / write")
p.edge(cli, cf, "read", "dash")
p.edge(cli, ant, "HTTPS 443 / TLS 1.2+", points=[(900, 215), (900, 245)])
p.edge(fa, ant, "HTTPS 443", "dash", points=[(940, 325), (940, 270)])
p.edge(fs, erp, "file drop / pickup", "dash", points=[(650, 460), (1140, 460)])
pages.append(p)

# ---------------------------------------------------------------- 9. Security / trust boundaries
p = Page("sec", "09 Security and Trust Boundaries")
p.node("Security &amp; trust boundaries - LLM output is untrusted until validated (S2 p.7, p.18)", 40, 20, 1100, 40, "title")
p.node("Zone A - Untrusted input", 40, 90, 300, 420, "zone_red")
p.node("Zone B - Untrusted model output", 380, 90, 380, 420, "zone_amber")
p.node("Zone C - Trusted / validated", 980, 90, 360, 420, "zone_green")
sf = p.node("Supplier invoice files<br>(may be malformed, blank, oversized)", 70, 150, 240, 70, "external")
ld = p.node("InvoiceLoader checks:<br>type allow-list, size limit, page count", 70, 290, 240, 70, "component")
cl = p.node("Claude Messages API<br>(external processor)", 420, 150, 300, 60, "external")
raw = p.node("tool_use.input (raw JSON)<br>may be wrong, hallucinated, 'corrected' totals", 420, 290, 300, 70, "component")
gate = p.node("Validation gate<br>Pydantic + BR-001..004", 790, 260, 160, 130, "gate")
vo = p.node("valid/ records<br>(only path to ERP)", 1020, 150, 280, 60, "store")
ro = p.node("needs_review/<br>human decision (BR-007)", 1020, 290, 280, 70, "store")
lg = p.node("logs/ (redacted, no API key)", 1020, 410, 280, 60, "store")
p.edge(sf, ld, "")
p.edge(ld, cl, "base64 doc / image over TLS", points=[(365, 325), (365, 180)])
p.edge(cl, raw, "")
p.edge(raw, gate, "")
p.edge(gate, vo, "pass")
p.edge(gate, ro, "fail x2")
p.node("<b>Controls</b><br>- API key only from env / secret store; redacted from logs (NFR-007)<br>- Outputs + logs on access-controlled storage; retention TBD (NFR-008, OQ-7)<br>"
       "- Invoice content treated as data: prompt says ignore instructions inside documents (prompt-injection guard)<br>"
       "- No write path from model output to ERP/payment without validation + human (BR-007)<br>"
       "- Data sent to Anthropic: check commercial terms / zero-data-retention needs with Compliance<br>"
       "- Raw responses kept for audit, linked by invoice_id + request_id (NFR-009)",
       40, 560, 900, 150, "note")
pages.append(p)

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name("invoice-extraction-service-hlsa.drawio")
out.write_text(
    '<?xml version="1.0" encoding="UTF-8"?>\n<mxfile host="app.diagrams.net" agent="generate_drawio.py" version="24.0.0">'
    + "".join(pg.xml() for pg in pages) + "</mxfile>\n",
    encoding="utf-8",
)
print(f"wrote {out} with {len(pages)} pages")
