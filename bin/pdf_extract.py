#!/usr/bin/env python3
"""Extract structured sections, captions, clues, and figures from seed paper PDFs.

Uses PyMuPDF (`import pymupdf`) when installed; prints an actionable install hint
if missing so core harness scripts remain dependency-free.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, atomic_write_text, find_repo_root

SECTION_RE = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s+)?"
    r"(Abstract|Introduction|Related Work|Background|Preliminaries|"
    r"Method|Methodology|Approach|Proposed Method|Formulation|"
    r"Experiments?|Experimental Setup|Results|Ablation(?: Study)?|"
    r"Discussion|Limitations|Conclusion(?:s)?|References)\b.*$",
    re.IGNORECASE,
)
CLUE_RE = re.compile(
    r"^(?:Table|Figure|Fig\.|Algorithm|Theorem|Lemma|Proposition|Assumption)\s+\d+",
    re.IGNORECASE,
)


def _slugify(name: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", name).strip("_").lower()
    return slug or "paper"


def extract_pdf(
    pdf_path: Path,
    out_dir: Path,
    *,
    render_pages: bool = False,
    extract_images: bool = True,
) -> dict[str, Any]:
    """Parse a PDF into full_text.md, sections.json, clues.md, and optional figures."""
    try:
        import pymupdf  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "PyMuPDF is required for PDF extraction. Install optional CV deps: pip install pymupdf"
        ) from exc

    if not pdf_path.is_file():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")

    out_dir.mkdir(parents=True, exist_ok=True)
    fig_dir = out_dir / "figures"
    if extract_images or render_pages:
        fig_dir.mkdir(parents=True, exist_ok=True)

    doc = pymupdf.open(str(pdf_path))
    page_texts: list[str] = []
    sections: dict[str, list[str]] = {"Preamble": []}
    current_sec = "Preamble"
    clues: list[str] = []
    extracted_imgs = 0
    rendered_pages = 0
    seen_xrefs: set[int] = set()

    try:
        for pno in range(len(doc)):
            page = doc[pno]
            text = page.get_text("text", sort=True)
            page_texts.append(f"## Page {pno + 1}\n\n{text.strip()}\n")

            for raw_line in text.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                if len(line) < 80 and SECTION_RE.match(line):
                    current_sec = line
                    sections.setdefault(current_sec, [])
                    continue
                sections[current_sec].append(line)
                if CLUE_RE.match(line):
                    clues.append(f"- [p.{pno + 1}] {line}")

            if extract_images:
                for img_idx, img in enumerate(page.get_images(full=True)):
                    xref = img[0]
                    if xref in seen_xrefs:
                        continue
                    seen_xrefs.add(xref)
                    try:
                        info = doc.extract_image(xref)
                    except Exception:
                        continue
                    if not info or info.get("width", 0) < 80 or info.get("height", 0) < 80:
                        continue
                    ext = info.get("ext", "png")
                    img_path = fig_dir / f"p{pno + 1}_img{img_idx + 1}.{ext}"
                    img_path.write_bytes(info["image"])
                    extracted_imgs += 1

            if render_pages:
                pix = page.get_pixmap(dpi=150)
                pix.save(str(fig_dir / f"page_{pno + 1}.png"))
                rendered_pages += 1
    finally:
        page_count = len(doc)
        doc.close()

    atomic_write_text(out_dir / "full_text.md", f"# Extracted: {pdf_path.name}\n\n" + "\n".join(page_texts))
    sec_joined = {k: "\n".join(v) for k, v in sections.items() if v}
    atomic_write_json(out_dir / "sections.json", sec_joined)
    atomic_write_text(
        out_dir / "clues.md",
        f"# Structural Clues: {pdf_path.name}\n\n" + ("\n".join(clues) if clues else "- None detected") + "\n",
    )

    summary = {
        "pdf": str(pdf_path),
        "out_dir": str(out_dir),
        "pages": page_count,
        "sections": list(sec_joined.keys()),
        "clues_count": len(clues),
        "extracted_images": extracted_imgs,
        "rendered_pages": rendered_pages,
    }
    atomic_write_json(out_dir / "metadata.json", summary)
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Extract structured Markdown, sections, and figures from a PDF.")
    parser.add_argument("pdf", type=Path, help="Path to paper PDF")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--render-pages", action="store_true", help="Render PDF pages to PNG for visual review")
    parser.add_argument("--no-images", action="store_true", help="Skip extracting embedded images")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    pdf_path = args.pdf if args.pdf.is_absolute() else (root / args.pdf)
    out_dir = args.out_dir or (root / "literature" / "extracted" / _slugify(pdf_path.stem))
    if not out_dir.is_absolute():
        out_dir = root / out_dir

    try:
        summary = extract_pdf(
            pdf_path,
            out_dir,
            render_pages=args.render_pages,
            extract_images=not args.no_images,
        )
    except Exception as exc:
        print(f"pdf_extract error: {exc}", file=sys.stderr)
        return 1

    print(
        f"pdf_extract: {summary['pages']} page(s), {len(summary['sections'])} section(s), "
        f"{summary['extracted_images']} image(s) -> {out_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
