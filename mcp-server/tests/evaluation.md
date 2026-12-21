# Evaluation questions (PRD NFR-006)

Each question needs several tool calls and has one verifiable answer, based on the
sample data in `data/` before any changes (fresh `progress.json` copied from
`progress.sample.json`).

| # | Question | Tools a client is expected to use | Expected answer |
|---|---|---|---|
| 1 | Which learner is blocked, on which module, and why? | `get_progress` for each learner (after `list_modules` or known names) | Bob, on M02 Claude API Fundamentals: "Waiting for an API key" |
| 2 | Which module covers prompt caching, and which module must be finished before it? | `search_content`, `get_module` | M02 Claude API Fundamentals; prerequisite M01 Prompt Engineering Basics |
| 3 | What is the next module Alice can start once she finishes her current one, and how many exercises does it have? | `get_progress`, `list_modules`, `get_module` | M03 Building MCP Servers, 3 exercises |
| 4 | How many total hours of training remain for Carol? | `get_progress`, `list_modules` | 21 hours (3 + 4 + 6 + 8; she has not started any module) |
| 5 | Can Carol be marked complete on Agents and Evaluation right now? If not, what must she finish first? | `search_content` or `list_modules`, `get_module`, `record_progress` (preview or rejected) | No; she must complete M02 and M03 first (and M01, the prerequisite of M02) |
