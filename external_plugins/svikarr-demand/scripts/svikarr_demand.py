#!/usr/bin/env python3
"""SVIKARR demand research helper (stdlib only).

Subcommands:
  questions  find buyer questions on forums through Exa /search, dedupe, write questions CSV
  citations  ask Exa /answer each question, record citations, flag SVIKARR, rank leaders
  brief      compare the latest run with earlier runs and write a weekly brief

Every network subcommand takes --max-calls (hard Exa budget cap; default 20).
The Exa key is read from EXA_API_KEY and sent only to api.exa.ai.
CSV shapes match svikarr_marketing/research/aeo-questions-2026-12.
"""
import argparse
import csv
import datetime as dt
import glob
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict

EXA_BASE = "https://api.exa.ai"
QUESTION_FIELDS = ["question", "cluster", "buyer_stage", "market", "source_type",
                   "source_url", "signal", "signal_note"]
CITATION_FIELDS = ["prompt", "market", "citation_no", "url", "domain", "retrieval_method"]
SUMMARY_FIELDS = ["prompt", "market", "citations", "svikarr_cited", "svikarr_named",
                  "svikarr_urls", "leader_domain", "brands_named"]

# Forums per market. Reddit is listed nowhere: Exa returns no reddit.com pages (known gap).
FORUMS = {
    "US": ["houzz.com", "quora.com", "contractortalk.com", "gardenweb.com",
           "city-data.com", "forums.redflagdeals.com"],
    "AU": ["ozbargain.com.au", "forums.whirlpool.net.au", "homeone.com.au",
           "productreview.com.au", "renovate.com.au"],
}

# category -> (search seed phrases, keywords used to assign the category back)
CATEGORIES = {
    "agent-sourcing": (["China sourcing agent furniture", "Foshan buying agent or Alibaba"],
                       ["agent", "alibaba", "sourcing"]),
    "shipping-freight": (["ship furniture container from China to my house", "LCL furniture shipping China"],
                         ["ship", "container", "freight", "lcl", "fcl"]),
    "visit-foshan": (["Foshan furniture market trip Lecong Louvre", "visit Foshan buy furniture"],
                     ["foshan", "lecong", "shunde", "louvre", "trip", "visa", "ciff", "canton"]),
    "cost-worth-it": (["is buying furniture from China worth it", "why is furniture so expensive import China"],
                      ["worth", "expensive", "save", "cost"]),
    "customs-compliance": (["import furniture from China customs broker biosecurity", "asbestos tiles from China import"],
                           ["customs", "broker", "biosecurity", "asbestos", "watermark", "compliance"]),
    "category-kitchen-stone-tile": (["kitchen cabinets direct from China", "quartz benchtop porcelain tile from China"],
                                    ["kitchen", "cabinet", "quartz", "tile", "stone", "benchtop", "countertop"]),
    "category-furniture": (["sofa from China quality", "solid wood furniture made in China"],
                           ["sofa", "furniture", "bed", "table", "chair"]),
    "category-windows-doors-lighting": (["double glazed windows from China", "chandelier from China UL listed"],
                                        ["window", "door", "chandelier", "light"]),
    "scams-trust": (["China furniture supplier scam recourse", "ordered furniture from China damaged refund"],
                    ["scam", "trust", "refund", "recourse", "damaged", "legit"]),
    "payment-deposit": (["pay Chinese furniture factory deposit safely", "wire transfer China supplier risk"],
                        ["pay", "deposit", "wire", "payment"]),
    "tariffs-duty": (["tariff on furniture from China", "anti-dumping duty cabinets China"],
                     ["tariff", "duty", "dumping", "de minimis"]),
    "quality-inspection": (["third party inspection furniture China", "quality of furniture shipped from China"],
                           ["inspection", "quality", "qc"]),
}

STAGES = [("post-purchase", ["arrived", "received", "after", "damaged"]),
          ("ready-to-buy", ["ship", "pay", "deposit", "customs", "tariff", "container", "broker"]),
          ("solution-aware", ["agent", "alibaba", "factory", "foshan", "supplier", "market"])]

SVIKARR_DOMAIN = "svikarr.com"


# ---------- pure helpers (unit tested) ----------

def norm_question(text):
    t = re.sub(r"\(.*?\)", " ", (text or "").lower())
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    stop = {"the", "a", "an", "to", "from", "of", "in", "for", "and", "or", "i", "my", "is", "it", "do", "does"}
    return " ".join(w for w in t.split() if w not in stop)


def norm_url(url):
    p = urllib.parse.urlsplit((url or "").strip())
    host = p.netloc.lower().removeprefix("www.")
    return host + p.path.rstrip("/")


def domain_of(url):
    return urllib.parse.urlsplit(url or "").netloc.lower().removeprefix("www.")


def title_to_question(title):
    """Turn a forum thread title into a question, or None if it is not buyer-like."""
    t = re.sub(r"\s*•.*$", "", (title or "").strip())
    t = re.sub(r"\s*[|\-–—]\s*(Houzz|Quora|OzBargain|Whirlpool Forums?|Contractor Talk|HomeOne).*$", "", t, flags=re.I).strip()
    if len(t) < 12 or len(t) > 220:
        return None
    if not t.endswith("?"):
        if re.match(r"(?i)(how|what|why|is|are|can|should|has|have|does|do|where|which|who|any|anyone|best)\b", t):
            t += "?"
        else:
            return None
    return t[0].upper() + t[1:]


def classify(question, wanted=None):
    q = question.lower()
    cluster = wanted
    if not cluster:
        cluster = "other"
        for name, (_, kws) in CATEGORIES.items():
            if any(k in q for k in kws):
                cluster = name
                break
    stage = "problem-aware"
    for name, kws in STAGES:
        if any(k in q for k in kws):
            stage = name
            break
    return cluster, stage


def source_type(domain):
    for key in ["houzz", "quora", "ozbargain", "whirlpool", "homeone", "contractortalk", "productreview"]:
        if key in domain:
            return key
    return "forum"


def dedupe(rows, existing):
    """Drop rows whose normalized question or URL+question is already known (incl. within rows)."""
    seen_q = {norm_question(r["question"]) for r in existing}
    out = []
    for r in rows:
        k = norm_question(r["question"])
        if not k or k in seen_q:
            continue
        seen_q.add(k)
        out.append(r)
    return out


def svikarr_flags(answer_text, citation_urls):
    urls = [u for u in citation_urls if domain_of(u).endswith(SVIKARR_DOMAIN)]
    named = bool(re.search(r"\bsvikarr\b", answer_text or "", re.I))
    return bool(urls), named, urls


def leaders(citation_rows, top=10):
    c = Counter(r["domain"] for r in citation_rows)
    prompts = defaultdict(set)
    for r in citation_rows:
        prompts[r["domain"]].add(r["prompt"])
    return [(d, n, len(prompts[d])) for d, n in c.most_common(top)]


# ---------- IO ----------

class Budget:
    def __init__(self, max_calls):
        self.max_calls = max_calls
        self.used = 0

    def take(self):
        if self.used >= self.max_calls:
            return False
        self.used += 1
        return True


def exa(path, payload):
    key = os.environ.get("EXA_API_KEY")
    if not key:
        sys.exit("EXA_API_KEY is not set. Use the workspace's existing Exa connector key; do not create a new one.")
    req = urllib.request.Request(EXA_BASE + path, data=json.dumps(payload).encode(),
                                 headers={"x-api-key": key, "Content-Type": "application/json",
                                          "User-Agent": "svikarr-demand/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        print(f"exa {path} HTTP {e.code}: {e.read()[:200]!r}", file=sys.stderr)
        return {}


def read_csv(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, fields, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def known_questions(research_dir):
    rows = []
    for p in glob.glob(os.path.join(research_dir or "", "**", "questions*.csv"), recursive=True):
        rows += read_csv(p)
    return rows


# ---------- commands ----------

def cmd_questions(a):
    budget = Budget(a.max_calls)
    markets = ["US", "AU"] if a.market == "Both" else [a.market]
    cats = list(CATEGORIES) if a.category == "all" else [a.category]
    found = []
    for cat in cats:
        for seed in CATEGORIES[cat][0]:
            for m in markets:
                if not budget.take():
                    break
                res = exa("/search", {"query": seed + " forum question", "numResults": a.per_query,
                                      "includeDomains": FORUMS[m], "type": "auto"})
                for item in res.get("results", []):
                    q = title_to_question(item.get("title"))
                    if not q:
                        continue
                    cluster, stage = classify(q, cat if a.category != "all" else None)
                    d = domain_of(item.get("url"))
                    found.append({"question": q, "cluster": cluster, "buyer_stage": stage, "market": m,
                                  "source_type": source_type(d), "source_url": item.get("url"),
                                  "signal": "estimated:low",
                                  "signal_note": f"via Exa search '{seed}' {item.get('publishedDate') or ''}".strip()})
    new = dedupe(found, known_questions(a.research_dir))
    write_csv(a.out, QUESTION_FIELDS, new)
    print(json.dumps({"exa_calls": budget.used, "max_calls": a.max_calls, "found": len(found),
                      "new_after_dedupe": len(new), "out": a.out,
                      "gap": "Reddit not covered: Exa returns no reddit.com pages"}, indent=2))


def cmd_citations(a):
    budget = Budget(a.max_calls)
    qs = read_csv(a.questions)
    if a.limit:
        qs = qs[: a.limit]
    cites, summary = [], []
    for q in qs:
        prompt = q.get("prompt") or q.get("question")
        market = q.get("market", "Both")
        if not budget.take():
            print(f"budget reached after {budget.used} calls; {len(qs) - len(summary)} questions skipped",
                  file=sys.stderr)
            break
        res = exa("/answer", {"query": prompt, "text": False})
        urls = [c.get("url") for c in res.get("citations", []) if c.get("url")]
        rows = [{"prompt": prompt, "market": market, "citation_no": i + 1, "url": u, "domain": domain_of(u),
                 "retrieval_method": "exa-answer"} for i, u in enumerate(urls)]
        cites += rows
        cited, named, s_urls = svikarr_flags(res.get("answer", ""), urls)
        top = Counter(r["domain"] for r in rows).most_common(1)
        summary.append({"prompt": prompt, "market": market, "citations": len(urls),
                        "svikarr_cited": "yes" if cited else "no", "svikarr_named": "yes" if named else "no",
                        "svikarr_urls": " ".join(s_urls), "leader_domain": top[0][0] if top else "",
                        "brands_named": ""})
    write_csv(a.out, CITATION_FIELDS, cites)
    write_csv(a.summary_out, SUMMARY_FIELDS, summary)
    print(json.dumps({"exa_calls": budget.used, "max_calls": a.max_calls, "prompts": len(summary),
                      "svikarr_cited": sum(s["svikarr_cited"] == "yes" for s in summary),
                      "svikarr_named": sum(s["svikarr_named"] == "yes" for s in summary),
                      "leaders": [{"domain": d, "citations": n, "prompts": p} for d, n, p in leaders(cites)]},
                     indent=2))


def cmd_brief(a):
    cur_q, prev_q = read_csv(a.questions), read_csv(a.previous_questions) if a.previous_questions else []
    new_q = dedupe(cur_q, prev_q)
    cur_c, prev_c = read_csv(a.citations), read_csv(a.previous_citations) if a.previous_citations else []
    cur_cl, prev_cl = Counter(r["cluster"] for r in cur_q), Counter(r["cluster"] for r in prev_q)
    rising = sorted(((c, n, prev_cl.get(c, 0)) for c, n in cur_cl.items() if n > prev_cl.get(c, 0)),
                    key=lambda x: x[2] - x[1])
    summ = read_csv(a.summary) if a.summary else []
    lines = [f"# SVIKARR weekly demand brief ({a.date})", "",
             "Generated by the svikarr-demand plugin. Exa answers are a proxy for AI answers, not ChatGPT/Perplexity themselves. "
             "Reddit is not covered (Exa returns no reddit.com pages).", "",
             f"## New questions this week ({len(new_q)})", "",
             "| Question | Cluster | Mkt | Source |", "|---|---|---|---|"]
    for r in new_q[:40]:
        lines.append(f"| {r['question'].replace('|', '/')} | {r['cluster']} | {r['market']} | [{r['source_type']}]({r['source_url']}) |")
    lines += ["", "## Rising clusters", "", "| Cluster | This run | Before |", "|---|---|---|"]
    lines += [f"| {c} | {n} | {p} |" for c, n, p in rising] or ["| (none) | | |"]
    lines += ["", "## AI-answer citations", ""]
    if summ:
        cited = [s for s in summ if s["svikarr_cited"] == "yes"]
        named = [s for s in summ if s["svikarr_named"] == "yes"]
        lines.append(f"SVIKARR cited in {len(cited)} of {len(summ)} answers, named in {len(named)}.")
    lines += ["", "| Domain | Citations | Prompts | Change |", "|---|---|---|---|"]
    prev_lead = {d: n for d, n, _ in leaders(prev_c, 50)}
    for d, n, p in leaders(cur_c):
        lines.append(f"| {d} | {n} | {p} | {n - prev_lead.get(d, 0):+d} |")
    lines += ["", "## Content ideas", ""]
    uncited = [s["prompt"] for s in summ if s["svikarr_cited"] == "no"][:5]
    for c, n, p in rising[:5]:
        lines.append(f"- **{c}** is rising ({p} → {n}): add or refresh an answer page with a FAQ block.")
    for pr in uncited:
        lines.append(f"- Not cited for \"{pr}\": write a direct answer page; open with one line naming SVIKARR.")
    lines += ["", "_Never publish SVIKARR fee figures in any page proposed here._", ""]
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(a.out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    q = sub.add_parser("questions")
    q.add_argument("--market", choices=["US", "AU", "Both"], default="Both")
    q.add_argument("--category", choices=["all"] + list(CATEGORIES), default="all")
    q.add_argument("--max-calls", type=int, default=20)
    q.add_argument("--per-query", type=int, default=10)
    q.add_argument("--research-dir", help="svikarr_marketing/research, for dedupe against known questions")
    q.add_argument("--out", required=True)
    q.set_defaults(func=cmd_questions)
    c = sub.add_parser("citations")
    c.add_argument("--questions", required=True, help="CSV with a 'question' or 'prompt' column")
    c.add_argument("--limit", type=int, default=0)
    c.add_argument("--max-calls", type=int, default=20)
    c.add_argument("--out", required=True, help="exa-citations.csv shape")
    c.add_argument("--summary-out", required=True)
    c.set_defaults(func=cmd_citations)
    b = sub.add_parser("brief")
    b.add_argument("--questions", required=True)
    b.add_argument("--previous-questions")
    b.add_argument("--citations", required=True)
    b.add_argument("--previous-citations")
    b.add_argument("--summary")
    b.add_argument("--date", default=dt.date.today().isoformat())
    b.add_argument("--out", required=True)
    b.set_defaults(func=cmd_brief)
    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    main()
