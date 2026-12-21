#!/usr/bin/env python3
"""
Validate a generated requirements document (Markdown).

Checks:
  - required top-level sections exist
  - at least one FR-xxx and one NFR-xxx
  - IDs are not defined twice (as table-row first cells or US headings)
  - every FR table row has a MoSCoW priority
  - every FR appears in the traceability matrix
  - at least one Given/When/Then acceptance criterion exists
  - vague words without numbers (warning only)

Usage: python validate_requirements_doc.py <file.md>
Exit 0 if no errors.
"""

import re
import sys
from collections import Counter
from pathlib import Path

REQUIRED_SECTIONS = [
    "Introduction", "Scope", "Functional Requirements", "User Stories",
    "Non-Functional Requirements", "Assumptions", "Risks", "Open Questions",
    "Traceability", "Source References",
]
PRIORITIES = {"must", "should", "could", "won't", "wont", "won’t"}
VAGUE = ["user-friendly", "user friendly", "intuitive", "fast", "quickly", "robust",
         "seamless", "as appropriate", "etc."]


def section_text(text, name):
    m = re.search(r"^##\s+(?:\d+\.\s*)?" + re.escape(name) + r".*?$(.*?)(?=^##\s|\Z)", text, re.S | re.M | re.I)
    return m.group(1) if m else ""


def main(path):
    text = Path(path).read_text(encoding="utf-8")
    errors, warnings = [], []

    headings = re.findall(r"^##\s+(?:\d+\.\s*)?(.+?)\s*$", text, re.M)
    for sec in REQUIRED_SECTIONS:
        if not any(sec.lower() in h.lower() for h in headings):
            errors.append(f"Missing section: {sec}")

    # Definitions: first cell of a table row, or a US heading
    row_ids = re.findall(r"^\|\s*\**((?:FR|NFR|BR|A|R|Q|G)-\d{3})\**\s*\|", text, re.M)
    us_ids = re.findall(r"^#{2,4}\s+(US-\d{3})", text, re.M)

    fr_section = section_text(text, "Functional Requirements")
    fr_defs = re.findall(r"^\|\s*\**(FR-\d{3})\**\s*\|(.*)$", fr_section, re.M)
    nfr_section = section_text(text, "Non-Functional Requirements")
    nfr_defs = re.findall(r"^\|\s*\**(NFR-\d{3})\**\s*\|", nfr_section, re.M)

    if not fr_defs:
        errors.append("No FR-xxx rows found in Functional Requirements")
    if not nfr_defs:
        errors.append("No NFR-xxx rows found in Non-Functional Requirements")
    if not us_ids:
        errors.append("No user stories (### US-xxx headings) found")

    trace = section_text(text, "Traceability")
    defined_outside_trace = Counter(
        re.findall(r"^\|\s*\**((?:FR|NFR|BR|A|R|Q|G)-\d{3})\**\s*\|", text.replace(trace, ""), re.M)
    ) + Counter(us_ids)
    dupes = [i for i, c in defined_outside_trace.items() if c > 1]
    if dupes:
        errors.append(f"Duplicate IDs defined: {', '.join(sorted(dupes))}")

    for fr_id, rest in fr_defs:
        cells = [c.strip().strip("*").lower() for c in rest.split("|")]
        if not any(c in PRIORITIES for c in cells):
            errors.append(f"{fr_id} has no MoSCoW priority")
        if fr_id not in trace:
            errors.append(f"{fr_id} missing from Traceability Matrix")

    gwt = re.findall(r"\bGiven\b.*?\bWhen\b.*?\bThen\b", text, re.S | re.I)
    if not gwt:
        errors.append("No Given/When/Then acceptance criteria found")
    elif us_ids and len(re.findall(r"\bGiven\b", text)) < len(us_ids):
        warnings.append("Fewer Given clauses than user stories; some stories may lack acceptance criteria")

    req_lines = [l for l in text.splitlines() if re.match(r"^\|\s*\**N?FR-\d{3}", l)]
    for line in req_lines:
        low = line.lower()
        for w in VAGUE:
            if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", low) and not re.search(r"\d", low):
                warnings.append(f"Vague term '{w}' without a measurable value: {line.strip()[:90]}")
                break

    for e in errors:
        print(f"ERROR: {e}")
    for w in warnings:
        print(f"WARN:  {w}")
    print(f"Summary: {len(fr_defs)} FR, {len(nfr_defs)} NFR, {len(us_ids)} user stories, "
          f"{len(set(row_ids))} table IDs")
    print("VALID" if not errors else "INVALID")
    return 0 if not errors else 1


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python validate_requirements_doc.py <file.md>")
        sys.exit(1)
    sys.exit(main(sys.argv[1]))
