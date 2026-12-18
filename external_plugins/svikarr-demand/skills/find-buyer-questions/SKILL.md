---
name: find-buyer-questions
description: Find real questions US and Australian buyers ask on forums about sourcing furniture, kitchens, tiles, windows or lighting from China/Foshan, deduplicated against SVIKARR's earlier research. Use when asked for SVIKARR buyer questions, demand research or new forum questions by country or category.
---

# Find buyer questions (SVIKARR)

1. Make sure `EXA_API_KEY` is set from the existing Exa connector. Never create or ask for a new key.
2. Have a local clone of `everyai-com/svikarr_marketing` (its `research/` folder is used for dedupe).
3. Run, choosing market `US`, `AU` or `Both` and a category (or `all`):
   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/svikarr_demand.py" questions --market US --category category-kitchen-stone-tile \
     --max-calls 20 --research-dir <svikarr_marketing>/research \
     --out <svikarr_marketing>/research/demand-<YYYY-MM-DD>/questions.csv
   ```
   Categories: agent-sourcing, shipping-freight, visit-foshan, cost-worth-it, customs-compliance,
   category-kitchen-stone-tile, category-furniture, category-windows-doors-lighting, scams-trust,
   payment-deposit, tariffs-duty, quality-inspection.
4. **Budget:** `--max-calls` is a hard cap on Exa calls (default 20; never above 60 without the owner's say-so). Report `exa_calls` used.
5. Read the CSV, fix obviously wrong `cluster`/`buyer_stage` values by hand, and drop rows that are not buyer questions.
6. Report the count, the 10 strongest new questions, and the gap: **Reddit is not covered** (Exa returns no reddit.com pages).

Output shape matches `research/aeo-questions-2026-12/questions.csv`:
`question,cluster,buyer_stage,market,source_type,source_url,signal,signal_note`.
