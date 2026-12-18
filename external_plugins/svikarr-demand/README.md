# svikarr-demand

Demand research for [SVIKARR](https://svikarr.com), a Foshan furniture and building-materials sourcing
service for US and Australian buyers.

| Skill | What it does |
|---|---|
| `find-buyer-questions` | Exa search over US/AU forums by category, dedupes against earlier research, writes `questions.csv` |
| `check-ai-citations` | Exa `/answer` per question: citations, is svikarr.com cited / SVIKARR named, leading domains |
| `weekly-demand-brief` | New + rising questions, citation leaders and changes, content ideas → `svikarr_marketing/research` |

The helper `scripts/svikarr_demand.py` is Python 3 stdlib only. It reads `EXA_API_KEY` (the existing
Exa connector key) and sends it only to `api.exa.ai`. Each command takes `--max-calls`, a hard cap on
Exa calls (default 20). CSV shapes match `svikarr_marketing/research/aeo-questions-2026-12`.

Known gap: **Reddit is not covered** — Exa returns no reddit.com pages.

Tests: `python3 -m unittest discover -s external_plugins/svikarr-demand/tests`

License: MIT.
