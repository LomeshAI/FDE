#!/usr/bin/env python3
"""
Check that a SKILL.md body follows the four-part structure:
  1. Role  2. Objective  3. Instruction  4. Data & Notes

Usage: python check_structure.py <skill_directory>
Exit code 0 = all four sections present and in order, 1 = problems found.
"""

import re
import sys
from pathlib import Path

SECTIONS = [
    ("Role", r"role"),
    ("Objective", r"objective"),
    ("Instruction", r"instructions?"),
    ("Data & Notes", r"data\s*(&|and)\s*notes"),
]


def check(skill_dir: str) -> tuple[bool, list[str]]:
    skill_md = Path(skill_dir) / "SKILL.md"
    if not skill_md.exists():
        return False, ["SKILL.md not found"]

    text = skill_md.read_text(encoding="utf-8")
    body = re.sub(r"^---\n.*?\n---\n", "", text, count=1, flags=re.DOTALL)
    # Ignore fenced code blocks so example headings don't count.
    body = re.sub(r"```.*?```", "", body, flags=re.DOTALL)

    headings = [
        (m.start(), m.group(1).strip())
        for m in re.finditer(r"^##\s+(.+)$", body, flags=re.MULTILINE)
    ]

    problems, positions = [], []
    for label, pattern in SECTIONS:
        rx = re.compile(rf"^(\d+[.)]\s*)?{pattern}\b", re.IGNORECASE)
        hit = next((pos for pos, h in headings if rx.match(h)), None)
        if hit is None:
            problems.append(f"Missing '## {label}' section")
        else:
            positions.append((hit, label))

    if not problems and [p for p, _ in positions] != sorted(p for p, _ in positions):
        order = " -> ".join(label for _, label in sorted(positions))
        problems.append(f"Sections out of order (found: {order})")

    # Warn on empty sections.
    if not problems:
        ordered = sorted(positions)
        for i, (pos, label) in enumerate(ordered):
            end = ordered[i + 1][0] if i + 1 < len(ordered) else len(body)
            content = re.sub(r"^##.*$", "", body[pos:end], count=1, flags=re.MULTILINE).strip()
            if not content:
                problems.append(f"Section '{label}' is empty (write at least one line)")

    lines = text.count("\n") + 1
    notes = []
    if lines > 500:
        notes.append(f"Note: SKILL.md is {lines} lines; consider moving detail to references/")

    return not problems, problems + notes


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(1)
    ok, messages = check(sys.argv[1])
    for m in messages:
        print(("  " if ok else "✗ ") + m)
    print("Four-part structure OK" if ok else "Four-part structure check FAILED")
    sys.exit(0 if ok else 1)
