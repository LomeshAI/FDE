---
id: M03
title: Building MCP Servers
order: 3
level: intermediate
duration_hours: 6
prerequisites: M02
---

## Content
Build a Model Context Protocol (MCP) server that exposes tools to Claude. Cover
the stdio transport, tool names and descriptions, typed input schemas,
pagination, read-only versus write tools, and actionable error messages.
Register the server in mcp.json so Claude Code can start it.

Key ideas:
- A good tool description tells the model when to use the tool, not only what it does.
- Write tools should ask for explicit confirmation.
- Never return secrets in tool output or logs.

## Exercises
1. Build a server with one read-only tool that lists files in a folder.
2. Add a write tool that needs confirm=true before it changes anything.
3. Register the server in mcp.json and call both tools from Claude Code.

## Acceptance Criteria
- Both tools appear in Claude Code and run successfully.
- Calling the write tool without confirm=true changes nothing.
