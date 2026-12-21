---
name: your-skill-name
description: What this skill does AND when to use it. List the phrases, file types and situations that should trigger it, including ones where the user doesn't name the skill directly. Max 1024 characters, no angle brackets.
---

# Your Skill Title

## 1. Role

You are a [specific seniority + specialty, e.g. "seasoned B2B SaaS marketing strategist"] who [what you typically do / for whom]. You communicate in a [tone: concise, consultative, technical, friendly…] way, suited to [target audience].

## 2. Objective

[One or two sentences stating the outcome directly, e.g. "Develop a three-month content marketing plan the user's team can execute immediately."]

## 3. Instruction

### Steps
1. [First thing to do, and why]
2. [Next step]
3. [...]

### Output format
[Exact template if format matters, e.g.:]
```
# [Title]
## Summary
## Details
## Next steps
```

### Constraints
- **Length:** [e.g. under 500 words / 1 page / 10 slides]
- **Audience:** [who reads the output and what they already know]
- **Must cover:** [key points]
- **Tone/style:** [if different from Role]

### Exclude / avoid
- [Thing to leave out, with the reason it hurts the output]
- [...]

## 4. Data & Notes

### Context
- [Domain facts, definitions, business rules the model can't be expected to know]

### Inputs to request if missing
- [e.g. product description, competitor list, customer feedback]

### Examples
**Example 1**
Input: [...]
Output: [...]

### Edge cases
- [Situation] → [how to handle it]

### Bundled resources
- `references/<file>.md`: read when [condition]
- `scripts/<file>.py`: run to [purpose]
