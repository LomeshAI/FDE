---
id: M04
title: Agents and Evaluation
order: 4
level: advanced
duration_hours: 8
prerequisites: M02, M03
---

## Content
Combine tools into an agent loop and measure how well it works. Cover the
tool-use loop, stopping conditions, multi-step tasks, and building an
evaluation set of questions with known answers. Compare two prompt or tool
versions using the evaluation set.

Key ideas:
- An evaluation question should need several tool calls and have one verifiable answer.
- Track pass rate, cost and latency for each version.
- Change one thing at a time when comparing versions.

## Exercises
1. Build an agent that uses your M03 MCP server to answer questions.
2. Write 5 evaluation questions with expected answers.
3. Run the evaluation on two prompt versions and compare pass rates.

## Acceptance Criteria
- The evaluation report shows the pass rate for both versions.
- At least 4 of 5 questions pass on the better version.
