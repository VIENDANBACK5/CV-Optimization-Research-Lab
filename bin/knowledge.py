#!/usr/bin/env python3
"""Shared paper cache, verified knowledge store, and claim-grounding engine.

Prevents duplicate PDF reading / redundant LLM work across projects, tracks knowledge
freshness, and enforces source grounding before self-generated hypotheses enter proposals.
"""

from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Callable

from _common import (
    CrossPlatformLock,
    atomic_write_json,
    atomic_write_text,
    find_lab_root,
    find_repo_root,
    read_jsonl,
    sha256_file,
    utc_now_iso,
)
from lit_fetch import (
    PaperRecord,
    _norm_title,
    _title_tokens,
    append_bibtex,
    fetch_arxiv,
    fetch_crossref,
    fetch_openalex,
    parse_bibtex_entries,
)
from pdf_extract import _slugify, extract_pdf

VAGUE_SOURCES = {"", "memory", "self", "llm", "guess", "unknown", "none", "n/a", "tbd"}


def _shared_paths(root: Path) -> dict[str, Path]:
    lab = find_lab_root(root)
    shared = lab / "shared"
    return {
        "lab": lab,
        "shared": shared,
        "papers_dir": shared / "papers",
        "cache_dir": shared / "papers" / "cache",
        "papers_index": shared / "papers" / "index.jsonl",
        "shared_bib": shared / "papers" / "references.bib",
        "facts_path": shared / "knowledge" / "facts.jsonl",
        "playbooks_path": lab / "meta" / "playbooks.jsonl",
        "lock_path": shared / ".shared.lock",
    }


def _parse_age_days(iso_ts: str | None) -> int | None:
    if not iso_ts:
        return None
    try:
        dt = _dt.datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=_dt.timezone.utc)
        delta = _dt.datetime.now(_dt.timezone.utc) - dt
        return max(0, int(delta.total_seconds() // 86400))
    except Exception:
        return None


def _build_digest(title: str, extracted_dir: Path, summary: dict[str, Any], user_digest: str) -> str:
    clues = ""
    clues_p = extracted_dir / "clues.md"
    if clues_p.is_file():
        clues_lines = [l for l in clues_p.read_text(encoding="utf-8", errors="replace").splitlines() if l.startswith("- ")]
        clues = "\n".join(clues_lines[:15])

    sec_preview = ""
    sec_p = extracted_dir / "sections.json"
    if sec_p.is_file():
        try:
            secs = json.loads(sec_p.read_text(encoding="utf-8"))
            for k in list(secs.keys())[:2]:
                sec_preview += f"\n### {k}\n{str(secs[k])[:600].strip()}\n"
        except Exception:
            pass

    return (
        f"# Paper Digest: {title}\n\n"
        f"- **Extracted Dir:** `{extracted_dir.as_posix()}`\n"
        f"- **Pages:** {summary.get('pages', '?')} | **Sections:** {', '.join(summary.get('sections', [])[:8])}\n\n"
        f"## Compressed Takeaways\n{user_digest.strip() if user_digest.strip() else sec_preview.strip() or '*(See sections.json / clues.md)*'}\n\n"
        f"## Structural Clues\n{clues or '- None extracted'}\n"
    )


def ingest_paper_pdf(
    root: Path,
    pdf_path: Path,
    *,
    arxiv_id: str = "",
    doi: str = "",
    title: str = "",
    url: str = "",
    year: str = "",
    venue: str = "",
    digest: str = "",
    tags: list[str] | None = None,
    refresh: bool = False,
    append_project_bib: bool = True,
) -> dict[str, Any]:
    """Extract PDF into shared/papers/cache and index it (returning cache hit on duplicates)."""
    pdf_abs = pdf_path if pdf_path.is_absolute() else (root / pdf_path)
    if not pdf_abs.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_abs}")

    paths = _shared_paths(root)
    pdf_sha = sha256_file(pdf_abs)
    clean_title = title.strip() or pdf_abs.stem.replace("_", " ")
    norm_t = _norm_title(clean_title)
    norm_arxiv = arxiv_id.strip().lower()
    norm_doi = re.sub(r"^https?://doi\.org/", "", doi.strip(), flags=re.IGNORECASE).lower()

    with CrossPlatformLock(paths["lock_path"], timeout_sec=15.0):
        existing = read_jsonl(paths["papers_index"])
        if not refresh:
            for rec in existing:
                rec_arxiv = str(rec.get("arxiv_id") or "").strip().lower()
                rec_doi = str(rec.get("doi") or "").strip().lower()
                rec_title = _norm_title(str(rec.get("title") or ""))
                matched = (
                    rec.get("sha256") == pdf_sha
                    or (norm_arxiv and rec_arxiv == norm_arxiv)
                    or (norm_doi and rec_doi == norm_doi)
                    or (norm_t and rec_title == norm_t)
                )
                ext_dir = paths["lab"] / str(rec.get("extracted_dir") or "")
                if matched and ext_dir.is_dir():
                    return {"cached": True, "record": rec}

        slug = _slugify(norm_arxiv or clean_title)[:64]
        cache_dir = paths["cache_dir"] / slug
        summary = extract_pdf(pdf_abs, cache_dir, extract_images=True)
        digest_p = cache_dir / "digest.md"
        atomic_write_text(digest_p, _build_digest(clean_title, cache_dir, summary, digest))

        try:
            ext_rel = cache_dir.relative_to(paths["lab"]).as_posix()
            dig_rel = digest_p.relative_to(paths["lab"]).as_posix()
        except ValueError:
            ext_rel = str(cache_dir)
            dig_rel = str(digest_p)

        record = {
            "paper_id": slug,
            "title": clean_title,
            "arxiv_id": arxiv_id.strip(),
            "doi": norm_doi,
            "url": url.strip() or (f"https://arxiv.org/abs/{arxiv_id.strip()}" if arxiv_id.strip() else ""),
            "year": year.strip(),
            "venue": venue.strip(),
            "sha256": pdf_sha,
            "pages": summary.get("pages", 0),
            "extracted_dir": ext_rel,
            "digest_path": dig_rel,
            "tags": sorted(set(t.strip().lower() for t in (tags or []) if t.strip())),
            "fetched_at": utc_now_iso(),
        }

        updated = [r for r in existing if r.get("paper_id") != slug and r.get("sha256") != pdf_sha]
        updated.append(record)
        paths["papers_index"].parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            paths["papers_index"],
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in updated),
        )

        if arxiv_id or norm_doi or url:
            bib_rec = PaperRecord(
                key=_slugify(f"{slug}_{year or 'paper'}"),
                title=clean_title,
                authors=["Unknown"],
                year=year or "2026",
                venue=venue or ("arXiv" if arxiv_id else "External"),
                url=record["url"],
                arxiv_id=arxiv_id.strip(),
                doi=norm_doi,
            )
            append_bibtex(paths["shared_bib"], [bib_rec])
            if append_project_bib:
                append_bibtex(root / "literature" / "references.bib", [bib_rec])

        return {"cached": False, "record": record}


def add_verified_fact(
    root: Path,
    *,
    claim: str,
    source: str,
    kind: str = "paper",
    tags: list[str] | None = None,
) -> dict[str, Any]:
    """Store a source-grounded fact in shared/knowledge/facts.jsonl."""
    clean_claim = re.sub(r"\s+", " ", claim).strip()
    clean_source = source.strip()
    if len(clean_claim) < 8:
        raise ValueError("claim must describe a concrete technical fact (>= 8 chars).")
    if clean_source.lower() in VAGUE_SOURCES or not (
        clean_source.startswith(("http://", "https://", "arXiv:", "arxiv:", "DOI:", "doi:"))
        or "/" in clean_source
        or "\\" in clean_source
        or "#" in clean_source
        or ":" in clean_source
    ):
        raise ValueError(
            f"Refusing ungrounded source {source!r}: pass a URL, arXiv:ID, DOI:..., or artifact path."
        )

    paths = _shared_paths(root)
    fact_id = hashlib.sha1(_norm_title(clean_claim).encode("utf-8")).hexdigest()[:12]
    rec = {
        "fact_id": fact_id,
        "claim": clean_claim,
        "source": clean_source,
        "kind": kind,
        "status": "verified",
        "tags": sorted(set(t.strip().lower() for t in (tags or []) if t.strip())),
        "project": root.name,
        "updated_at": utc_now_iso(),
    }

    with CrossPlatformLock(paths["lock_path"], timeout_sec=15.0):
        rows = [r for r in read_jsonl(paths["facts_path"]) if r.get("fact_id") != fact_id]
        rows.append(rec)
        paths["facts_path"].parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(
            paths["facts_path"],
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        )
    return rec


def lookup_knowledge(
    root: Path,
    query: str,
    *,
    max_age_days: int = 180,
    limit: int = 8,
) -> dict[str, Any]:
    """Search shared paper index, verified facts, and meta playbooks with freshness flags."""
    paths = _shared_paths(root)
    q_toks = _title_tokens(query)

    def _score(blob: str) -> int:
        if not q_toks:
            return 1
        b_toks = _title_tokens(blob)
        return len(q_toks & b_toks) + sum(1 for t in q_toks if t in blob.lower())

    papers_hits: list[dict[str, Any]] = []
    for rec in read_jsonl(paths["papers_index"]):
        blob = f"{rec.get('title', '')} {rec.get('arxiv_id', '')} {rec.get('venue', '')} {' '.join(rec.get('tags') or [])}"
        sc = _score(blob)
        if sc > 0:
            age = _parse_age_days(rec.get("fetched_at"))
            papers_hits.append({
                "score": sc,
                "age_days": age,
                "fresh": True if age is None else age <= max_age_days,
                **rec,
            })
    papers_hits.sort(key=lambda x: x["score"], reverse=True)

    facts_hits: list[dict[str, Any]] = []
    for rec in read_jsonl(paths["facts_path"]):
        blob = f"{rec.get('claim', '')} {rec.get('source', '')} {' '.join(rec.get('tags') or [])}"
        sc = _score(blob)
        if sc > 0:
            age = _parse_age_days(rec.get("updated_at"))
            facts_hits.append({
                "score": sc,
                "age_days": age,
                "fresh": True if age is None else age <= max_age_days,
                **rec,
            })
    facts_hits.sort(key=lambda x: x["score"], reverse=True)

    playbook_hits: list[dict[str, Any]] = []
    for rec in read_jsonl(paths["playbooks_path"]):
        blob = f"{rec.get('topic', '')} {rec.get('kind', '')} {rec.get('signature', '')} {rec.get('lesson', '')} {rec.get('safeguard', '')}"
        sc = _score(blob)
        if sc > 0:
            playbook_hits.append({"score": sc, **rec})
    playbook_hits.sort(key=lambda x: x["score"], reverse=True)

    return {
        "query": query,
        "max_age_days": max_age_days,
        "papers": papers_hits[:limit],
        "facts": facts_hits[:limit],
        "playbooks": playbook_hits[:limit],
    }


def verify_claim(
    root: Path,
    claim: str,
    *,
    online: bool = False,
    limit: int = 4,
    fetchers: list[Callable[[str, int], list[PaperRecord]]] | None = None,
) -> dict[str, Any]:
    """Check a self-generated claim/hypothesis against local caches & online literature APIs."""
    local_hits = lookup_knowledge(root, claim, limit=limit)
    claim_toks = _title_tokens(claim)

    bib_hits: list[dict[str, Any]] = []
    for e in parse_bibtex_entries(root / "literature" / "references.bib"):
        t_toks = _title_tokens(e.get("title", ""))
        ov = len(claim_toks & t_toks) / max(1, min(len(claim_toks) or 1, len(t_toks) or 1))
        if ov >= 0.35:
            bib_hits.append({"key": e.get("key"), "title": e.get("title"), "year": e.get("year"), "overlap": round(ov, 2)})

    traj_hits: list[dict[str, Any]] = []
    for r in read_jsonl(root / "experiments" / "trajectory.jsonl"):
        h_toks = _title_tokens(f"{r.get('experiment', '')} {r.get('hypothesis', '')}")
        if claim_toks & h_toks:
            traj_hits.append({
                "experiment": r.get("experiment"),
                "decision": r.get("decision"),
                "metric_value": r.get("metric_value"),
                "hypothesis": r.get("hypothesis"),
            })

    online_hits: list[dict[str, Any]] = []
    online_errors: list[str] = []
    if online or fetchers is not None:
        search_fns = fetchers or [fetch_arxiv, fetch_openalex, fetch_crossref]
        q_str = " ".join(sorted(claim_toks)[:8]) or claim[:120]
        seen_t: set[str] = set()
        for fn in search_fns:
            try:
                recs = fn(q_str, limit)
            except Exception as exc:
                online_errors.append(f"{getattr(fn, '__name__', 'fetcher')}: {exc}")
                continue
            for rec in recs:
                nt = _norm_title(rec.title)
                if not nt or nt in seen_t:
                    continue
                seen_t.add(nt)
                p_toks = _title_tokens(f"{rec.title} {rec.abstract[:300]}")
                ov = len(claim_toks & p_toks) / max(1, len(claim_toks))
                online_hits.append({
                    "key": rec.key,
                    "title": rec.title,
                    "year": rec.year,
                    "venue": rec.venue,
                    "url": rec.url,
                    "overlap": round(ov, 2),
                })
        online_hits.sort(key=lambda x: x["overlap"], reverse=True)
        online_hits = online_hits[:limit]

    high_prior = any(h["overlap"] >= 0.55 for h in online_hits + bib_hits)
    has_internal_fact = bool(local_hits["facts"] or local_hits["papers"])
    if high_prior:
        status = "DUPLICATE_OR_PRIOR_ART"
    elif has_internal_fact:
        status = "INTERNAL_MATCH"
    else:
        status = "NEEDS_WEB_OR_BRAIN_REVIEW"

    slug = _slugify(claim[:48])
    report_rel = f".locks/claim_check_{slug}.md"
    lines = [
        f"# Claim Grounding Report (`{status}`)",
        "",
        f"- **Claim / Idea:** {claim}",
        f"- **Checked At:** `{utc_now_iso()}`",
        "",
        "## Internal Cache Hits",
        f"- Shared papers: {len(local_hits['papers'])} | Verified facts: {len(local_hits['facts'])} | Playbooks: {len(local_hits['playbooks'])} | Project BibTeX: {len(bib_hits)} | Past Runs: {len(traj_hits)}",
    ]
    for p in local_hits["papers"][:3]:
        lines.append(f"  - [PAPER fresh={p['fresh']}] {p['title']} (`{p.get('digest_path')}`)")
    for f in local_hits["facts"][:3]:
        lines.append(f"  - [FACT fresh={f['fresh']}] {f['claim']} — `{f['source']}`")
    if online_hits:
        lines.extend(["", "## Online Academic Hits"])
        for o in online_hits:
            lines.append(f"  - [overlap={o['overlap']}] {o['title']} ({o['year']}) — {o['url']}")
    if online_errors:
        lines.extend(["", f"## Online Warnings\n- {'; '.join(online_errors)}"])
    lines.extend([
        "",
        "## Next Verification Step (Tri-Brain)",
        "1. Antigravity: tra Google/OpenReview nếu chưa đủ bằng chứng và nạp PDF vào `knowledge.py ingest-pdf`.",
        "2. Claude/Codex: đối chiếu bằng chứng trên trước khi đưa giả thuyết vào `method/proposal.md`.",
    ])
    atomic_write_text(root / report_rel, "\n".join(lines) + "\n")

    return {
        "status": status,
        "claim": claim,
        "report_path": report_rel,
        "local": local_hits,
        "bib_matches": bib_hits,
        "past_experiments": traj_hits[:5],
        "online_matches": online_hits,
        "online_errors": online_errors,
    }


def check_doc_grounding(doc_path: Path) -> dict[str, Any]:
    """Scan Markdown notes/proposals for unverified hypotheses or unsourced metric claims."""
    if not doc_path.is_file():
        raise FileNotFoundError(f"Markdown file not found: {doc_path}")

    source_re = re.compile(r"\[(?:SOURCE|VERIFIED[^\]]*):|\\cite|arxiv:|doi:|https?://|\[exp:", re.IGNORECASE)
    self_tag_re = re.compile(r"\[(?:SELF-GENERATED|HYPOTHESIS|UNVERIFIED)\]", re.IGNORECASE)
    numeric_claim_re = re.compile(r"(?:\b(?:SOTA|outperform|baseline|mAP|IoU|PSNR|SSIM|Acc|F1)\b.*\d|\d+(?:\.\d+)?%)", re.IGNORECASE)

    flagged: list[dict[str, Any]] = []
    for lineno, raw in enumerate(doc_path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
        s = raw.strip()
        if not s or s.startswith(("#", ">", "<!--")) or "---" in s:
            continue
        has_src = bool(source_re.search(s))
        if self_tag_re.search(s) and not has_src:
            flagged.append({"line": lineno, "reason": "self_generated_unverified", "text": s[:140]})
        elif numeric_claim_re.search(s) and not has_src and not s.startswith("| Method"):
            flagged.append({"line": lineno, "reason": "metric_or_sota_without_source", "text": s[:140]})

    return {"file": str(doc_path), "passed": len(flagged) == 0, "flagged_count": len(flagged), "flagged": flagged}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Shared paper cache, verified knowledge store, and claim checker.")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ing = sub.add_parser("ingest-pdf", help="Extract PDF into shared/papers/cache with dedup check")
    p_ing.add_argument("pdf", type=Path)
    p_ing.add_argument("--arxiv-id", default="")
    p_ing.add_argument("--doi", default="")
    p_ing.add_argument("--title", default="")
    p_ing.add_argument("--url", default="")
    p_ing.add_argument("--year", default="")
    p_ing.add_argument("--venue", default="")
    p_ing.add_argument("--digest", default="")
    p_ing.add_argument("--tags", default="")
    p_ing.add_argument("--refresh", action="store_true")

    p_fact = sub.add_parser("add-fact", help="Save a verified fact (source required)")
    p_fact.add_argument("--claim", required=True)
    p_fact.add_argument("--source", required=True)
    p_fact.add_argument("--kind", default="paper", choices=["paper", "web", "experiment", "proof"])
    p_fact.add_argument("--tags", default="")

    p_look = sub.add_parser("lookup", help="Search shared papers, verified facts, and playbooks")
    p_look.add_argument("query", nargs="?", default="")
    p_look.add_argument("--max-age-days", type=int, default=180)
    p_look.add_argument("--limit", type=int, default=8)

    p_ver = sub.add_parser("verify-claim", help="Check a self-generated idea/claim against cache & APIs")
    p_ver.add_argument("claim")
    p_ver.add_argument("--online", action="store_true")
    p_ver.add_argument("--limit", type=int, default=4)

    p_chk = sub.add_parser("check-doc", help="Flag unverified self-generated / unsourced metric claims in Markdown")
    p_chk.add_argument("doc", type=Path)

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "ingest-pdf":
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]
        res = ingest_paper_pdf(
            root,
            args.pdf,
            arxiv_id=args.arxiv_id,
            doi=args.doi,
            title=args.title,
            url=args.url,
            year=args.year,
            venue=args.venue,
            digest=args.digest,
            tags=tags,
            refresh=args.refresh,
        )
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "add-fact":
        tags = [t.strip() for t in args.tags.split(",") if t.strip()]
        try:
            rec = add_verified_fact(root, claim=args.claim, source=args.source, kind=args.kind, tags=tags)
        except Exception as exc:
            print(f"knowledge error: {exc}", file=sys.stderr)
            return 1
        print(json.dumps(rec, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "lookup":
        res = lookup_knowledge(root, args.query, max_age_days=args.max_age_days, limit=args.limit)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "verify-claim":
        res = verify_claim(root, args.claim, online=args.online, limit=args.limit)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "check-doc":
        doc_p = args.doc if args.doc.is_absolute() else (root / args.doc)
        res = check_doc_grounding(doc_p)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return 0 if res["passed"] else 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
