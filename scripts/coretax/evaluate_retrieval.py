#!/usr/bin/env python3
"""Reproducible lexical retrieval smoke/holdout evaluator for Coretax chunks."""
from __future__ import annotations
import json, math, re
from pathlib import Path
from collections import Counter

ROOT=Path(".")
CHUNKS=ROOT/"knowledge/coretax/chunks/seed-coretax-faq.jsonl"
CASES=ROOT/"knowledge/coretax/benchmarks/retrieval-citation-smoke-v0.1.jsonl"
OUT=ROOT/"build/coretax-retrieval-evaluation.json"
def terms(s):
    return set(re.findall(r"[a-z0-9]+",s.lower()))
chunks=[json.loads(x) for x in CHUNKS.read_text(encoding="utf-8").splitlines() if x.strip()]
cases=[json.loads(x) for x in CASES.read_text(encoding="utf-8").splitlines() if x.strip()]
results=[]
for case in cases:
    q=terms(case["query"])
    ranked=sorted(chunks,key=lambda c:(len(q & terms(c.get("content","")+" "+c.get("keywords",""))),len(q & terms(c.get("topic","")))),reverse=True)
    ids=[x["chunk_id"] for x in ranked[:10]]
    expected=set(case.get("expected_chunk_ids",[]))
    ranks=[i+1 for i,x in enumerate(ranked[:10]) if x["chunk_id"] in expected]
    results.append({"test_id":case["test_id"],"top10":ids,"expected":sorted(expected),
                    "reciprocal_rank":1/ranks[0] if ranks else 0,
                    "hit_at_3":bool(set(ids[:3])&expected),"hit_at_5":bool(set(ids[:5])&expected),
                    "citation_required":case.get("citation_required",True)})
n=len(results)
report={"metric_type":"lexical wiring smoke only; not blind RAG or semantic evaluation",
        "cases":n,"recall_at_3":sum(x["hit_at_3"] for x in results)/n if n else 0,
        "recall_at_5":sum(x["hit_at_5"] for x in results)/n if n else 0,
        "mrr":sum(x["reciprocal_rank"] for x in results)/n if n else 0,
        "results":results}
OUT.parent.mkdir(exist_ok=True)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({k:v for k,v in report.items() if k!="results"},ensure_ascii=False))
