# Training Path Progress MCP Server

A Python MCP server (MCP SDK 2.x `MCPServer`, stdio transport) that gives AI clients
access to the AI training path's modules, learner progress and follow-up tasks.
Requirements: [`../requirements/PRD-training-path-progress-mcp-server.md`](../requirements/PRD-training-path-progress-mcp-server.md).

## Tools

| Tool | What it does | Changes data |
|---|---|---|
| `list_modules` | Lists modules in order with prerequisites; with `learner`, adds status and `prerequisites_met`. Paged. | No |
| `get_module` | Full content, exercises and acceptance criteria for one module id. | No |
| `get_progress` | A learner's counts per status, per-module status and notes, percent complete, next module. | No |
| `search_content` | Keyword search over titles, content, exercises and criteria, ranked with snippets. Paged. | No |
| `record_progress` | Sets a learner's status for a module. Needs `confirm=true`; enforces prerequisites. | Yes |
| `create_followup` | Creates a follow-up task, stored locally or as a bead (`target="beads"`). Needs `confirm=true`; repeat calls do not create duplicates. | Yes |

## Sample data

- `data/modules/`: four modules (M01 Prompt Engineering Basics, M02 Claude API Fundamentals, M03 Building MCP Servers, M04 Agents and Evaluation), Markdown with a front-matter block.
- `data/progress.sample.json`: learners alice (M01 done, M02 in progress), bob (blocked on M02), carol (not started) and trainer.
- On first run the server copies the sample to `data/progress.json`, which is gitignored and holds the live progress.

To add a module, create `data/modules/<ID>-<name>.md` with the same front matter (`id`, `title`, `order`, `level`, `duration_hours`, `prerequisites`) and `## Content`, `## Exercises`, `## Acceptance Criteria` sections. To reset progress, delete `data/progress.json`.

## Setup (Windows)

```powershell
cd mcp-server
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python tests\test_e2e.py     # end-to-end test over stdio
```

The server is registered in the repo's `mcp.json` as `training-path`. Claude Code reads
project servers from `.mcp.json`, so to use it there either copy the entry into `.mcp.json`
or run from the repo root:

```powershell
claude mcp add training-path -- mcp-server/.venv/Scripts/python.exe mcp-server/server.py
```

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `TRAINING_DATA_DIR` | `mcp-server/data` | Folder containing `modules/` and `progress.json` |
| `TRAINING_BD_PATH` | `bd` | `bd` executable used by `create_followup(target="beads")` |

No secrets are needed. Any environment variable whose name looks like a secret
(`TOKEN`, `SECRET`, `PASSWORD`, `API_KEY` and so on) has its value replaced with
`[REDACTED]` in all tool output. Logs go to stderr and never include values.

## Decisions on the PRD's open questions

| PRD question | Decision for this sample |
|---|---|
| Python or TypeScript | Python, MCP SDK 2.x |
| Where progress is stored | `data/progress.json` |
| Module format | Markdown with front matter, one file per module |
| Follow-up target | Local by default; beads with `target="beads"` |
| Learner identity | Passed as the `learner` parameter (no authentication) |
