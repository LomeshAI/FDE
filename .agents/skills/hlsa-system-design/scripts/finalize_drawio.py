#!/usr/bin/env python3
"""Finish a generated .drawio pack with the official draw.io MCP server (@drawio/mcp).

What it does, by calling the server's tools directly over stdio (no tokens spent):
  1. create_drawio_file  - draw.io's own parser checks the file (it refuses XML draw.io can't
                           open) and, with routing=libavoid, reroutes every connector around
                           shapes. Node positions stay as laid out; column gaps may widen to
                           fit edge labels. Sequence-diagram messages are untouched.
  2. list_pages          - confirms the page count and names of the finished file.
  3. open_drawio_xml     - (with --open) opens the whole multi-page pack in the draw.io editor
                           in the browser, or with --url-only prints the editor link instead.

The file is replaced in place. If the server can't be started (no Node/npx, no network on
first run, timeout), the original file is left untouched and the script exits 0 with a
WARNING, so the rest of the pipeline still completes. It exits 1 only when draw.io rejects
the XML, which means the generated file is broken.

Usage:
  python finalize_drawio.py PACK.drawio [--expect-pages N] [--open | --url-only] [--no-routing]

Environment:
  DRAWIO_MCP_CMD   override the server command, e.g. "node C:/path/drawio-mcp/src/index.js"
  DRAWIO_MCP_TIMEOUT  seconds to wait per call (default 180; the first npx run downloads)
"""
import argparse
import html
import json
import os
import queue
import shlex
import subprocess
import sys
import threading
from pathlib import Path


class Server:
    def __init__(self, browser_on, timeout):
        cmd = os.environ.get("DRAWIO_MCP_CMD")
        if cmd:
            argv = shlex.split(cmd, posix=os.name != "nt")
        elif os.name == "nt":
            argv = ["cmd", "/c", "npx", "-y", "@drawio/mcp"]
        else:
            argv = ["npx", "-y", "@drawio/mcp"]
        env = dict(os.environ, DRAWIO_BROWSER="on" if browser_on else "off")
        self.timeout = timeout
        self.p = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  text=True, encoding="utf-8", env=env)
        self.q = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.n = 0
        self.call_raw("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                     "clientInfo": {"name": "hlsa-system-design", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _read(self):
        for line in self.p.stdout:
            try:
                self.q.put(json.loads(line))
            except ValueError:
                pass
        self.q.put(None)

    def _send(self, m):
        self.p.stdin.write(json.dumps(m) + "\n")
        self.p.stdin.flush()

    def call_raw(self, method, params):
        self.n += 1
        self._send({"jsonrpc": "2.0", "id": self.n, "method": method, "params": params})
        while True:
            m = self.q.get(timeout=self.timeout)
            if m is None:
                raise RuntimeError("draw.io MCP server exited")
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError(m["error"].get("message", str(m["error"])))
                return m["result"]

    def tool(self, name, args):
        res = self.call_raw("tools/call", {"name": name, "arguments": args})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise ValueError(text)
        return text

    def close(self):
        try:
            self.p.kill()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("drawio")
    ap.add_argument("--expect-pages", type=int)
    ap.add_argument("--open", action="store_true", help="open the pack in the draw.io editor (browser)")
    ap.add_argument("--url-only", action="store_true", help="print the editor link without opening a browser")
    ap.add_argument("--no-routing", action="store_true", help="validate only; keep connectors as generated")
    a = ap.parse_args()

    src = Path(a.drawio).resolve()
    content = src.read_text(encoding="utf-8")
    tmp = src.with_name(src.stem + ".finalizing.drawio")
    if tmp.exists():
        tmp.unlink()
    timeout = float(os.environ.get("DRAWIO_MCP_TIMEOUT", "180"))
    try:
        srv = Server(browser_on=a.open, timeout=timeout)
    except Exception as e:  # no npx / cannot spawn
        print(f"WARNING: draw.io MCP server not available ({e}); kept {src.name} as generated (not rerouted).")
        return 0
    try:
        args = {"path": str(tmp), "content": content}
        if not a.no_routing:
            args["routing"] = "libavoid"
        try:
            srv.tool("create_drawio_file", args)
        except ValueError as e:
            print(f"ERROR: draw.io rejected the generated file: {e}")
            return 1
        pages = json.loads(srv.tool("list_pages", {"path": str(tmp)}))
        if a.expect_pages and len(pages) != a.expect_pages:
            print(f"ERROR: expected {a.expect_pages} pages, draw.io reads {len(pages)}")
            tmp.unlink()
            return 1
        os.replace(tmp, src)
        print(f"draw.io check OK: {src.name} has {len(pages)} pages"
              + ("" if a.no_routing else "; connectors rerouted around shapes (libavoid)"))
        for p in pages:
            print(f"  - {html.unescape(p['name'])}")
        if a.open or a.url_only:
            out = srv.tool("open_drawio_xml", {"content": src.read_text(encoding="utf-8")})
            url = next((l.strip() for l in out.splitlines() if l.strip().startswith("http")), "")
            if a.open:
                print("Opened the pack in the draw.io editor (browser tab). Use File > Save as to keep edits.")
            if url:
                link = src.with_suffix(".editor-link.txt")
                link.write_text(url + "\n", encoding="utf-8")
                print(f"Editor link saved to {link.name}")
        return 0
    except (queue.Empty, RuntimeError) as e:
        print(f"WARNING: draw.io MCP server did not respond ({e or 'timeout'}); kept {src.name} as generated (not rerouted).")
        if tmp.exists():
            tmp.unlink()
        return 0
    finally:
        srv.close()


if __name__ == "__main__":
    sys.exit(main())
