"""Coverage checks for a security architecture document.

Usage:
    python check_security_doc.py --doc <security-architecture.md> --spec <security-diagrams.json>
                                 [--hlsa <hlsa.md>] [--requirements <requirements.md>]

Checks what a security reviewer would otherwise check by hand:
  1. Every flow that crosses a trust boundary on a DFD page ("dfd": true) is
     labelled F-nn and analysed in the threat model section.
  2. Every threat row (T-nn) names at least one control (SC-nn).
  3. Every control row (SC-nn) maps to a NIST CSF 2.0 category (e.g. PR.AA)
     and an OWASP ASVS chapter (e.g. V6).
  4. Every control named by a threat is defined in the control catalogue.
  5. Every HLSA component (C-nn) is placed in a trust zone in the document.
  6. Every Security / Privacy NFR in the requirements is referenced.
  7. If the inputs describe an LLM, every OWASP LLM Top 10 item (LLM01-LLM10)
     is addressed.
  8. The document embeds one Mermaid block per diagram page.

Prints PASS/FAIL per check and exits 1 if any check fails.
"""

import argparse
import json
import re
import sys
from pathlib import Path

CSF = re.compile(r"\b(GV|ID|PR|DE|RS|RC)\.[A-Z]{2}\b")
ASVS = re.compile(r"\bV\d{1,2}\b")
LLM_SIGNALS = re.compile(r"(?i)\b(LLM|Claude|GPT|Gemini|language model|prompt injection|agent)\b")


def section(doc, heading_rx):
    """Text from the first ## heading matching heading_rx to the next ## heading."""
    m = re.search(r"(?im)^##\s+[^\n]*(" + heading_rx + r")[^\n]*$", doc)
    if not m:
        return ""
    rest = doc[m.end():]
    n = re.search(r"(?m)^##\s", rest)
    return rest[: n.start()] if n else rest


def table_rows(text, id_rx):
    """Map of id -> full row text for Markdown table rows whose first cell matches id_rx."""
    rows = {}
    for line in text.splitlines():
        m = re.match(r"\s*\|\s*(" + id_rx + r")\s*\|", line)
        if m:
            rows[m.group(1)] = line
    return rows


def crossing_flows(spec):
    flows, unlabeled = set(), []
    for d in spec.get("diagrams", []):
        if not d.get("dfd"):
            continue
        groups = {g["id"]: g for g in d.get("groups", [])}

        def top(gid):
            while gid and groups.get(gid, {}).get("parent"):
                gid = groups[gid]["parent"]
            return gid

        zone = {n["id"]: top(n.get("group")) for n in d.get("nodes", [])}
        for e in d.get("edges", []):
            if zone.get(e["from"]) != zone.get(e["to"]):
                m = re.match(r"\s*(F-\d+)", e.get("label", ""))
                if m:
                    flows.add(m.group(1))
                else:
                    unlabeled.append(f"{d['name']}: {e['from']} -> {e['to']}")
    return flows, unlabeled


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--doc", required=True)
    ap.add_argument("--spec", required=True)
    ap.add_argument("--hlsa")
    ap.add_argument("--requirements")
    a = ap.parse_args()

    doc = Path(a.doc).read_text(encoding="utf-8")
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8"))
    hlsa = Path(a.hlsa).read_text(encoding="utf-8") if a.hlsa else ""
    req = Path(a.requirements).read_text(encoding="utf-8") if a.requirements else ""
    results = []

    def check(name, ok, detail):
        results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")

    threat_sec = section(doc, r"threat")
    flows, unlabeled = crossing_flows(spec)
    missing = sorted(f for f in flows if not re.search(re.escape(f) + r"(?!\d)", threat_sec))
    check("1 boundary-crossing flows analysed",
          bool(flows) and not unlabeled and not missing,
          f"{len(flows)} crossing flows; unlabeled: {unlabeled or 'none'}; not in threat model: {missing or 'none'}"
          + ("" if flows else " (no page has \"dfd\": true)"))

    threats = table_rows(doc, r"T-\d+")
    no_ctrl = sorted(t for t, row in threats.items() if not re.search(r"SC-\d+", row))
    check("2 every threat has a control", bool(threats) and not no_ctrl,
          f"{len(threats)} threats; without control: {no_ctrl or 'none'}")

    controls = table_rows(doc, r"SC-\d+")
    unmapped = sorted(c for c, row in controls.items() if not (CSF.search(row) and ASVS.search(row)))
    check("3 controls mapped to NIST CSF 2.0 and ASVS", bool(controls) and not unmapped,
          f"{len(controls)} controls; missing a CSF category or ASVS chapter: {unmapped or 'none'}")

    named = {c for row in threats.values() for c in re.findall(r"SC-\d+", row)}
    undefined = sorted(named - set(controls))
    check("4 controls named by threats are defined", not undefined, f"undefined: {undefined or 'none'}")

    if hlsa:
        comps = sorted(set(re.findall(r"\bC-\d{2}\b", hlsa)))
        zones = section(doc, r"trust zone")
        absent = [c for c in comps if not re.search(r"\b" + c + r"\b", zones)]
        check("5 HLSA components placed in zones", bool(zones) and not absent,
              f"{len(comps)} components; missing from the trust-zones section: {absent or 'none'}")
    else:
        print("SKIP  5 HLSA components: no --hlsa given")

    if req:
        sec_nfr = re.findall(r"(?im)^\|\s*(NFR-\d+)\s*\|\s*[^|]*(?:security|privacy|compliance)[^|]*\|", req)
        absent = [n for n in sec_nfr if not re.search(re.escape(n) + r"(?!\d)", doc)]
        check("6 security / privacy NFRs referenced", not absent, f"{len(sec_nfr)} found; missing: {absent or 'none'}")
    else:
        print("SKIP  6 security NFRs: no --requirements given")

    if LLM_SIGNALS.search(hlsa + req):
        missing_llm = [f"LLM{i:02d}" for i in range(1, 11) if f"LLM{i:02d}" not in doc]
        check("7 OWASP LLM Top 10 addressed", not missing_llm, f"missing: {missing_llm or 'none'}")
    else:
        print("SKIP  7 OWASP LLM Top 10: inputs describe no LLM")

    pages = len(spec.get("diagrams", []))
    blocks = doc.count("```mermaid")
    check("8 Mermaid block per diagram page", blocks >= pages > 0, f"{pages} pages, {blocks} Mermaid blocks in the document")

    print(f"\n{sum(results)}/{len(results)} checks passed")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
