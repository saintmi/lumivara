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
KEYS=[(name, os.getenv(name, "").strip()) for name in ("GEMINI_API_KEY","GEMINI_API_KEY_1","GEMINI_API_KEY_2","GEMINI_API_KEY_3","GEMINI_API_KEY_4","GEMINI_API_KEY_5","GEMINI_API_KEY_6","GEMINI_API_KEY_7","GEMINI_API_KEY_8","GEMINI_API_KEY_9")]
KEYS=[item for item in KEYS if item[1]]
if not KEYS:
    print("No Gemini API key secrets configured.",file=sys.stderr); sys.exit(2)
EXHAUSTED=set()
NEXT_ALLOWED={name:0.0 for name,_ in KEYS}
ROTATION_INDEX=0
rows=[json.loads(x) for x in SOURCE.read_text(encoding="utf-8").splitlines() if x.strip()]
chunks=[json.loads(x) for x in CHUNKS.read_text(encoding="utf-8").splitlines() if x.strip()]
by_id={x.get("chunk_id"):x for x in chunks}
cases=rows[:LIMIT]
for case in cases:
    chunk=by_id.get(case.get("chunk_id"))
    if not chunk or not chunk.get("content"):
        raise SystemExit("Missing source chunk for "+str(case.get("question_id")))
    case["_context"]=chunk["content"]
def run_with_key(case,key_name,key):
    global NEXT_ALLOWED
    wait=max(0.0,NEXT_ALLOWED[key_name]-time.monotonic())
    if wait: time.sleep(wait)
    prompt=("Anda adalah asisten pengetahuan Coretax. Jawab dalam bahasa Indonesia hanya berdasarkan konteks sumber. "
            "Jika konteks tidak cukup, nyatakan keterbatasan dan jangan mengarang. Sertakan rujukan yang memang ada dalam konteks; "
            "jangan menebak nomor halaman atau peraturan. Ini evaluasi teknis, bukan nasihat pajak final.\\n"
            "KONTEKS SUMBER:\\n"+case["_context"]+"\\nPERTANYAAN:\\n"+case["question"]+"\\n"
            "Kembalikan bagian Jawaban dan Rujukan.")
    body={"contents":[{"role":"user","parts":[{"text":prompt}]}],
          "generationConfig":{"temperature":0,"responseMimeType":"text/plain","thinkingConfig":{"thinkingLevel":LEVEL}}}
    req=Request("https://generativelanguage.googleapis.com/v1beta/models/"+MODEL+":generateContent",
        data=json.dumps(body).encode(),headers={"Content-Type":"application/json","x-goog-api-key":key},method="POST")
    start=time.monotonic(); answer=""; usage={}; status="ok"; error=None
    NEXT_ALLOWED[key_name]=time.monotonic()+13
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
            detail = exc.read().decode("utf-8", "replace").replace(key, "[REDACTED]")[:1500]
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
            error = str(exc).replace(key, "[REDACTED]")
            if attempt == 1:
                break
            time.sleep(8)
    return {"question_id":case["question_id"],"model":MODEL,"thinking_level":LEVEL,"key_slot":key_name,"status":status,
        "answer":answer,"error":error,"expected_source_id":case.get("source_id"),"expected_page":case.get("page"),
        "source_mentioned":bool(case.get("source_id") and case["source_id"] in answer),
        "page_mentioned":bool(case.get("page") and str(case["page"]) in answer),
        "response_sha256":hashlib.sha256(answer.encode()).hexdigest(),
        "latency_ms":round((time.monotonic()-start)*1000),"usage":usage,
        "evaluated_at":datetime.now(timezone.utc).isoformat(),
        "gold_review_status":case.get("review_status"),"human_tax_expert_review":case.get("human_tax_expert_review")}
OUT.parent.mkdir(parents=True,exist_ok=True)
results=[]
for case in cases:
    attempted=[]
    result=None
    for offset in range(len(KEYS)):
        slot=(ROTATION_INDEX+offset)%len(KEYS)
        key_name,key=KEYS[slot]
        if key_name in EXHAUSTED: continue
        candidate=run_with_key(case,key_name,key)
        attempted.append(key_name)
        if candidate["status"]=="quota_exhausted_daily":
            EXHAUSTED.add(key_name)
            continue
        transient = candidate["status"] == "request_error" or (
            candidate["status"] == "http_error" and any(
                code in (candidate.get("error") or "")
                for code in ("HTTP 500", "HTTP 502", "HTTP 503", "HTTP 504")
            )
        )
        if transient:
            result = candidate
            continue
        result=candidate
        ROTATION_INDEX=(slot+1)%len(KEYS)
        break
    if result and result["status"] in ("request_error", "http_error"):
        result["status"] = "failed_after_key_rotation"
        result["error"] = (result.get("error") or "") + "; transient failure persisted across available key slots."
    if result is None:
        result={"question_id":case["question_id"],"model":MODEL,"thinking_level":LEVEL,
            "status":"not_sent_all_keys_daily_quota_exhausted","answer":"",
            "error":"All configured key projects reported daily quota exhaustion.",
            "attempted_key_slots":attempted}
    results.append(result)
OUT.write_text("".join(json.dumps(x, ensure_ascii=False) + chr(10) for x in results), encoding="utf-8")
ok=[x for x in results if x["status"]=="ok"]
print(json.dumps({"model": MODEL, "thinking_level": LEVEL, "configured_key_slots": len(KEYS), "exhausted_key_slots": sorted(EXHAUSTED), "cases": len(results), "success": len(ok),
    "failed": len(results) - len(ok), "source_page_mention_screen": sum(x["source_mentioned"] and x["page_mentioned"] for x in ok),
    "errors": [{"question_id": x["question_id"], "status": x["status"], "error": x["error"]} for x in results if x["status"] != "ok"],
    "note": "Citation mention is not entailment; compare output to reviewed gold and source manually."}, ensure_ascii=False))
if len(ok) != len(results):
    sys.exit(1)
