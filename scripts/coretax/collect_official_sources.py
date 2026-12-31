#!/usr/bin/env python3
"""Acquire official DJP Coretax PDFs and Coretaxpedia article HTML for archival."""
from __future__ import annotations
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[2]
CATALOG = ROOT / "knowledge/coretax/source-catalog.json"
OUT = Path(os.environ.get("CORETAX_ARCHIVE_OUT", "build/coretax-source-archive"))
INDEX = "https://www.pajak.go.id/id/coretaxpedia"
UA = "Lumivara-Coretax-Knowledge-Archive/1.0 (official DJP public source acquisition)"
OUT.mkdir(parents=True, exist_ok=True)

def clean_url(url: str) -> str:
    p = urlsplit(url)
    return urlunsplit((p.scheme or "https", p.netloc.lower(), p.path.rstrip("/") or "/", "", ""))

def fetch(url: str, timeout: int = 20) -> tuple[bytes, str]:
    req = Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/pdf,*/*"})
    with urlopen(req, timeout=timeout) as res:
        data = res.read()
        return data, res.headers.get("Content-Type", "")

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

class IndexLinks(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=set()
    def handle_starttag(self, tag, attrs):
        if tag.lower() == "a":
            href = dict(attrs).get("href")
            if href: self.links.add(href)

class TextExtractor(HTMLParser):
    SKIP={"script","style","noscript","svg","nav","footer"}
    BLOCK={"p","div","section","article","h1","h2","h3","h4","li","tr","br"}
    def __init__(self):
        super().__init__(convert_charrefs=True); self.skip=0; self.parts=[]; self.title=False; self.in_title=False
    def handle_starttag(self, tag, attrs):
        tag=tag.lower()
        if tag in self.SKIP: self.skip+=1
        if tag=="title": self.in_title=True
        if not self.skip and tag=="img":
            alt=dict(attrs).get("alt","")
            if alt: self.parts.append("[Image: "+alt+"]")
        if not self.skip and tag in self.BLOCK: self.parts.append("\n")
    def handle_endtag(self, tag):
        tag=tag.lower()
        if tag=="title": self.in_title=False
        if tag in self.SKIP and self.skip: self.skip-=1
        if not self.skip and tag in self.BLOCK: self.parts.append("\n")
    def handle_data(self, data):
        if not self.skip: self.parts.append(data.strip())
    def text(self):
        raw="\n".join(x for x in self.parts if x)
        raw=html.unescape(raw)
        lines=[re.sub(r"[ \t]+"," ",x).strip() for x in raw.splitlines()]
        return "\n".join(x for x in lines if x)

def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+","-",value).strip("-")[:100] or "source"

catalog=json.loads(CATALOG.read_text(encoding="utf-8"))
manuals={}
for s in catalog.get("sources",[]):
    if s.get("source_class")=="official_pdf_manual" and s.get("indexed_in_official_manual_index") is True:
        manuals.setdefault(clean_url(s["url"]),s)
faq_sources={}
for s in catalog.get("sources",[]):
    if s.get("source_class")=="official_faq" and s.get("url"):
        faq_sources.setdefault(clean_url(s["url"]),s)

manifest={"created_at":datetime.now(timezone.utc).isoformat(),"index_url":INDEX,
          "manual_indexed_count":len(manuals),"faq_catalog_unique_count":len(faq_sources),
          "discovered_faq_urls":[],"pdfs":[],"html_pages":[],"errors":[]}

# Fetch the official index and discover canonical Coretaxpedia links exposed in its HTML.
try:
    index_bytes, index_type=fetch(INDEX)
    (OUT/"coretaxpedia-index.html").write_bytes(index_bytes)
    parser=IndexLinks(); parser.feed(index_bytes.decode("utf-8","replace"))
    for href in parser.links:
        u=clean_url(urljoin(INDEX,href))
        host=urlsplit(u).netloc.lower()
        if host.endswith("pajak.go.id") and "/id/coretaxpedia/" in urlsplit(u).path and u != clean_url(INDEX):
            faq_sources.setdefault(u,{"source_id":"DISCOVERED-"+sha(u.encode())[:12],"title":"","url":u,"publisher":"DJP","source_class":"official_faq_discovered_from_index"})
except Exception as e:
    manifest["errors"].append({"url":INDEX,"error":repr(e)})

manifest["discovered_faq_urls"]=sorted(faq_sources)
(OUT/"pdfs").mkdir(exist_ok=True); (OUT/"html").mkdir(exist_ok=True); (OUT/"text").mkdir(exist_ok=True)

for url,src in manuals.items():
    rec={"source_id":src.get("source_id"),"title":src.get("title"),"url":url,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    try:
        data,ctype=fetch(url)
        if not data.startswith(b"%PDF-"):
            raise ValueError(f"Response is not a PDF (content-type={ctype}, first_bytes={data[:20]!r})")
        name=safe_name(src.get("source_id") or sha(url.encode())[:12])+".pdf"
        path=OUT/"pdfs"/name; path.write_bytes(data)
        rec.update(status="archived",content_type=ctype,bytes=len(data),sha256=sha(data),archive_path=str(path.relative_to(OUT)))
        try:
            info=subprocess.run(["pdfinfo",str(path)],capture_output=True,text=True,check=True).stdout
            m=re.search(r"^Pages:\s+(\d+)",info,re.M)
            rec["page_count"]=int(m.group(1)) if m else None
        except Exception as e: rec["pdfinfo_error"]=repr(e)
    except Exception as e:
        rec.update(status="blocked",error=repr(e))
        manifest["errors"].append({"url":url,"error":repr(e)})
    manifest["pdfs"].append(rec)
    (OUT/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    time.sleep(0.1)

for url,src in faq_sources.items():
    rec={"source_id":src.get("source_id"),"title":src.get("title"),"url":url,"retrieved_at":datetime.now(timezone.utc).isoformat()}
    try:
        data,ctype=fetch(url)
        if "html" not in ctype.lower() and not data.lstrip().startswith(b"<"):
            raise ValueError(f"Response is not HTML (content-type={ctype})")
        name=safe_name(src.get("source_id") or sha(url.encode())[:12])
        (OUT/"html"/(name+".html")).write_bytes(data)
        ex=TextExtractor(); ex.feed(data.decode("utf-8","replace")); text=ex.text()
        (OUT/"text"/(name+".txt")).write_text(text+"\n",encoding="utf-8")
        rec.update(status="archived",content_type=ctype,bytes=len(data),sha256=sha(data),
                   extracted_chars=len(text),archive_html="html/"+name+".html",archive_text="text/"+name+".txt")
        upd=re.search(r"Diperbarui\s+[^\n]+",text,re.I)
        if upd: rec["updated_date_text"]=upd.group(0)
    except Exception as e:
        rec.update(status="blocked",error=repr(e))
        manifest["errors"].append({"url":url,"error":repr(e)})
    manifest["html_pages"].append(rec)
    (OUT/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
    time.sleep(0.1)

manifest["pdf_archived_count"]=sum(x["status"]=="archived" for x in manifest["pdfs"])
manifest["pdf_blocked_count"]=sum(x["status"]=="blocked" for x in manifest["pdfs"])
manifest["html_archived_count"]=sum(x["status"]=="archived" for x in manifest["html_pages"])
manifest["html_blocked_count"]=sum(x["status"]=="blocked" for x in manifest["html_pages"])
(OUT/"manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + chr(10), encoding="utf-8")
md=["# Coretax official source acquisition manifest","",
    f"Retrieved: {manifest['created_at']}",
    f"Indexed official manuals: {manifest['manual_indexed_count']}",
    f"PDF archived: {manifest['pdf_archived_count']} / {manifest['manual_indexed_count']}",
    f"PDF blocked: {manifest['pdf_blocked_count']}",
    f"FAQ URLs: {len(manifest['discovered_faq_urls'])}",
    f"HTML archived: {manifest['html_archived_count']}",
    f"HTML blocked: {manifest['html_blocked_count']}","",
    "| Type | Source ID | Status | Bytes | SHA-256 | Pages/chars | URL |",
    "|---|---|---|---:|---|---:|---|"]
for x in manifest["pdfs"]:
    md.append(f"| PDF | {x.get('source_id')} | {x['status']} | {x.get('bytes','')} | {x.get('sha256','')} | {x.get('page_count','')} | {x['url']} |")
for x in manifest["html_pages"]:
    md.append(f"| HTML | {x.get('source_id')} | {x['status']} | {x.get('bytes','')} | {x.get('sha256','')} | {x.get('extracted_chars','')} | {x['url']} |")
(OUT/"manifest.md").write_text("\n".join(md)+"\n",encoding="utf-8")
zip_path=OUT.parent/"coretax-official-source-archive.zip"
with zipfile.ZipFile(zip_path,"w",zipfile.ZIP_DEFLATED) as z:
    for p in OUT.rglob("*"):
        if p.is_file(): z.write(p,p.relative_to(OUT.parent))
print(json.dumps({"pdf_archived":manifest["pdf_archived_count"],"pdf_blocked":manifest["pdf_blocked_count"],
                  "html_archived":manifest["html_archived_count"],"html_blocked":manifest["html_blocked_count"],
                  "archive":str(zip_path),"manifest":str(OUT/"manifest.json")},ensure_ascii=False))
if manifest["pdf_archived_count"]==0 and manifest["html_archived_count"]==0:
    sys.exit(2)
