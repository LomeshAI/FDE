"""End-to-end test: starts server.py over stdio and calls every tool.

Run:  .venv/Scripts/python tests/test_e2e.py
Uses a temporary copy of data/ so the sample data is not changed.
"""

import asyncio
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parents[1]
FAKE_SECRET = "sk-test-DO-NOT-LEAK-123456"
failures: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        failures.append(msg)


def payload(result):
    if result.structured_content is not None:
        sc = result.structured_content
        return sc.get("result", sc) if isinstance(sc, dict) and set(sc) == {"result"} else sc
    text = "".join(getattr(c, "text", "") for c in result.content)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def text_of(result) -> str:
    return "".join(getattr(c, "text", "") for c in result.content)


async def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="training-mcp-"))
    shutil.copytree(ROOT / "data" / "modules", tmp / "modules")
    shutil.copyfile(ROOT / "data" / "progress.sample.json", tmp / "progress.sample.json")

    env = {**os.environ, "TRAINING_DATA_DIR": str(tmp), "FAKE_API_TOKEN": FAKE_SECRET}
    params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "server.py")], env=env)
    all_output: list[str] = []

    async with Client(params) as c:
        async def call(name, args):
            r = await c.call_tool(name, args)
            all_output.append(text_of(r) + json.dumps(r.structured_content or {}))
            return r

        tools = {t.name: t for t in (await c.list_tools()).tools}
        check(set(tools) == {"list_modules", "get_module", "get_progress", "search_content", "record_progress", "create_followup"}, "all six tools are listed")
        check(tools["list_modules"].annotations.read_only_hint is True, "list_modules is marked read-only")
        check(tools["record_progress"].annotations.read_only_hint is False, "record_progress is marked as a write tool")

        # US-001 list + pagination
        r = payload(await call("list_modules", {"learner": "alice", "limit": 2}))
        check([m["id"] for m in r["items"]] == ["M01", "M02"] and r["next_cursor"] == 2, "list_modules page 1 has M01, M02 and a cursor")
        r2 = payload(await call("list_modules", {"learner": "alice", "limit": 2, "cursor": 2}))
        check([m["id"] for m in r2["items"]] == ["M03", "M04"] and r2["next_cursor"] is None, "list_modules page 2 ends the list")
        check(r["items"][1]["status"] == "in_progress", "alice's M02 is in progress")

        # US-002 get_module + not found
        r = payload(await call("get_module", {"module_id": "m03"}))
        check(r["title"] == "Building MCP Servers" and len(r["exercises"]) == 3, "get_module returns M03 with 3 exercises")
        r = await call("get_module", {"module_id": "M99"})
        check(r.is_error and "list_modules" in text_of(r), "unknown module gives an error suggesting list_modules")

        # US-003 progress
        r = payload(await call("get_progress", {"learner": "bob"}))
        check(r["counts"]["blocked"] == 1 and r["modules"][1]["note"] == "Waiting for an API key", "bob is blocked on M02 with a note")
        r = await call("get_progress", {"learner": "nobody"})
        check(r.is_error and "not found" in text_of(r), "unknown learner gives an error")

        # US-004 search
        r = payload(await call("search_content", {"query": "prompt caching"}))
        check(r["items"] and r["items"][0]["module_id"] == "M02", "search 'prompt caching' finds M02 first")
        r = payload(await call("search_content", {"query": "kubernetes"}))
        check(r["total"] == 0 and "hint" in r, "search with no match returns empty list and a hint")

        # US-005 record progress: confirm, prerequisites
        r = payload(await call("record_progress", {"learner": "alice", "module_id": "M02", "status": "completed"}))
        check(r["written"] is False, "record_progress without confirm writes nothing")
        r = payload(await call("get_progress", {"learner": "alice"}))
        check(r["modules"][1]["status"] == "in_progress", "status unchanged after unconfirmed call")
        r = await call("record_progress", {"learner": "carol", "module_id": "M03", "status": "completed", "confirm": True})
        check(r.is_error and "M02" in text_of(r), "completing M03 without M02 is rejected and names M02")
        r = payload(await call("record_progress", {"learner": "alice", "module_id": "M02", "status": "completed", "confirm": True}))
        check(r["written"] is True and r["to"] == "completed", "alice's M02 is saved as completed")
        r = payload(await call("get_progress", {"learner": "alice"}))
        check(r["percent_complete"] == 50 and r["next_module"] == "M03", "alice is 50% done, next is M03")

        # US-006 follow-up: preview, create, duplicate
        args = {"title": "Get API key for Bob", "description": "Bob is blocked on M02.", "learner": "bob", "module_id": "M02"}
        r = payload(await call("create_followup", args))
        check(r["created"] is False and "preview" in r, "create_followup without confirm returns a preview")
        r = payload(await call("create_followup", {**args, "confirm": True}))
        check(r["created"] is True and r["followup"]["id"] == "FU-001", "follow-up FU-001 created")
        r = payload(await call("create_followup", {**args, "confirm": True}))
        check(r.get("duplicate") is True, "repeating the call returns the existing item, no duplicate")

        # US-007 secrets
        r = payload(await call("record_progress", {"learner": "carol", "module_id": "M01", "status": "in_progress", "note": f"my key is {FAKE_SECRET}", "confirm": True}))
        r = payload(await call("get_progress", {"learner": "carol"}))
        check(r["modules"][0]["note"] == "my key is [REDACTED]", "a secret value in stored data is redacted in output")

    check(not any(FAKE_SECRET in o for o in all_output), "no tool output contains the secret")
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\n{len(failures)} failure(s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    asyncio.run(main())
