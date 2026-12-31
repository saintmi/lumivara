#!/usr/bin/env python3
"""Run a bounded, redacted Gemini 3.8 Flash comparison against reviewed Coretax gold answers."""
from __future__ import annotations
import hashlib, json, os, sys, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")
LEVEL = os.getenv("GEMINI_THINKING_LEVEL", "MEDIUM")
LIMIT = max(1, min(int(os.getenv("GEMINI_CASE_LIMIT", "10")), 25))
SOURCE = Path("knowledge/coretax/benchmarks/gold-answers-reviewed-v0.1.jsonl")
OUT = Path("build/coretax-gemini-evaluation.jsonl")
API_KEY = os.getenv("GEMINI_API_KEY")
if not API_KEY:
    print("GEMINI_API_KEY is not configured; refusing to run.", file=sys.stderr)
    sys.exit(2)

def read_cases():
    rows = [json.loads(x) for x in SOURCE.read_text(encoding="utf-8").splitlines() if x.strip()]
    return rows[:LIMIT]

def call_model(case):
    prompt = (
        "Anda adalah asisten pengetahuan Coretax berbahasa Indonesia. Jawab hanya berdasarkan "
        "informasi dalam pertanyaan dan jangan mengarang fakta. Jika dasar tidak cukup, nyatakan "
        "tidak cukup informasi. Sertakan penanda sumber dan halaman persis seperti metadata gold "
        "yang disediakan. Ini evaluasi teknis, bukan nasihat pajak final.\n"
        f"Pertanyaan: {case['question']}\n"
        "Jangan diberi tahu ID sumber atau halaman target; gunakan hanya informasi yang benar-benar didukung pertanyaan.\n"
        "Kembalikan jawaban ringkas dengan bagian Jawaban dan Rujukan."
    )
    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0, "responseMimeType": "text/plain",
                             "thinkingConfig": {"thinkingLevel": LEVEL}},
    }
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    req = Request(url, data=json.dumps(body).encode(), headers={
        "Content-Type": "application/json", "x-goog-api-key": API_KEY
    }, method="POST")
    started = time.monotonic()
    try:
        with urlopen(req, timeout=120) as response:
            raw = response.read()
        payload = json.loads(raw)
        text = "".join(p.get("text", "") for c in payload.get("candidates", [])
                       for p in c.get("content", {}).get("parts", []))
        usage = payload.get("usageMetadata", {})
        status = "ok"
        error = None
    except HTTPError as exc:
        # Never print request headers or API key.
        raw = exc.read().decode("utf-8", "replace").replace(API_KEY, "[REDACTED]")[:2000]
        text, usage, status, error = "", {}, "http_error", f"HTTP {exc.code}: {raw}"
    except (URLError, TimeoutError, ValueError) as exc:
        text, usage, status, error = "", {}, "request_error", str(exc)
    return {
        "question_id": case["question_id"], "model": MODEL, "thinking_level": LEVEL,
        "status": status, "answer": text, "error": error,
        "expected_source_id": case["source_id"], "expected_page": case["page"],
        "source_id_mentioned": case["source_id"] in text,
        "page_reference_mentioned": str(case["page"]) in text,
        "response_sha256": hashlib.sha256(text.encode()).hexdigest(),
        "latency_ms": round((time.monotonic() - started) * 1000),
        "usage": usage, "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "gold_review_status": case.get("review_status"),
        "human_tax_expert_review": case.get("human_tax_expert_review"),
    }

OUT.parent.mkdir(parents=True, exist_ok=True)
results = [call_model(case) for case in read_cases()]
OUT.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in results), encoding="utf-8")
ok = [x for x in results if x["status"] == "ok"]
cite = [x for x in ok if x["source_id_mentioned"] and x["page_reference_mentioned"]]
print(json.dumps({
    "model": MODEL, "thinking_level": LEVEL, "cases": len(results),
    "successful_requests": len(ok), "failed_requests": len(results)-len(ok),
    "source_and_page_mention_count": len(cite),
    "note": "Citation mention is a screening signal, not citation entailment or tax-expert approval.",
    "output": str(OUT),
}, ensure_ascii=False))
if len(ok) != len(results):
    sys.exit(1)
