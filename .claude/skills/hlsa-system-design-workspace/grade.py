"""Programmatic grader for hlsa-system-design evals.

Usage: python grade.py <iteration_dir> <mermaid_checker_dir>
  mermaid_checker_dir must contain check.mjs + node_modules (mermaid, jsdom).
Writes grading.json into every <eval>/<config>/ run directory and eval_metadata.json per eval.
"""
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]  # repo root
EVALS = json.load(open(Path(__file__).resolve().parent.parent / "hlsa-system-design/evals/evals.json"))["evals"]


def collect(out):
    files = [p for p in out.rglob("*") if p.is_file()]
    drawios = [p for p in files if p.suffix.lower() in (".drawio",) or p.name.lower().endswith(".drawio.xml")]
    mmd_files = [p for p in files if p.suffix.lower() in (".mmd", ".mermaid")]
    mds = [p for p in files if p.suffix.lower() == ".md"]
    md_text = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in mds)
    md_blocks = re.findall(r"```mermaid\s*\n(.*?)```", md_text, re.S)
    mermaid = [p.read_text(encoding="utf-8", errors="replace") for p in mmd_files] or md_blocks
    # unique diagrams (normalise whitespace)
    uniq = {}
    for m in mermaid + md_blocks:
        uniq.setdefault(re.sub(r"\s+", " ", m.strip()), m)
    return drawios, mmd_files, md_text, md_blocks, list(uniq.values())


def drawio_info(p):
    try:
        root = ET.parse(p).getroot()
    except Exception as e:
        return None, f"XML error: {e}"
    pages = root.findall("diagram")
    vals = []
    for c in root.iter("mxCell"):
        vals.append(c.get("value") or "")
    compressed = sum(1 for d in pages if d.find("mxGraphModel") is None and (d.text or "").strip())
    return {"pages": len(pages), "names": [d.get("name") for d in pages], "text": " ".join(vals),
            "compressed": compressed}, None


def parse_mermaid(diagrams, checker, tmp):
    tmp.mkdir(parents=True, exist_ok=True)
    for f in tmp.glob("*.mmd"):
        f.unlink()
    for i, m in enumerate(diagrams):
        (tmp / f"d{i:02d}.mmd").write_text(m, encoding="utf-8")
    r = subprocess.run(["node", str(checker / "check.mjs"), str(tmp)], capture_output=True, text=True, cwd=checker)
    fails = [l for l in r.stdout.splitlines() if l.startswith("FAIL")]
    oks = [l for l in r.stdout.splitlines() if l.startswith("OK")]
    return len(oks), fails


def must_frs(prd):
    ids = set()
    for line in prd.splitlines():
        m = re.match(r"\|\s*(FR-\d+)\s*\|.*\|\s*Must\s*\|", line)
        if m:
            ids.add(m.group(1))
    return ids


def grade_run(run_dir, ev, checker):
    out = run_dir / "outputs"
    drawios, mmd_files, md, md_blocks, diagrams = collect(out)
    exp = []

    def add(text, passed, evidence):
        exp.append({"text": text, "passed": bool(passed), "evidence": evidence})

    add("Exactly one .drawio file produced", len(drawios) == 1, f"{len(drawios)} drawio file(s): {[p.name for p in drawios]}")
    info, err = (drawio_info(drawios[0]) if drawios else (None, "no file"))
    pages = info["pages"] if info else 0
    add("draw.io file is valid XML with >= 6 pages (one per diagram)", bool(info) and pages >= 6,
        f"{pages} pages {info['names'] if info else err}" + (f"; {info['compressed']} compressed pages" if info and info['compressed'] else ""))
    if run_dir.parents[1].name != "iteration-1":
        links = [p for p in out.rglob("*.editor-link.txt")]
        routed = 0
        if drawios:
            # only connector edges (with source+target) count; the builder never gives those waypoints
            routed = sum(1 for c in ET.parse(drawios[0]).getroot().iter("mxCell")
                         if c.get("edge") == "1" and c.get("source") and c.get("target")
                         and c.find("mxGeometry") is not None and c.find("mxGeometry").find("Array") is not None)
        add("draw.io pack finalized via draw.io MCP (editor link saved, connectors routed)", bool(links) and routed > 0,
            f"editor-link files: {[p.name for p in links]}; geometries with routed points: {routed}")
    add("At least 6 Mermaid diagrams provided", len(diagrams) >= 6,
        f"{len(diagrams)} unique diagrams ({len(mmd_files)} .mmd files, {len(md_blocks)} md blocks)")
    ok, fails = parse_mermaid(diagrams, checker, run_dir / "_mmdcheck") if diagrams else (0, ["none"])
    add("All Mermaid diagrams parse without syntax errors", diagrams and not fails,
        f"{ok} parsed OK; failures: {[f[:160] for f in fails][:4]}")
    n_mmd = len(mmd_files) if mmd_files else len(diagrams)
    add("draw.io pages and Mermaid diagrams correspond one-to-one (same count)", pages > 0 and pages == n_mmd,
        f"{pages} drawio pages vs {n_mmd} mermaid diagrams")
    alltxt = "\n".join(diagrams)
    nseq = len(re.findall(r"^\s*sequenceDiagram", alltxt, re.M))
    ner = len(re.findall(r"^\s*erDiagram", alltxt, re.M))
    add("Includes >= 2 sequence diagrams and a data model (ER) diagram", nseq >= 2 and ner >= 1, f"{nseq} sequence, {ner} ER")
    ads = set(re.findall(r"\b(?:AD|ADR)-?\d{1,3}\b", md))
    add("Architecture decisions recorded with ids (>= 3)", len(ads) >= 3, f"{len(ads)} decision ids: {sorted(ads)[:8]}")
    prd = (ROOT / ev["files"][0]).read_text(encoding="utf-8")
    musts = must_frs(prd)
    found = {f for f in musts if re.search(rf"\b{f}\b", md)}
    cov = len(found) / len(musts) if musts else 0
    add(">= 90% of the PRD's Must FRs are traced in the HLSA document", cov >= 0.9,
        f"{len(found)}/{len(musts)} Must FRs referenced; missing {sorted(musts - found)[:10]}")
    sec = re.search(r"^#{1,3}\s.*security", md, re.I | re.M)
    dep = re.search(r"^#{1,3}\s.*deploy", md, re.I | re.M)
    add("Has Security and Deployment sections", sec and dep, f"security heading={bool(sec)}, deployment heading={bool(dep)}")
    oq = re.search(r"^#{1,3}\s.*open questions", md, re.I | re.M)
    add("Has an Open Questions section", bool(oq), f"heading found={bool(oq)}")
    prop = len(re.findall(r"\bproposed\b|\bassum", md, re.I))
    add("Unspecified technology choices labelled proposed/assumption", prop >= 3, f"{prop} 'proposed'/'assum*' mentions")

    dtext = (alltxt + " " + (info["text"] if info else "")).lower()
    name = run_dir.parent.name
    if name.startswith("eval-1"):
        add("Diagrams show retry-once and needs_review routing", "retry" in dtext and re.search(r"needs.?review", dtext), "searched diagrams for retry + needs_review")
        add("Diagrams show per-invoice token/cost logging", re.search(r"cost", dtext) and re.search(r"token", dtext), "searched diagrams for cost + token")
        add("Diagrams show the forced tool call (record_invoice / tool_choice)", re.search(r"record_invoice|tool_choice|forced", dtext), "searched diagrams")
    elif name.startswith("eval-2"):
        add("Diagrams show EHR access as read-only", re.search(r"read.?only", dtext), "searched diagrams for read-only")
        add("Diagrams show human approval before write tools", re.search(r"approv", dtext) and re.search(r"book|referr", dtext), "approval + book/referral")
        add("Diagrams show per-user OAuth and a secrets vault", re.search(r"oauth", dtext) and "vault" in dtext, "oauth + vault")
        add("Diagrams show an audit log", re.search(r"audit", dtext), "audit")
        add("Document records the BAA dependency for PHI", re.search(r"\bBAA\b", md), "BAA in doc")
    elif name.startswith("eval-3"):
        workers = [w for w in ("document", "coverage", "fraud", "draft") if w in dtext]
        add("Diagrams show router, orchestrator and the 4 specialist workers", "router" in dtext and "orchestrat" in dtext and len(workers) == 4, f"workers found {workers}")
        add("Diagrams show the adjuster approval gate", re.search(r"adjuster", dtext) and re.search(r"approv", dtext), "adjuster + approval")
        add("Diagrams show checkpointing and manual-queue fallback", re.search(r"checkpoint", dtext) and re.search(r"manual", dtext), "checkpoint + manual")
        add("Includes a claim lifecycle state diagram", re.search(r"^\s*stateDiagram", alltxt, re.M), "stateDiagram present")

    passed = sum(e["passed"] for e in exp)
    g = {"expectations": exp, "summary": {"passed": passed, "failed": len(exp) - passed, "total": len(exp),
                                           "pass_rate": round(passed / len(exp), 2)}}
    t = run_dir / "timing.json"
    if t.exists():
        g["timing"] = json.loads(t.read_text())
    (run_dir / "grading.json").write_text(json.dumps(g, indent=2), encoding="utf-8")
    return g


def main(it_dir, checker):
    it, checker = Path(it_dir), Path(checker)
    by = {f"eval-{e['id']}-{e['name']}": e for e in EVALS}
    for ev_dir in sorted(p for p in it.iterdir() if p.is_dir() and p.name.startswith("eval-")):
        ev = by[ev_dir.name]
        cfgs = [c for c in sorted(ev_dir.iterdir()) if c.is_dir() and (c / "outputs").exists()]
        meta = {"eval_id": ev["id"], "eval_name": ev["name"], "prompt": ev["prompt"], "assertions": []}
        for cfg in cfgs:
            g = grade_run(cfg, ev, checker)
            meta["assertions"] = [e["text"] for e in g["expectations"]]
            # aggregate_benchmark expects run-N subfolders; mirror the files there
            run1 = cfg / "run-1"
            run1.mkdir(exist_ok=True)
            (run1 / "grading.json").write_text(json.dumps(g, indent=2), encoding="utf-8")
            if (cfg / "timing.json").exists():
                (run1 / "timing.json").write_text((cfg / "timing.json").read_text(), encoding="utf-8")
            print(f"{ev_dir.name}/{cfg.name}: {g['summary']['passed']}/{g['summary']['total']}")
            for e in g["expectations"]:
                if not e["passed"]:
                    print("   FAIL:", e["text"], "|", e["evidence"][:200])
        (ev_dir / "eval_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
