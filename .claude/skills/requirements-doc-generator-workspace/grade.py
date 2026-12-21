"""Programmatic grader for requirements-doc-generator evals.

Usage: python grade.py <iteration_dir>
Writes grading.json into every <eval>/<config>/ run directory and
eval_metadata.json into every <eval>/ directory.
"""
import json
import re
import sys
from pathlib import Path


def section(md, name):
    m = re.search(rf"^#+\s*([\d.]+\s*)?{name}.*?$(.*?)(?=^#{{1,2}}\s|\Z)", md, re.I | re.M | re.S)
    return m.group(2) if m else ""


def us_blocks(md):
    parts = re.split(r"(?=\bUS-[A-Z0-9-]*\d+\b[^|\n]*\n)", md)
    return [p for p in parts if re.match(r"US-[A-Z0-9-]*\d+", p)]


COMMON = [
    ("Output is a single Markdown file", lambda md, n: (n == 1, f"{n} .md file(s)")),
    ("Functional requirements have unique IDs (>=5)",
     lambda md, n: (len(set(re.findall(r"\bFR-[A-Z0-9-]*\d+", md))) >= 5, f"{len(set(re.findall(r'\bFR-[A-Z0-9-]*\d+', md)))} unique FR IDs")),
    ("Non-functional requirements have unique IDs (>=3)",
     lambda md, n: (len(set(re.findall(r"\bNFR-[A-Z0-9-]*\d+", md))) >= 3, f"{len(set(re.findall(r'\bNFR-[A-Z0-9-]*\d+', md)))} unique NFR IDs")),
    ("Every user story has its own >=2 Given/When/Then criteria",
     lambda md, n: (lambda b: (bool(b) and all(len(re.findall(r"\bGiven\b", x)) >= 2 for x in b),
                               f"{len(b)} story blocks; given-counts {[len(re.findall(r'Given', x)) for x in b][:12]}"))(us_blocks(md))),
    ("MoSCoW priorities used (Must and Should present)",
     lambda md, n: (bool(re.search(r"\bMust\b", md)) and bool(re.search(r"\bShould\b", md)), "checked Must/Should tokens")),
    ("Has an Open Questions section with content",
     lambda md, n: (len(section(md, "Open Questions").strip()) > 40, f"{len(section(md, 'Open Questions').strip())} chars")),
    ("Has an Assumptions section with content",
     lambda md, n: (len(section(md, "Assumptions").strip()) > 40, f"{len(section(md, 'Assumptions').strip())} chars")),
    ("Requirements are traced to sources (Source column + inferred/derived tags)",
     lambda md, n: (bool(re.search(r"\|\s*Source\s*\|", md, re.I)) and bool(re.search(r"inferred|derived|assum", md, re.I)), "Source column + inferred/derived tags")),
]

SPECIFIC = {
    "eval-1-prompt-only-thin-input": [
        ("Price-drop threshold/frequency raised in Open Questions or Assumptions",
         lambda md, n: (bool(re.search(r"price", section(md, "Open Questions") + section(md, "Assumptions"), re.I)),
                        "searched 'price' in OQ+Assumptions")),
        ("Guest sign-up nudge captured as a requirement",
         lambda md, n: (bool(re.search(r"guest", md, re.I)) and bool(re.search(r"sign.?up|register|log.?in", md, re.I)), "guest + signup")),
    ],
    "eval-2-file-input-meeting-notes": [
        ("Customer signature capture is a Must",
         lambda md, n: (any(re.search(r"signature", l, re.I) and re.search(r"\bMust\b|\|\s*M\s*\|", l) for l in md.splitlines()), "line with signature+Must")),
        ("Offline operation with later sync is a requirement",
         lambda md, n: (bool(re.search(r"offline", md, re.I)) and bool(re.search(r"sync", md, re.I)), "offline + sync")),
        ("Route optimisation / parts inventory listed out of scope",
         lambda md, n: (bool(re.search(r"route", section(md, "Out of Scope") + section(md, "Non-Goals"), re.I)), "route in Out of Scope/Non-Goals")),
        ("Includes a Mermaid diagram", lambda md, n: ("```mermaid" in md, "mermaid fence")),
        ("Cites meeting-notes.txt as a source", lambda md, n: ("meeting-notes" in md, "filename present")),
    ],
    "eval-3-folder-input-with-conflict": [
        ("Second-approval threshold is 1000 EUR",
         lambda md, n: (bool(re.search(r"1[,.]?000\s*(EUR|€)|€\s*1[,.]?000", md)), "1000 EUR present")),
        ("500 vs 1000 EUR conflict is recorded",
         lambda md, n: (bool(re.search(r"500", md)) and bool(re.search(r"conflict|supersed|old policy|outdated|discrepan", md, re.I)), "500 + conflict wording")),
        ("Cites all three input filenames",
         lambda md, n: (all(f in md for f in ["01-email-from-cfo", "02-hr-notes", "03-it-constraints"]), "3 filenames")),
        ("EU data residency requirement present", lambda md, n: (bool(re.search(r"\bEU\b", md)) and bool(re.search(r"region|residen", md, re.I)), "EU + region")),
        ("10-year receipt retention requirement present", lambda md, n: (bool(re.search(r"10.?year|ten.?year", md, re.I)), "10 years")),
        ("Contractors excluded from submitting", lambda md, n: (bool(re.search(r"contractor", md, re.I)), "contractor mentioned")),
    ],
}


def main(it_dir):
    it = Path(it_dir)
    evals = json.load(open(Path(__file__).parent.parent / "ai-training-path/.claude/skills/requirements-doc-generator/evals/evals.json"))["evals"]
    by_name = {f"eval-{e['id']}-{e['name']}": e for e in evals}
    for ev_dir in sorted(p for p in it.iterdir() if p.is_dir() and p.name.startswith("eval-")):
        checks = COMMON + SPECIFIC.get(ev_dir.name, [])
        e = by_name[ev_dir.name]
        json.dump({"eval_id": e["id"], "eval_name": ev_dir.name, "prompt": e["prompt"],
                   "assertions": [c[0] for c in checks]}, open(ev_dir / "eval_metadata.json", "w"), indent=2)
        for cfg in sorted(p for p in ev_dir.iterdir() if p.is_dir()):
          for run in sorted(cfg.glob("run-*")):
            json.dump({"eval_id": e["id"], "eval_name": ev_dir.name, "prompt": e["prompt"],
                       "assertions": [c[0] for c in checks]}, open(run / "eval_metadata.json", "w"), indent=2)
            mds = list((run / "outputs").glob("**/*.md"))
            md = "\n".join(p.read_text(encoding="utf-8") for p in mds)
            exps = []
            for text, fn in checks:
                ok, ev = fn(md, len(mds))
                exps.append({"text": text, "passed": bool(ok), "evidence": ev})
            passed = sum(x["passed"] for x in exps)
            json.dump({"expectations": exps,
                       "summary": {"passed": passed, "failed": len(exps) - passed, "total": len(exps),
                                   "pass_rate": round(passed / len(exps), 3)}},
                      open(run / "grading.json", "w"), indent=2)
            print(f"{ev_dir.name:40s} {cfg.name:14s} {passed}/{len(exps)}")


if __name__ == "__main__":
    main(sys.argv[1])
