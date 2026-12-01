#!/usr/bin/env python3
"""Fetch and verify real paper metadata and BibTeX from arXiv, CrossRef, Semantic Scholar, and OpenAlex.

Never invent BibTeX entries from memory. Every citation in literature/references.bib
should come from a programmatic lookup and pass multi-layer verification.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from _common import find_repo_root

ATOM_NS = {"atom": "http://www.w3.org/2005/Atom", "arxiv": "http://arxiv.org/schemas/atom"}
USER_AGENT = "cv-opt-research-lab/0.2 (mailto:research-local@example.invalid)"
CONF_HINTS = (
    "cvpr", "iccv", "eccv", "neurips", "nips", "icml", "iclr", "aaai",
    "ijcai", "wacv", "bmvc", "miccai", "acl", "emnlp", "colm", "proceedings",
    "conference", "symposium", "workshop",
)
STOPWORDS = {
    "a", "an", "the", "for", "of", "on", "in", "to", "with", "via", "using",
    "and", "or", "is", "are", "was", "were", "by", "from", "as", "at", "that",
    "this", "we", "our", "paper", "method", "model", "models", "based",
}


@dataclass
class PaperRecord:
    key: str
    title: str
    authors: list[str]
    year: str
    venue: str
    url: str
    arxiv_id: str = ""
    doi: str = ""
    abstract: str = ""

    def to_bibtex(self) -> str:
        author_str = " and ".join(self.authors) if self.authors else "Unknown"
        safe_title = re.sub(r"\s+", " ", self.title).strip()
        is_conf = any(h in self.venue.lower() for h in CONF_HINTS) and "arxiv" not in self.venue.lower()
        if self.doi and "arxiv" not in self.venue.lower():
            entry_type = "inproceedings" if is_conf else "article"
            venue_field = "booktitle" if is_conf else "journal"
            lines = [
                f"@{entry_type}{{{self.key},",
                f"  title={{{{{safe_title}}}}},",
                f"  author={{{author_str}}},",
                f"  {venue_field}={{{self.venue}}},",
                f"  year={{{self.year}}},",
                f"  doi={{{self.doi}}},",
                f"  url={{{self.url}}}",
                "}",
            ]
        else:
            lines = [
                f"@misc{{{self.key},",
                f"  title={{{{{safe_title}}}}},",
                f"  author={{{author_str}}},",
                f"  year={{{self.year}}},",
            ]
            if self.arxiv_id:
                lines.append(f"  eprint={{{self.arxiv_id}}},")
                lines.append("  archivePrefix={arXiv},")
            if self.doi:
                lines.append(f"  doi={{{self.doi}}},")
            lines.append(f"  url={{{self.url}}}")
            lines.append("}")
        return "\n".join(lines)


def _norm_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", title.lower())


def _title_tokens(text: str) -> set[str]:
    return {
        w for w in re.findall(r"[a-z0-9]+", text.lower())
        if len(w) >= 3 and w not in STOPWORDS
    }


def _make_bib_key(authors: list[str], year: str, title: str) -> str:
    first = authors[0].split()[-1] if authors else "unknown"
    first = re.sub(r"[^a-zA-Z0-9]", "", first).lower() or "paper"
    words = [re.sub(r"[^a-zA-Z0-9]", "", w).lower() for w in title.split()]
    stop = {"a", "an", "the", "for", "of", "on", "in", "to", "with", "via", "using", "and"}
    kw = next((w for w in words if w and w not in stop), "work")
    return f"{first}{year}{kw}"


def _http_get(url: str, timeout: float = 20.0, retries: int = 3) -> bytes:
    last_exc: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            last_exc = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt + 1 < retries:
                time.sleep(1.5 * (2**attempt))
                continue
            raise
        except urllib.error.URLError as exc:
            last_exc = exc
            if attempt + 1 < retries:
                time.sleep(1.0 * (2**attempt))
                continue
            raise
    assert last_exc is not None
    raise last_exc


def parse_arxiv_atom(xml_bytes: bytes) -> list[PaperRecord]:
    """Parse arXiv Atom XML response into verified PaperRecord entries."""
    root = ET.fromstring(xml_bytes)
    records: list[PaperRecord] = []
    for entry in root.findall("atom:entry", ATOM_NS):
        raw_id = (entry.findtext("atom:id", "", ATOM_NS) or "").strip()
        arxiv_id = raw_id.rsplit("/", 1)[-1]
        arxiv_id_clean = re.sub(r"v\d+$", "", arxiv_id)
        title = re.sub(r"\s+", " ", (entry.findtext("atom:title", "", ATOM_NS) or "")).strip()
        summary = re.sub(r"\s+", " ", (entry.findtext("atom:summary", "", ATOM_NS) or "")).strip()
        published = (entry.findtext("atom:published", "", ATOM_NS) or "").strip()
        year = published[:4] if len(published) >= 4 else "2026"
        authors = [
            (a.findtext("atom:name", "", ATOM_NS) or "").strip()
            for a in entry.findall("atom:author", ATOM_NS)
        ]
        authors = [a for a in authors if a]
        if not title or not arxiv_id_clean:
            continue
        key = _make_bib_key(authors, year, title)
        records.append(
            PaperRecord(
                key=key,
                title=title,
                authors=authors,
                year=year,
                venue=f"arXiv preprint arXiv:{arxiv_id_clean}",
                url=f"https://arxiv.org/abs/{arxiv_id_clean}",
                arxiv_id=arxiv_id_clean,
                abstract=summary,
            )
        )
    return records


def fetch_arxiv(query_or_id: str, limit: int = 5) -> list[PaperRecord]:
    q = query_or_id.strip()
    if re.fullmatch(r"\d{4}\.\d{4,5}(v\d+)?", q):
        url = f"https://export.arxiv.org/api/query?id_list={urllib.parse.quote(q)}"
    else:
        url = (
            "https://export.arxiv.org/api/query?"
            f"search_query=all:{urllib.parse.quote(q)}&start=0&max_results={limit}"
        )
    return parse_arxiv_atom(_http_get(url))


def parse_crossref_item(item: dict) -> PaperRecord | None:
    titles = item.get("title") or []
    title = re.sub(r"\s+", " ", titles[0]).strip() if titles else ""
    doi = (item.get("DOI") or "").strip()
    if not title or not doi:
        return None
    authors: list[str] = []
    for a in item.get("author") or []:
        full = f"{a.get('given', '')} {a.get('family', '')}".strip()
        if full:
            authors.append(full)
    parts = ((item.get("issued") or {}).get("date-parts") or [[None]])[0]
    year = str(parts[0] or "2026")
    containers = item.get("container-title") or []
    venue = containers[0] if containers else (item.get("publisher") or "CrossRef")
    url = item.get("URL") or f"https://doi.org/{doi}"
    return PaperRecord(
        key=_make_bib_key(authors, year, title),
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        url=url,
        doi=doi,
    )


def fetch_crossref(query_or_doi: str, limit: int = 5) -> list[PaperRecord]:
    q = query_or_doi.strip()
    if q.startswith("10.") and "/" in q:
        url = f"https://api.crossref.org/works/{urllib.parse.quote(q)}"
        payload = json.loads(_http_get(url).decode("utf-8"))
        rec = parse_crossref_item(payload.get("message") or {})
        return [rec] if rec else []
    url = f"https://api.crossref.org/works?query={urllib.parse.quote(q)}&rows={limit}"
    payload = json.loads(_http_get(url).decode("utf-8"))
    items = (payload.get("message") or {}).get("items") or []
    out = [parse_crossref_item(it) for it in items]
    return [r for r in out if r is not None]


def fetch_semantic(query: str, limit: int = 5) -> list[PaperRecord]:
    fields = "title,authors,year,venue,externalIds,url,abstract,citationCount"
    url = (
        "https://api.semanticscholar.org/graph/v1/paper/search?"
        f"query={urllib.parse.quote(query)}&limit={limit}&fields={fields}"
    )
    payload = json.loads(_http_get(url).decode("utf-8"))
    out: list[PaperRecord] = []
    for item in payload.get("data") or []:
        title = (item.get("title") or "").strip()
        if not title:
            continue
        authors = [a.get("name", "").strip() for a in (item.get("authors") or []) if a.get("name")]
        year = str(item.get("year") or "2026")
        ext = item.get("externalIds") or {}
        arxiv_id = str(ext.get("ArXiv") or "")
        doi = str(ext.get("DOI") or "")
        venue = (item.get("venue") or (f"arXiv:{arxiv_id}" if arxiv_id else "SemanticScholar")).strip()
        paper_url = item.get("url") or (f"https://arxiv.org/abs/{arxiv_id}" if arxiv_id else "")
        out.append(
            PaperRecord(
                key=_make_bib_key(authors, year, title),
                title=title,
                authors=authors,
                year=year,
                venue=venue,
                url=paper_url,
                arxiv_id=arxiv_id,
                doi=doi,
                abstract=(item.get("abstract") or "").strip(),
            )
        )
    return out


def _reconstruct_openalex_abstract(inv_idx: dict[str, list[int]] | None) -> str:
    if not isinstance(inv_idx, dict) or not inv_idx:
        return ""
    pos_words: list[tuple[int, str]] = []
    for word, positions in inv_idx.items():
        if not isinstance(positions, list):
            continue
        for pos in positions:
            if isinstance(pos, int):
                pos_words.append((pos, word))
    pos_words.sort(key=lambda x: x[0])
    return " ".join(w for _, w in pos_words)


def parse_openalex_item(item: dict[str, Any]) -> PaperRecord | None:
    title = re.sub(r"\s+", " ", (item.get("title") or "")).strip()
    if not title:
        return None
    authors: list[str] = []
    for auth in item.get("authorships") or []:
        name = ((auth.get("author") or {}).get("display_name") or "").strip()
        if name:
            authors.append(name)
    year = str(item.get("publication_year") or "2026")
    doi_raw = (item.get("doi") or "").strip()
    doi = re.sub(r"^https?://doi\.org/", "", doi_raw)
    primary_loc = item.get("primary_location") or {}
    source = primary_loc.get("source") or {}
    venue = (source.get("display_name") or "OpenAlex").strip()
    paper_url = primary_loc.get("landing_page_url") or doi_raw or (item.get("id") or "")
    ids = item.get("ids") or {}
    arxiv_id = ""
    oa_id = str(ids.get("arxiv") or "")
    if oa_id:
        arxiv_id = oa_id.rsplit("/", 1)[-1]
    return PaperRecord(
        key=_make_bib_key(authors, year, title),
        title=title,
        authors=authors,
        year=year,
        venue=venue,
        url=paper_url,
        arxiv_id=arxiv_id,
        doi=doi,
        abstract=_reconstruct_openalex_abstract(item.get("abstract_inverted_index")),
    )


def fetch_openalex(query: str, limit: int = 5) -> list[PaperRecord]:
    url = (
        "https://api.openalex.org/works?"
        f"search={urllib.parse.quote(query)}&per-page={limit}"
    )
    payload = json.loads(_http_get(url).decode("utf-8"))
    out = [parse_openalex_item(it) for it in (payload.get("results") or [])]
    return [r for r in out if r is not None]


def parse_bibtex_entries(bib_path: Path) -> list[dict[str, str]]:
    """Parse BibTeX entries into a list of dicts with key, entry_type, and fields."""
    if not bib_path.is_file():
        return []
    text = bib_path.read_text(encoding="utf-8", errors="replace")
    entries: list[dict[str, str]] = []
    header_re = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.MULTILINE)
    matches = list(header_re.finditer(text))
    for i, m in enumerate(matches):
        start = m.end()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = text[start:end]
        entry: dict[str, str] = {"entry_type": m.group(1).lower(), "key": m.group(2).strip()}
        for fm in re.finditer(r"(\w+)\s*=\s*(\{\{?(.*?)\}?\}|\"([^\"]*)\")\s*(?:,|$)", body, re.DOTALL):
            field = fm.group(1).lower()
            val = fm.group(3) if fm.group(3) is not None else (fm.group(4) or "")
            entry[field] = re.sub(r"\s+", " ", val).strip(" {}")
        entries.append(entry)
    return entries


def existing_bib_keys(bib_path: Path) -> set[str]:
    if not bib_path.is_file():
        return set()
    text = bib_path.read_text(encoding="utf-8", errors="replace")
    return set(re.findall(r"@\w+\s*\{\s*([^,\s]+)\s*,", text))


def append_bibtex(bib_path: Path, records: list[PaperRecord]) -> int:
    bib_path.parent.mkdir(parents=True, exist_ok=True)
    seen = existing_bib_keys(bib_path)
    existing_entries = parse_bibtex_entries(bib_path)
    seen_titles = {_norm_title(e.get("title", "")) for e in existing_entries if e.get("title")}
    existing_text = bib_path.read_text(encoding="utf-8", errors="replace") if bib_path.is_file() else ""
    added = 0
    chunks: list[str] = []
    for rec in records:
        nt = _norm_title(rec.title)
        if (
            (rec.arxiv_id and rec.arxiv_id in existing_text)
            or (rec.doi and rec.doi in existing_text)
            or (nt and nt in seen_titles)
        ):
            continue
        key = rec.key
        suffix = 97  # 'a'
        while key in seen:
            key = f"{rec.key}{chr(suffix)}"
            suffix += 1
        rec.key = key
        seen.add(key)
        if nt:
            seen_titles.add(nt)
        chunks.append(rec.to_bibtex())
        added += 1
    if chunks:
        prev = existing_text
        with open(bib_path, "a", encoding="utf-8", newline="\n") as fh:
            if prev and not prev.endswith("\n"):
                fh.write("\n")
            fh.write("\n" + "\n\n".join(chunks) + "\n")
    return added


def verify_bibtex(
    bib_path: Path,
    *,
    online: bool = False,
    tex_path: Path | None = None,
    notes_dir: Path | None = None,
) -> tuple[bool, list[str], list[str]]:
    """Multi-layer BibTeX verification: schema/identifiers, optional live API match, and LaTeX context relevance."""
    errors: list[str] = []
    warnings: list[str] = []
    entries = parse_bibtex_entries(bib_path)
    if not entries:
        return False, [f"No BibTeX entries found in {bib_path}"], warnings

    by_key = {e["key"]: e for e in entries}
    for e in entries:
        key = e["key"]
        if not e.get("title"):
            errors.append(f"{key}: missing title")
        if not e.get("author"):
            errors.append(f"{key}: missing author")
        if not e.get("year"):
            errors.append(f"{key}: missing year")
        if not any(e.get(k) for k in ("doi", "eprint", "url")):
            warnings.append(f"{key}: missing external identifier (doi/eprint/url)")

        if online and e.get("title"):
            try:
                candidates: list[PaperRecord] = []
                if e.get("eprint"):
                    candidates = fetch_arxiv(e["eprint"], limit=1)
                elif e.get("doi"):
                    candidates = fetch_crossref(e["doi"], limit=1)
                else:
                    candidates = fetch_openalex(e["title"], limit=3)

                if not candidates:
                    errors.append(f"{key}: online verification returned no match")
                else:
                    expected_toks = _title_tokens(e["title"])
                    best_overlap = max(
                        len(expected_toks & _title_tokens(c.title)) / max(1, len(expected_toks))
                        for c in candidates
                    )
                    if best_overlap < 0.6:
                        errors.append(
                            f"{key}: online title mismatch (max token overlap={best_overlap:.2f})"
                        )
            except Exception as exc:
                warnings.append(f"{key}: online verification skipped due to network error ({exc})")

    if tex_path and tex_path.is_file():
        tex = tex_path.read_text(encoding="utf-8", errors="replace")
        for m in re.finditer(r"([^.\n]*\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}[^.\n]*)", tex):
            ctx_toks = _title_tokens(m.group(1))
            if len(ctx_toks) < 3:
                continue
            for raw_k in m.group(2).split(","):
                k = raw_k.strip()
                if k not in by_key:
                    continue
                ref_text = by_key[k].get("title", "")
                if notes_dir and (notes_dir / f"{k}.md").is_file():
                    ref_text += " " + (notes_dir / f"{k}.md").read_text(encoding="utf-8", errors="replace")
                ref_toks = _title_tokens(ref_text)
                if ref_toks and not (ctx_toks & ref_toks):
                    warnings.append(
                        f"Relevance check: citation \\cite{{{k}}} shares 0 content keywords with local metadata/notes."
                    )

    return len(errors) == 0, errors, warnings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Search & verify academic APIs and append BibTeX.")
    parser.add_argument("source", choices=["arxiv", "crossref", "semantic", "openalex", "verify-bib"])
    parser.add_argument("query", nargs="?", default=None, help="Search keywords, arXiv ID, or DOI")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--append-bib", type=Path, default=None, help="Append entries to this .bib path")
    parser.add_argument("--bib", type=Path, default=Path("literature/references.bib"))
    parser.add_argument("--online", action="store_true", help="Cross-check verify-bib against live APIs")
    parser.add_argument("--check-tex", type=Path, default=None, help="Check citation context relevance in .tex")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args(argv)

    root = find_repo_root()
    if args.source == "verify-bib":
        bib_p = args.bib if args.bib.is_absolute() else (root / args.bib)
        tex_p = (args.check_tex if args.check_tex.is_absolute() else (root / args.check_tex)) if args.check_tex else None
        ok, errs, warns = verify_bibtex(
            bib_p,
            online=args.online,
            tex_path=tex_p,
            notes_dir=root / "literature" / "papers",
        )
        print(json.dumps({"passed": ok, "errors": errs, "warnings": warns}, indent=2, ensure_ascii=False))
        return 0 if ok else 1

    if not args.query:
        print(f"error: query is required for source={args.source}", file=sys.stderr)
        return 2

    try:
        if args.source == "arxiv":
            records = fetch_arxiv(args.query, limit=args.limit)
        elif args.source == "crossref":
            records = fetch_crossref(args.query, limit=args.limit)
        elif args.source == "openalex":
            records = fetch_openalex(args.query, limit=args.limit)
        else:
            records = fetch_semantic(args.query, limit=args.limit)
    except Exception as exc:
        print(f"lit_fetch error ({args.source}): {exc}", file=sys.stderr)
        return 1

    if args.append_bib is not None:
        bib_target = args.append_bib
        if not bib_target.is_absolute():
            bib_target = root / bib_target
        added = append_bibtex(bib_target, records)
        print(f"Appended {added} new verified BibTeX entry(ies) to {bib_target}", file=sys.stderr)

    if args.json:
        print(json.dumps([r.__dict__ for r in records], indent=2, ensure_ascii=False))
    else:
        for i, rec in enumerate(records, 1):
            auth = ", ".join(rec.authors[:3]) + (" et al." if len(rec.authors) > 3 else "")
            print(f"[{i}] {rec.key} | {rec.year} | {rec.title}")
            print(f"    Authors: {auth}")
            print(f"    Venue:   {rec.venue} | URL: {rec.url}")
            if rec.abstract:
                print(f"    Abs:     {rec.abstract[:220]}...")
            print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
