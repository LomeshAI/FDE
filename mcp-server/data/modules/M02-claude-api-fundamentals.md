---
id: M02
title: Claude API Fundamentals
order: 2
level: beginner
duration_hours: 4
prerequisites: M01
---

## Content
Call Claude from code with the Anthropic SDK. Cover the Messages API, system
prompts, streaming, token counting, prompt caching and handling errors and rate
limits. Keep the API key in an environment variable and never in source code.

Key ideas:
- Read the API key from the ANTHROPIC_API_KEY environment variable.
- Use streaming for long answers so users see output early.
- Use prompt caching for large, repeated context.

## Exercises
1. Write a script that sends a message and prints the reply.
2. Add streaming and print tokens as they arrive.
3. Add retry with backoff for rate-limit errors.

## Acceptance Criteria
- The script runs with the key read from the environment only.
- A simulated rate-limit error is retried and then succeeds.
