# Gathering Requirements from JIRA and Confluence

## Option A: Atlassian MCP server (preferred)

Look for tools from an Atlassian MCP server. Names vary by client, for example `mcp__claude_ai_Atlassian__getJiraIssue` or `mcp__atlassian__jira_get_issue`. If you only see `authenticate` / `complete_authentication` tools, the server isn't connected yet. Ask the user to authenticate (or run the authenticate tool if they agree), then continue.

Typical tool roles (match them by purpose, not exact name):

| Purpose | Typical tool |
|---|---|
| Find the cloud ID / site | `getAccessibleAtlassianResources` |
| Read one issue | `getJiraIssue` (request fields: summary, description, issuetype, priority, status, labels, components, fixVersions, parent, subtasks, issuelinks, comment) |
| Find child issues of an epic | `searchJiraIssuesUsingJql` with `parent = ABC-123` (also try `"Epic Link" = ABC-123` on older sites) |
| Run a user-supplied JQL query | `searchJiraIssuesUsingJql` |
| Read remote / Confluence links on an issue | `getJiraIssueRemoteIssueLinks` |
| Read a Confluence page | `getConfluencePage` (by page ID; take the ID from the URL `/pages/<id>/`) |
| Find a Confluence page by title or text | `searchConfluenceUsingCql`, e.g. `title ~ "Checkout redesign"` |
| Read a page's child pages | `getConfluencePageDescendants` / `getPageChildren` |

### Gathering procedure for a JIRA key
1. Read the issue with the fields above.
2. If it's an epic, or has subtasks, read its children. Cap this at about 50 issues, and tell the user if you capped it.
3. Read each linked issue (`issuelinks`), but only its summary, description and status, one level deep.
4. Read the comments. Treat the most recent decisions as authoritative.
5. Read any Confluence pages linked from the issue or its remote links.
6. Record every key and page title you used, for the Source and Traceability columns.

### Gathering procedure for a Confluence page
1. Read the page body (prefer the storage or Markdown format, if offered).
2. Read child pages only if the parent is clearly an index or overview page.
3. Note JIRA keys mentioned in the page and read them with the JIRA procedure (one level only).

## Option B: REST API client (fallback)

Use this when no Atlassian MCP tools exist. It needs these environment variables:

```
ATLASSIAN_BASE_URL   e.g. https://your-site.atlassian.net
ATLASSIAN_EMAIL      the Atlassian account email
ATLASSIAN_API_TOKEN  from https://id.atlassian.com/manage-profile/security/api-tokens
```

Never ask the user to paste a token into the chat. Ask them to set it as an environment variable instead.

```bash
python scripts/fetch_atlassian.py jira ABC-123            # issue + children + links + comments
python scripts/fetch_atlassian.py jql "project = ABC AND labels = checkout"
python scripts/fetch_atlassian.py confluence 123456789     # page ID
python scripts/fetch_atlassian.py confluence-search "Checkout redesign"
```

The script prints Markdown to stdout. Add `-o file.md` to save it. Use that output as the requirement input.

## Option C: Neither available
Tell the user plainly. Offer two routes: export the issue or page as text and give the file path, or paste the content into the prompt. Either way the plain-text path then applies.
