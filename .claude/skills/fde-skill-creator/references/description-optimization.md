# Description Optimisation

The `description` field in the SKILL.md frontmatter is the main thing that decides whether Claude invokes a skill. After the skill content is settled, offer to tune it. This requires the `claude` CLI (`claude -p`), so it works in Claude Code and Cowork but not in Claude.ai.

## Step 1: Generate trigger eval queries

Create about 20 queries, a mix of should-trigger and should-not-trigger:

```json
[
  {"query": "the user prompt", "should_trigger": true},
  {"query": "another prompt", "should_trigger": false}
]
```

Make them realistic: concrete, detailed, with file paths, job context, column names, company names and a bit of backstory. Vary the length and register; some can be casual, lowercase or contain typos.

Bad: `"Format this data"`, `"Create a chart"`

Good: `"ok so my boss sent me 'Q4 sales final FINAL v2.xlsx' and wants a profit margin % column. revenue's in C and costs in D i think"`

**Should-trigger (8–10):** different phrasings of the same intent, cases where the user never names the skill, unusual uses, and cases where this skill competes with another and should win.

**Should-not-trigger (8–10):** near-misses that share keywords but need something else. Avoid obviously irrelevant ones ("write fibonacci" is useless as a negative for a PDF skill).

## Step 2: Review with the user

1. Read `assets/eval_review.html`.
2. Replace `__EVAL_DATA_PLACEHOLDER__` with the JSON array (unquoted; it's a JS assignment), `__SKILL_NAME_PLACEHOLDER__` with the skill name, and `__SKILL_DESCRIPTION_PLACEHOLDER__` with the current description.
3. Write it to a temp file and open it in the browser.
4. The user edits the queries and clicks **Export Eval Set**, which downloads `eval_set.json` to their Downloads folder. Check for the newest copy, such as `eval_set (1).json`.

## Step 3: Run the loop

Tell the user it will take a while, then run it in the background from this skill's directory:

```bash
python -m scripts.run_loop \
  --eval-set <path-to-trigger-eval.json> \
  --skill-path <path-to-skill> \
  --model <model-id-powering-this-session> \
  --max-iterations 5 \
  --verbose
```

Use the model ID that powers the current session so results match the user's real experience. The loop splits the queries 60/40 into train and held-out test, runs each query three times, asks Claude for improved descriptions based on the failures, and returns `best_description`, which it picks by **test** score to avoid overfitting. Tail the output from time to time and give the user progress updates.

## Step 4: Apply

Put `best_description` into the frontmatter, show the user the before and after, and report the scores.
