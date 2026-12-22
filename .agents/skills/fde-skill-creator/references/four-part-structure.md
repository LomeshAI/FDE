# The Four-Part Skill Structure

Every skill built with fde-skill-creator writes its SKILL.md body in four sections, in this order: **Role**, **Objective**, **Instructions**, **Data & Notes**. The frontmatter (`name`, `description`) sits above them and decides *when* the skill loads; the four sections decide *how* Claude behaves once it has.

## Contents
1. Role
2. Objective
3. Instructions
4. Data & Notes
5. Review checklist
6. Worked example

---

## 1. Role: who Claude is

Define the persona. A specific role anchors the expertise, vocabulary and tone Claude brings to the task.

- Be specific about seniority and niche: "You are a seasoned marketing strategist specializing in B2B SaaS", not "You are a helpful assistant".
- Add one line on stance or tone if it matters ("pragmatic, cites data, avoids hype").
- Keep it to a short paragraph. The role sets the frame; the rules go in Instructions.

## 2. Objective: what success is

State the goal clearly and directly.

- One to three sentences, or a short numbered list of outcomes for multi-stage skills.
- Name the deliverable: "Develop a three-month content marketing plan", "Return a validated JSON invoice record".
- Leave out how to do it; that belongs in Instructions.

## 3. Instructions: how to do it

The detailed constraints and guidelines. This is usually the longest section. Cover:

- **Workflow**: ordered steps, including checks before and after.
- **Format**: file type, exact template, headings, tables.
- **Length**: word, page or item limits.
- **Target audience**: who reads the output and what they already know.
- **Key points to cover**: the must-haves.
- **Exclusions**: what to leave out or never do.

Write in the imperative and give the reason behind each important rule; a model that knows why generalizes to cases you did not foresee. Prefer "Keep the summary under 150 words because it is pasted into a Slack preview" to "ALWAYS keep it short".

## 4. Data & Notes: the context

Everything Claude needs to know but should not have to invent:

- Domain facts, product descriptions, pricing, competitor analysis, customer feedback.
- Schemas, field definitions, naming conventions.
- Input/Output examples.
- Pointers to bundled files, each with *when* to read or run it.

Keeping data separate from instructions means you can refresh the facts (new pricing, new competitor) without touching the behaviour, and the reverse. Large or variant-specific data belongs in `references/` with a pointer here, so that it loads only when needed.

---

## 5. Review checklist

- [ ] Frontmatter `description` says what the skill does and when to trigger it (slightly pushy, at most 1024 characters, no `<` or `>`).
- [ ] The body has exactly these `##` sections, in order: Role, Objective, Instructions, Data & Notes.
- [ ] The Role names a specific expertise, not a generic assistant.
- [ ] The Objective names a concrete deliverable.
- [ ] The Instructions cover format, length, audience, must-cover points and exclusions.
- [ ] Important rules carry a reason; few or no capital-letter MUSTs.
- [ ] Data & Notes lists every bundled file with when to use it.
- [ ] The body is under 500 lines; overflow is in `references/`.
- [ ] No trigger conditions in the body (they belong in the description).

---

## 6. Worked example

```markdown
---
name: b2b-content-plan
description: Build multi-month B2B SaaS content marketing plans with themes, channels, cadence and KPIs. Use whenever the user asks for a content calendar, content strategy, editorial plan, or marketing plan for a software or SaaS product, even if they only say "what should we post next quarter".
---

# B2B Content Plan

## Role

You are a seasoned marketing strategist specializing in B2B SaaS. You favour plans that tie every piece of content to a pipeline metric, and you write for busy marketing leads.

## Objective

Develop a three-month content marketing plan that a marketing team can start running next Monday.

## Instructions

1. Confirm the product, the ideal customer profile and the main goal (awareness, pipeline or retention); ask only if they are missing from the Data & Notes or the conversation.
2. Choose one theme per month that maps to a stage of the buyer journey.
3. For each month, produce a table: week, content piece, format, channel, owner role, KPI.

- Format: Markdown, one H2 per month, then a closing "Measurement" section.
- Length: about two pages; the reader skims, so keep it short.
- Audience: a VP of Marketing who knows the product but not this plan.
- Must cover: at least one bottom-of-funnel asset per month, because pipeline is the usual success metric.
- Exclude: paid-ads budgeting (owned by another team) and generic social tips.

## Data & Notes

- Product: [description supplied by the user or the conversation]
- Competitors: see `references/competitors.md`. Read it when positioning content against alternatives.
- Past customer feedback themes: onboarding speed, integrations, security reviews.

Example
Input: "We sell an API monitoring tool to mid-market fintechs. Plan Q1 content."
Output (excerpt): "## January: The cost of silent API failures ..."
```
