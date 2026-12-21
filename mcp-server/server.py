"""Training Path Progress MCP server.

Implements requirements/PRD-training-path-progress-mcp-server.md.
Runs over stdio. Module content is read from Markdown files with a small front
matter block; learner progress and local follow-ups are kept in a JSON file.

Environment variables (all optional):
  TRAINING_DATA_DIR   Folder holding modules/ and progress.json (default: ./data next to this file)
  TRAINING_BD_PATH    Path to the bd executable for create_followup(target="beads") (default: bd)
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
from datetime import date
from pathlib import Path
from typing import Any, Literal

from mcp import types
from mcp.server.mcpserver import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

# Logs go to stderr only: stdout carries the MCP protocol.
logging.basicConfig(stream=sys.stderr, level=logging.INFO, format="%(levelname)s %(message)s")
log = logging.getLogger("training-path")

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.environ.get("TRAINING_DATA_DIR", BASE_DIR / "data")).resolve()
MODULES_DIR = DATA_DIR / "modules"
PROGRESS_FILE = DATA_DIR / "progress.json"
PROGRESS_SAMPLE = DATA_DIR / "progress.sample.json"

STATUSES = ("not_started", "in_progress", "blocked", "completed")
MAX_LIMIT = 50
_lock = threading.Lock()

# --------------------------------------------------------------------------- secrets (FR-012, FR-013)

_SECRET_NAME = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY|PRIVATE|CREDENTIAL|AUTH)", re.I)


def _secret_values() -> list[str]:
    return sorted(
        (v for k, v in os.environ.items() if _SECRET_NAME.search(k) and v and len(v) >= 6),
        key=len,
        reverse=True,
    )


def redact(value: Any) -> Any:
    """Replace any secret environment value found in output with [REDACTED]."""
    secrets = _secret_values()
    if not secrets:
        return value

    def _walk(v: Any) -> Any:
        if isinstance(v, str):
            for s in secrets:
                v = v.replace(s, "[REDACTED]")
            return v
        if isinstance(v, dict):
            return {k: _walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [_walk(x) for x in v]
        return v

    return _walk(value)


# --------------------------------------------------------------------------- module content


def _parse_module(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    meta: dict[str, Any] = {}
    body = text
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip()] = v.strip()
        body = m.group(2)

    sections: dict[str, str] = {}
    current = None
    for line in body.splitlines():
        h = re.match(r"^##\s+(.*)$", line)
        if h:
            current = h.group(1).strip().lower().replace(" ", "_")
            sections[current] = ""
        elif current:
            sections[current] += line + "\n"

    prereqs = [p.strip() for p in meta.get("prerequisites", "").split(",") if p.strip()]
    return {
        "id": meta.get("id", path.stem.split("-")[0]),
        "title": meta.get("title", path.stem),
        "order": int(meta.get("order", 999)),
        "level": meta.get("level", ""),
        "duration_hours": float(meta["duration_hours"]) if meta.get("duration_hours") else None,
        "prerequisites": prereqs,
        "content": sections.get("content", "").strip(),
        "exercises": [
            re.sub(r"^\d+\.\s*", "", ln).strip()
            for ln in sections.get("exercises", "").splitlines()
            if ln.strip()
        ],
        "acceptance_criteria": [
            ln.lstrip("- ").strip() for ln in sections.get("acceptance_criteria", "").splitlines() if ln.strip()
        ],
        "file": path.name,
    }


def load_modules() -> list[dict[str, Any]]:
    if not MODULES_DIR.is_dir():
        return []
    mods = [_parse_module(p) for p in MODULES_DIR.glob("*.md")]
    return sorted(mods, key=lambda m: (m["order"], m["id"]))


def _module_by_id(module_id: str) -> dict[str, Any]:
    mid = module_id.strip().upper()
    for m in load_modules():
        if m["id"].upper() == mid:
            return m
    known = ", ".join(m["id"] for m in load_modules()) or "none"
    raise ToolError(f"Module '{module_id}' not found. Known module ids: {known}. Call list_modules to browse.")


# --------------------------------------------------------------------------- progress store


def _load_progress() -> dict[str, Any]:
    if not PROGRESS_FILE.exists():
        if PROGRESS_SAMPLE.exists():
            shutil.copyfile(PROGRESS_SAMPLE, PROGRESS_FILE)
            log.info("Created progress.json from progress.sample.json")
        else:
            return {"learners": {}, "followups": []}
    return json.loads(PROGRESS_FILE.read_text(encoding="utf-8"))


def _save_progress(data: dict[str, Any]) -> None:
    tmp = PROGRESS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    tmp.replace(PROGRESS_FILE)


def _learner(data: dict[str, Any], learner: str) -> dict[str, Any]:
    key = learner.strip().lower()
    if key not in data["learners"]:
        known = ", ".join(sorted(data["learners"])) or "none"
        raise ToolError(f"Learner '{learner}' not found. Known learners: {known}.")
    return data["learners"][key]


def _status(learner_rec: dict[str, Any] | None, module_id: str) -> str:
    if not learner_rec:
        return "not_started"
    return learner_rec.get("modules", {}).get(module_id, {}).get("status", "not_started")


def _page(items: list[Any], limit: int, cursor: int) -> dict[str, Any]:
    if limit < 1 or limit > MAX_LIMIT:
        raise ToolError(f"limit must be between 1 and {MAX_LIMIT}.")
    if cursor < 0:
        raise ToolError("cursor must be 0 or greater.")
    chunk = items[cursor : cursor + limit]
    nxt = cursor + limit
    return {
        "items": chunk,
        "total": len(items),
        "next_cursor": nxt if nxt < len(items) else None,
    }


# --------------------------------------------------------------------------- server

mcp = MCPServer(
    name="training-path",
    title="Training Path Progress",
    version="0.1.0",
    instructions=(
        "Tools for the AI training path. Use list_modules to see modules and a learner's status, "
        "get_module to read one, search_content to find material, get_progress for a learner summary. "
        "record_progress and create_followup change data: call them with confirm=true only after the "
        "user has asked for the change."
    ),
)

READ_ONLY = types.ToolAnnotations(read_only_hint=True, destructive_hint=False, idempotent_hint=True, open_world_hint=False)


@mcp.tool(annotations=READ_ONLY)
def list_modules(learner: str | None = None, limit: int = 20, cursor: int = 0) -> dict[str, Any]:
    """List training modules in order, with prerequisites and status.

    Use this first to see what the training path contains or to decide what a learner should study next.
    Pass `learner` (for example "alice") to get that learner's status for each module and whether its
    prerequisites are met. Results are paged: pass the returned next_cursor to get the next page.
    """
    data = _load_progress()
    rec = _learner(data, learner) if learner else None
    items = []
    for m in load_modules():
        row = {k: m[k] for k in ("id", "title", "order", "level", "duration_hours", "prerequisites")}
        if rec is not None:
            row["status"] = _status(rec, m["id"])
            row["prerequisites_met"] = all(_status(rec, p) == "completed" for p in m["prerequisites"])
        items.append(row)
    return redact(_page(items, limit, cursor))


@mcp.tool(annotations=READ_ONLY)
def get_module(module_id: str) -> dict[str, Any]:
    """Get one module's full content, exercises and acceptance criteria by id (for example "M02").

    Use this when the learner wants to study a module or check what is needed to complete it.
    """
    return redact(_module_by_id(module_id))


@mcp.tool(annotations=READ_ONLY)
def get_progress(learner: str) -> dict[str, Any]:
    """Get a learner's completion summary: counts per status, per-module status, notes and the next module to study.

    Use this to answer "how far is X?", "who is blocked?" or "what should X do next?".
    """
    data = _load_progress()
    rec = _learner(data, learner)
    modules = load_modules()
    per_module = []
    counts = {s: 0 for s in STATUSES}
    next_module = None
    for m in modules:
        st = _status(rec, m["id"])
        counts[st] += 1
        entry = {"id": m["id"], "title": m["title"], "status": st}
        detail = rec.get("modules", {}).get(m["id"], {})
        if detail.get("updated"):
            entry["updated"] = detail["updated"]
        if detail.get("note"):
            entry["note"] = detail["note"]
        per_module.append(entry)
        prereqs_met = all(_status(rec, p) == "completed" for p in m["prerequisites"])
        if next_module is None and st != "completed" and prereqs_met:
            next_module = m["id"]
    total = len(modules)
    return redact(
        {
            "learner": learner.strip().lower(),
            "name": rec.get("name"),
            "total_modules": total,
            "counts": counts,
            "percent_complete": round(100 * counts["completed"] / total) if total else 0,
            "next_module": next_module,
            "modules": per_module,
        }
    )


@mcp.tool(annotations=READ_ONLY)
def search_content(query: str, limit: int = 10, cursor: int = 0) -> dict[str, Any]:
    """Search module titles, content, exercises and acceptance criteria by keyword (case-insensitive).

    All words in the query must appear in a module for it to match. Matches are ranked by how often the
    words appear and include a short snippet. Use this to find which module covers a topic.
    """
    words = [w for w in re.findall(r"\w+", query.lower()) if len(w) > 1]
    if not words:
        raise ToolError("query must contain at least one word of 2 or more characters.")
    hits = []
    for m in load_modules():
        fields = {
            "title": m["title"],
            "content": m["content"],
            "exercises": "\n".join(m["exercises"]),
            "acceptance_criteria": "\n".join(m["acceptance_criteria"]),
        }
        blob = "\n".join(fields.values()).lower()
        if not all(w in blob for w in words):
            continue
        score = sum(blob.count(w) for w in words) + sum(5 for w in words if w in m["title"].lower())
        where = next((f for f, t in fields.items() if words[0] in t.lower()), "content")
        text = fields[where]
        i = text.lower().find(words[0])
        snippet = text[max(0, i - 60) : i + 100].replace("\n", " ").strip()
        hits.append({"module_id": m["id"], "title": m["title"], "score": score, "matched_in": where, "snippet": snippet})
    hits.sort(key=lambda h: -h["score"])
    result = _page(hits, limit, cursor)
    if not hits:
        result["hint"] = "No matches. Try fewer or broader words."
    return redact(result)


@mcp.tool(
    annotations=types.ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=False)
)
def record_progress(
    learner: str,
    module_id: str,
    status: Literal["not_started", "in_progress", "blocked", "completed"],
    note: str | None = None,
    confirm: bool = False,
) -> dict[str, Any]:
    """Record a learner's status for a module. Changes data.

    Only call with confirm=true after the user has asked for this change; without it nothing is written
    and a preview is returned. A module can be marked completed only when its prerequisites are completed.
    """
    module = _module_by_id(module_id)
    with _lock:
        data = _load_progress()
        rec = _learner(data, learner)
        previous = _status(rec, module["id"])
        if status == "completed":
            missing = [p for p in module["prerequisites"] if _status(rec, p) != "completed"]
            if missing:
                raise ToolError(
                    f"Cannot mark {module['id']} completed: prerequisites not completed: {', '.join(missing)}."
                )
        change = {"learner": learner.strip().lower(), "module_id": module["id"], "from": previous, "to": status}
        if not confirm:
            return {"written": False, "preview": change, "message": "Nothing written. Call again with confirm=true to save."}
        entry = {"status": status, "updated": date.today().isoformat()}
        if note:
            entry["note"] = note
        rec.setdefault("modules", {})[module["id"]] = entry
        _save_progress(data)
    log.info("Progress recorded: %s %s -> %s", change["learner"], module["id"], status)
    return redact({"written": True, **change, "updated": entry["updated"]})


@mcp.tool(
    annotations=types.ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True, open_world_hint=True)
)
def create_followup(
    title: str,
    description: str,
    learner: str | None = None,
    module_id: str | None = None,
    target: Literal["local", "beads"] = "local",
    confirm: bool = False,
) -> dict[str, Any]:
    """Create a follow-up task for remaining training work. Changes data.

    target="local" stores it in the server's progress file; target="beads" creates a bead with the bd CLI.
    Only call with confirm=true after the user has asked for it; without it a preview is returned.
    Calling again with the same title, learner and module returns the existing item instead of a duplicate.
    """
    title = title.strip()
    if not title:
        raise ToolError("title must not be empty.")
    mid = _module_by_id(module_id)["id"] if module_id else None
    key_src = f"{title.lower()}|{(learner or '').lower()}|{mid or ''}"
    key = hashlib.sha256(key_src.encode()).hexdigest()[:12]

    with _lock:
        data = _load_progress()
        if learner:
            _learner(data, learner)
        for f in data.get("followups", []):
            if f["key"] == key:
                return redact({"created": False, "duplicate": True, "followup": f})
        preview = {"title": title, "description": description, "learner": learner, "module_id": mid, "target": target}
        if not confirm:
            return {"created": False, "preview": preview, "message": "Nothing created. Call again with confirm=true."}

        item = {"key": key, **preview, "created": date.today().isoformat()}
        if target == "beads":
            bd = os.environ.get("TRAINING_BD_PATH", "bd")
            full_desc = description + (f"\n\nLearner: {learner}" if learner else "") + (f"\nModule: {mid}" if mid else "")
            try:
                out = subprocess.run(
                    [bd, "create", f"--title={title}", f"--description={full_desc}", "--type=task", "--priority=2", "--json"],
                    capture_output=True, text=True, timeout=60, check=False,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise ToolError(f"Could not run bd ({type(exc).__name__}). Check bd is installed or set TRAINING_BD_PATH.") from None
            if out.returncode != 0:
                raise ToolError("bd create failed: " + redact((out.stderr or out.stdout).strip()[:300]))
            try:
                parsed = json.loads(out.stdout)
                item["id"] = parsed.get("id") if isinstance(parsed, dict) else None
            except json.JSONDecodeError:
                m = re.search(r"([\w-]+-[a-z0-9]{3,})", out.stdout)
                item["id"] = m.group(1) if m else None
        else:
            item["id"] = f"FU-{len(data.get('followups', [])) + 1:03d}"
        data.setdefault("followups", []).append(item)
        _save_progress(data)
    log.info("Follow-up created: %s (%s)", item["id"], target)
    return redact({"created": True, "followup": item})


def main() -> None:
    mcp.run("stdio")


if __name__ == "__main__":
    main()
