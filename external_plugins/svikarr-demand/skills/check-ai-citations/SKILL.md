---
name: check-ai-citations
description: For each SVIKARR buyer question, ask an AI answer engine (Exa /answer) and record which sites it cites, whether svikarr.com is cited, whether SVIKARR is named in the answer, and which domains lead. Use when asked whether SVIKARR shows up in AI answers or who AI answers cite for Foshan sourcing questions.
---

# Check AI-answer citations (SVIKARR)

1. Needs `EXA_API_KEY` from the existing Exa connector (no new keys).
2. Input: any CSV with a `question` or `prompt` column (e.g. the output of find-buyer-questions, or the 20 prompts in `research/aeo-questions-2026-12/exa-citations.csv`).
3. Run with a budget (one Exa call per question):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/svikarr_demand.py" citations --questions <questions.csv> --limit 20 --max-calls 20 \
     --out <run-dir>/exa-citations.csv --summary-out <run-dir>/citation-summary.csv
   ```
4. `exa-citations.csv` has the same shape as the 7 Dec file: `prompt,market,citation_no,url,domain,retrieval_method`.
   `citation-summary.csv` adds per question: `svikarr_cited`, `svikarr_named`, `svikarr_urls`, `leader_domain`.
5. Report: SVIKARR cited in N of M, named in K; the top domains (the script prints them); which SVIKARR pages were picked up.
6. Caveat to state: Exa's answer engine is a proxy, not ChatGPT/Perplexity/Claude themselves.
