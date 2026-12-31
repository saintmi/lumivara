#!/usr/bin/env python3
"""Extract every archived PDF page with stable physical-page provenance using pdftotext."""
from __future__ import annotations
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

manifest_path = Path(sys.argv[1] if len(sys.argv)>1 else "build/coretax-source-archive/manifest.json")
root = manifest_path.parent
out = root / "page-text"
out.mkdir(parents=True, exist_ok=True)
manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
records=[]
issues=[]
for pdf in manifest.get("pdfs", []):
    if pdf.get("status") != "archived":
        continue
    src = root / pdf["archive_path"]
    if not src.is_file():
        issues.append({"source_id":pdf.get("source_id"),"error":"archived PDF missing"})
        continue
    info=subprocess.run(["pdfinfo",str(src)],capture_output=True,text=True)
    if info.returncode:
        issues.append({"source_id":pdf.get("source_id"),"error":"pdfinfo failed"})
        continue
    match=re.search(r"^Pages:\s*(\d+)",info.stdout,re.M)
    if not match:
        issues.append({"source_id":pdf.get("source_id"),"error":"page count unavailable"})
        continue
    pages=int(match.group(1))
    safe=re.sub(r"[^A-Za-z0-9._-]+","-",pdf.get("source_id") or "source")
    page_dir=out/safe
    page_dir.mkdir(exist_ok=True)
    nonempty=0
    for page in range(1,pages+1):
        result=subprocess.run(["pdftotext","-f",str(page),"-l",str(page),"-layout",str(src),"-"],
                              capture_output=True,text=True)
        if result.returncode:
            issues.append({"source_id":pdf.get("source_id"),"page":page,"error":result.stderr[:500]})
            content=""
        else:
            content=result.stdout.replace("\x00","").strip()
        target=page_dir/f"page-{page:04d}.txt"
        target.write_text(content+"\n",encoding="utf-8")
        if content:
            nonempty += 1
        records.append({"source_id":pdf.get("source_id"),"physical_page":page,
                        "printed_page":None,"path":str(target.relative_to(root)),
                        "characters":len(content),"sha256":hashlib.sha256(content.encode()).hexdigest(),
                        "status":"extracted" if content else "empty_or_scanned_review_required"})
    pdf["page_count"]=pages
    pdf["extracted_page_count"]=pages
    pdf["nonempty_text_pages"]=nonempty
manifest["page_extraction"]={"page_records":len(records),"issues":issues,
                             "all_pages_accounted_for":not issues and
                             sum(x.get("page_count",0) for x in manifest.get("pdfs",[]) if x.get("status")=="archived")==len(records)}
(manifest_path).write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
(root/"page-extraction-index.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"page_records":len(records),"issues":len(issues),
                  "all_pages_accounted_for":manifest["page_extraction"]["all_pages_accounted_for"]}))
sys.exit(1 if issues else 0)
