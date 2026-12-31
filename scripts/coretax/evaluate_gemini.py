#!/usr/bin/env python3
"""Bounded Gemini evaluation grounded in the gold record source chunk; expected citations are hidden."""
from __future__ import annotations
import hashlib
import json
import os
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
MODEL=os.getenv("GEMINI_MODEL","gemini-3.8-flash")
LEVEL=os.getenv("GEMINI_THINKING_LEVEL","MEDIUM")
LIMIT=max(1,min(int(os.getenv("GEMINI_CASE_LIMIT","10")),25))
SOURCE=Path("knowledge/coretax/benchmarks/gold-answers-reviewed-v0.1.jsonl")
CHUNKS=Path("knowledge/coretax/chunks/seed-coretax-faq.jsonl")
OUT=Path("build/coretax-gemini-evaluation.jsonl")
KEY=os.getenv("GEMINI_API_KEY")
if not KEY:
    print("GEMINI_API_KEY is not configured; refusing to run.",file=sys.stderr); sys.exit(2)
rows=[json.loads(x) for x in SOURCE.read_text(encoding="utf-8").splitlines() if x.strip()]
chunks=[json.loads(x) for x in CHUNKS.read_text(encoding="utf-8").splitlines() if x.strip()]
by_id={x.get("chunk_id"):x for x in chunks}
cases=rows[:LIMIT]
for case in cases:
    chunk=by_id.get(case.get("chunk_id"))
    if not chunk or not chunk.get("content"):
        raise SystemExit("Missing source chunk for "+str(case.get("question_id")))
    case["_context"]=chunk["content"]
def run(case):
    prompt=("Anda adalah asisten pengetahuan Coretax. Jawab dalam bahasa Indonesia hanya berdasarkan konteks sumber. "
            "Jika konteks tidak cukup, nyatakan keterbatasan dan jangan mengarang. Sertakan rujukan yang memang ada dalam konteks; "
            "jangan menebak nomor halaman atau peraturan. Ini evaluasi teknis, bukan nasihat pajak final.\\n"
            "KONTEKS SUMBER:\\n"+case["_context"]+"\\nPERTANYAAN:\\n"+case["question"]+"\\n"
            "Kembalikan bagian Jawaban dan Rujukan.")
    body={"contents":[{"role":"user","parts":[{"text":prompt}]}],
          "generationConfig":{"temperature":0,"responseMimeType":"text/plain","thinkingConfig":{"thinkingLevel":LEVEL}}}
    req=Request("https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent",
        data=json.dumps(body).encode(),headers={"Content-Type":"application/json","x-goog-api-key":KEY},method="POST")
    start=time.monotonic(); answer=""; usage={}; status="ok"; error=None
    for attempt in range(3):
        try:
            with urlopen(req, timeout=120) as response:
                payload = json.loads(response.read())
            answer = "".join(
                part.get("text", "")
                for candidate in payload.get("candidates", [])
                for part in candidate.get("content", {}).get("parts", [])
            )
            usage = payload.get("usageMetadata", {})
            break
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace").replace(KEY, "[REDACTED]")[:1500]
            status = "http_error"
            error = "HTTP " + str(exc.code) + ": " + detail
            if exc.code == 429 and ("GenerateRequestsPerDayPerProjectPerModel" in detail or "requests per day limit exceeded" in detail.lower()):
                status = "quota_exhausted_daily"
                break
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                break
            retry = re.search(r"retry in ([0-9.]+)s", detail, re.I)
            delay = min(90, float(retry.group(1)) + 1) if retry else min(60, 13 if exc.code == 429 else 2 ** attempt)
            time.sleep(delay)
        except (URLError, TimeoutError, ValueError) as exc:
            status = "request_error"
            error = str(exc).replace(KEY, "[REDACTED]")
            if attempt == 2:
                break
            time.sleep(2 ** attempt)
    return {"question_id":case["question_id"],"model":MODEL,"thinking_level":LEVEL,"status":status,
        "answer":answer,"error":error,"expected_source_id":case.get("source_id"),"expected_page":case.get("page"),
        "source_mentioned":bool(case.get("source_id") and case["source_id"] in answer),
        "page_mentioned":bool(case.get("page") and str(case["page"]) in answer),
        "response_sha256":hashlib.sha256(answer.encode()).hexdigest(),
        "latency_ms":round((time.monotonic()-start)*1000),"usage":usage,
        "evaluated_at":datetime.now(timezone.utc).isoformat(),
        "gold_review_status":case.get("review_status"),"human_tax_expert_review":case.get("human_tax_expert_review")}
OUT.parent.mkdir(parents=True,exist_ok=True)
results=[]
for index, case in enumerate(cases):
    if index:
        time.sleep(13)  # Stay below the documented 5 requests/minute free-tier ceiling.
    result=run(case)
    results.append(result)
    if result["status"] == "quota_exhausted_daily":
        for pending in cases[index+1:]:
            results.append({"question_id":pending["question_id"],"model":MODEL,
                "thinking_level":LEVEL,"status":"not_sent_daily_quota_exhausted",
                "answer":"","error":"Skipped to avoid repeated calls after daily quota exhaustion."})
        break
OUT.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10) for x in results), encoding="utf-8")
ok=[x for x in results if x["status"]=="ok"]
print(json.dumps({"model": MODEL, "thinking_level": LEVEL, "cases": len(results), "success": len(ok),
    "failed": len(results) - len(ok), "source_page_mention_screen": sum(x["source_mentioned"] and x["page_mentioned"] for x in ok),
    "errors": [{"question_id": x["question_id"], "status": x["status"], "error": x["error"]} for x in results if x["status"] != "ok"],
    "note": "Citation mention is not entailment; compare output to reviewed gold and source manually."}, ensure_ascii=False))
if len(ok) != len(results):
    sys.exit(1)
