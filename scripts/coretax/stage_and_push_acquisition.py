#!/usr/bin/env python3
"""Owner helper: stage and commit the full Coretax W1 acquisition bundle with integrity gates.

The acquisition session verified original bytes but could only commit small text artifacts
through its text-only GitHub write path. Run this script from a machine with `git` access to
saintmi/lumivara (branch `main`) and the delivered bundle.

Usage:
  python stage_and_push_acquisition.py --bundle <dir-with-delivered-tree> --repo /path/to/lumivara [--push]

Bundle layout (as delivered) mirrors the repository:
  knowledge/coretax/raw/djp-manuals/*.pdf
  knowledge/coretax/raw/coretaxpedia/*.html
  knowledge/coretax/extracted/manuals/*
  knowledge/coretax/extracted/faq/*
  ROADMAP.updated.md            (apply as ROADMAP.md)

Behaviour:
  1. Reads knowledge/coretax/acquisition/checksums.sha256 from the repo checkout.
  2. For each bundle file whose repo-relative path appears in checksums.sha256, verifies
     SHA-256 BEFORE staging. Any mismatch or missing file aborts with a report (no commit).
  3. Applies ROADMAP.updated.md -> ROADMAP.md (byte check: existing ROADMAP.md must match the
     pre-update base hash recorded in acquisition-report.md; refuses to overwrite if the repo
     ROADMAP.md changed since the update was produced).
  4. Stages verified files, commits to main in batches, optionally pushes (no force ever).
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git(repo: Path, *cmd: str) -> str:
    out = subprocess.run(["git", "-C", str(repo), *cmd], capture_output=True, text=True)
    if out.returncode != 0:
        raise RuntimeError(f"git {' '.join(cmd)} failed: {out.stderr}\n{out.stdout}")
    return out.stdout.strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--bundle", required=True)
    ap.add_argument("--repo", default=".")
    ap.add_argument("--push", action="store_true", help="push to origin main after committing (never force)")
    ap.add_argument("--batch", type=int, default=40, help="files per commit")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    bundle = Path(args.bundle).resolve()
    sums = {}
    for line in (repo / "knowledge/coretax/acquisition/checksums.sha256").read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, rel = line.split("  ", 1)
            sums[rel.strip()] = h.strip()

    todo, missing, mismatched, already_ok = [], [], [], []
    for rel, want in sorted(sums.items()):
        src = bundle / rel
        dest = repo / rel
        if dest.is_file() and sha256(dest) == want:
            already_ok.append(rel)
            continue
        if not src.is_file():
            missing.append(rel)
            continue
        if sha256(src) != want:
            mismatched.append(rel)
            continue
        todo.append((src, dest, rel))

    print(f"already verified in repo: {len(already_ok)}")
    print(f"to stage: {len(todo)}  missing from bundle: {len(missing)}  hash mismatches: {len(mismatched)}")
    if missing or mismatched:
        print("ABORT - integrity gate failed, nothing committed. Details:")
        for m in missing[:20]:
            print("  MISSING", m)
        for m in mismatched[:20]:
            print("  MISMATCH", m)
        return 1

    # ROADMAP gate: only apply if repo ROADMAP.md is unchanged from the acquisition base.
    base_hash = None
    rep = repo / "knowledge/coretax/acquisition/acquisition-report.md"
    if rep.is_file():
        for line in rep.read_text(encoding="utf-8").splitlines():
            if line.startswith("Base ROADMAP.md sha256 before update:"):
                base_hash = line.split(":", 1)[1].strip()
                break
    roadmap_upd = bundle / "ROADMAP.updated.md"
    roadmap_repo = repo / "ROADMAP.md"
    staged_total = 0
    if roadmap_upd.is_file() and roadmap_repo.is_file():
        cur = sha256(roadmap_repo)
        if base_hash and cur != base_hash:
            print("SKIP ROADMAP.md - repo copy changed since the update was produced; apply manually.")
        else:
            roadmap_repo.write_bytes(roadmap_upd.read_bytes())
            git(repo, "add", "ROADMAP.md")
            git(repo, "commit", "-m",
                "coretax W1: update ROADMAP with acquisition actuals (2026-12-31)\n\n"
                "Co-Authored-By: Z CLI <noreply@z.ai>")
            print("ROADMAP.md committed")
            staged_total += 1

    batch = []

    def flush():
        if not batch:
            return
        git(repo, "add", *[str(d.relative_to(repo)) for _, d, _ in batch])
        first, last = batch[0][2], batch[-1][2]
        git(repo, "commit", "-m",
            f"coretax W1: archive verified original sources ({len(batch)} files: {first} .. {last})\n\n"
            "Every file SHA-256-verified against knowledge/coretax/acquisition/checksums.sha256\n"
            "before staging. Acquisition evidence: acquisition-report.md, acquisition-manifest.json.\n\n"
            "Co-Authored-By: Z CLI <noreply@z.ai>")
        print(f"committed batch of {len(batch)}")
        batch.clear()

    for src, dest, rel in todo:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dest)
        batch.append((src, dest, rel))
        staged_total += 1
        if len(batch) >= args.batch:
            flush()
    flush()

    print(f"total staged+committed: {staged_total}")
    if args.push:
        git(repo, "push", "origin", "main")
        print("pushed origin main:", git(repo, "log", "-1", "--format=%H %s"))
    else:
        print("next: git push origin main (no force)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
