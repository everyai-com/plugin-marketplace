---
name: weekly-demand-brief
description: Write SVIKARR's weekly demand brief (new and rising buyer questions, AI-citation leaders and changes, content ideas) into everyai-com/svikarr_marketing/research. Use when asked for the SVIKARR weekly brief or demand update.
---

# Weekly demand brief (SVIKARR)

1. Run the two other skills for this week into `<svikarr_marketing>/research/demand-<YYYY-MM-DD>/`
   (questions: `--max-calls 20`; citations: `--limit 20 --max-calls 20`, so at most 40 Exa calls a week).
2. Find last week's run folder (`research/demand-*`, or `research/aeo-questions-2026-12` for the first week).
3. Build the brief:
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/svikarr_demand.py" brief \
     --questions <this>/questions.csv --previous-questions <last>/questions.csv \
     --citations <this>/exa-citations.csv --previous-citations <last>/exa-citations.csv \
     --summary <this>/citation-summary.csv --out <this>/brief.md
   ```
4. Edit the content ideas so each names a concrete page (existing svikarr.com tool/blog page or NEW).
   **Never put any SVIKARR fee figure** in the brief or in proposed pages.
5. Commit the run folder to `svikarr_marketing` on a branch and open a PR there; do not push to its main.
6. Keep the Reddit gap note in the brief.
