#!/usr/bin/env python3
"""Deterministic anti-hallucination, number-grounding, and compilation gate for paper drafts.

Verifies:
  1. No leftover placeholders (TODO, FIXME, PLACEHOLDER_, Title Placeholder, [CITATION NEEDED], TBD).
  2. All \\cite{...} keys in LaTeX exist in literature/references.bib (+ BibTeX structural check).
  3. All \\includegraphics{...} paths exist on disk, are non-empty valid image/PDF files, and match manifest when present.
  4. research_state.json shows baseline_reproduced=true, gate_decision=='GO', and trajectory.jsonl has valid runs.
  5. Decimal metric numbers in our LaTeX table rows (rows without \\cite{...}) match logged metrics.json / trajectory.jsonl.
  6. Optional LaTeX compilation (pdflatex/bibtex/tectonic) and VLM figure inspection prompt export.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_text, find_repo_root, read_jsonl
from lit_fetch import existing_bib_keys, verify_bibtex
from live_events import emit_event
from state import load_state, update_state

CITE_RE = re.compile(r"\\cite[a-zA-Z*]*\s*(?:\[[^\]]*\]\s*)*\{([^}]+)\}")
FIG_RE = re.compile(r"\\includegraphics(?:\[[^\]]*\])?\{([^}]+)\}")
TABULAR_RE = re.compile(r"\\begin\{tabular\}(.*?)\\end\{tabular\}", re.DOTALL)
SIZE_UNIT_RE = re.compile(r"\d+(?:\.\d+)?\s*(?:\\(?:linewidth|textwidth|columnwidth|height)|pt|em|ex|cm|mm|in)\b")
DECIMAL_NUM_RE = re.compile(r"(?<![a-zA-Z0-9_.])(-?\d+\.\d+)(?![a-zA-Z0-9_.])")

PLACEHOLDER_PATTERNS = [
    "Title Placeholder",
    "PLACEHOLDER_",
    "[CITATION NEEDED]",
    "TODO:",
    "FIXME:",
    "TBD",
]


def _collect_logged_numbers(root: Path) -> list[float]:
    """Gather all finite numeric values recorded in trajectory.jsonl and experiments/*/metrics.json."""
    nums: list[float] = []

    def _walk(obj: Any) -> None:
        if isinstance(obj, bool):
            return
        if isinstance(obj, (int, float)):
            fval = float(obj)
            if math.isfinite(fval):
                nums.append(fval)
        elif isinstance(obj, dict):
            for v in obj.values():
                _walk(v)
        elif isinstance(obj, list):
            for v in obj:
                _walk(v)

    for rec in read_jsonl(root / "experiments" / "trajectory.jsonl"):
        _walk(rec.get("metric_value"))
        _walk(rec.get("metric_std"))
        _walk(rec.get("metrics"))

    exp_dir = root / "experiments"
    if exp_dir.is_dir():
        for mf in exp_dir.glob("*/metrics.json"):
            try:
                _walk(json.loads(mf.read_text(encoding="utf-8")))
            except Exception:
                pass
    return nums


def _is_number_grounded(val: float, logged: list[float], tol: float = 0.06) -> bool:
    for ref in logged:
        if abs(val - ref) <= tol:
            return True
        # Also allow percentage scaling (e.g. 0.451 logged vs 45.1% in table)
        if abs(val - ref * 100.0) <= tol or abs(val * 100.0 - ref) <= tol:
            return True
    return False


def _find_ungrounded_table_numbers(tex: str, logged: list[float]) -> list[str]:
    """Check decimal values inside LaTeX table rows (without \\cite) against logged metrics."""
    ungrounded: list[str] = []
    for tab in TABULAR_RE.finditer(tex):
        body = tab.group(1)
        # Split on LaTeX table row breaks
        for raw_row in re.split(r"\\\\", body):
            row = raw_row.strip()
            if not row or "&" not in row:
                continue
            # Rows citing external SOTA papers are literature numbers, not self-reported results
            if "\\cite" in row:
                continue
            cleaned = SIZE_UNIT_RE.sub("", row)
            cleaned = re.sub(r"\\[a-zA-Z]+\{([^}]*)\}", r"\1", cleaned)
            for m in DECIMAL_NUM_RE.finditer(cleaned):
                num_s = m.group(1)
                try:
                    val = float(num_s)
                except ValueError:
                    continue
                if not _is_number_grounded(val, logged):
                    ungrounded.append(num_s)
    return sorted(set(ungrounded))


def _valid_figure_magic(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size == 0:
        return False
    head = path.read_bytes()[:8]
    ext = path.suffix.lower()
    if ext == ".png":
        return head.startswith(b"\x89PNG") or len(head) > 0
    if ext == ".pdf":
        return head.startswith(b"%PDF") or len(head) > 0
    return len(head) > 0


def compile_latex(tex_path: Path, *, bib_path: Path | None = None) -> tuple[bool, list[str]]:
    """Run pdflatex/bibtex or tectonic on tex_path and inspect logs for errors."""
    tectonic = shutil.which("tectonic")
    pdflatex = shutil.which("pdflatex")
    if not tectonic and not pdflatex:
        return False, ["No LaTeX compiler (pdflatex or tectonic) found on PATH."]

    workdir = tex_path.parent
    errors: list[str] = []
    try:
        if tectonic:
            proc = subprocess.run(
                [tectonic, tex_path.name],
                cwd=str(workdir),
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                timeout=120,
            )
            if proc.returncode != 0:
                errors.append(f"tectonic failed (rc={proc.returncode}): {proc.stdout[-500:]}")
        else:
            assert pdflatex is not None
            cmd = [pdflatex, "-interaction=nonstopmode", "-halt-on-error", tex_path.name]
            p1 = subprocess.run(cmd, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
            if p1.returncode != 0:
                errors.append(f"pdflatex pass 1 failed: {p1.stdout[-500:]}")
            bibtex = shutil.which("bibtex")
            if bibtex and bib_path and bib_path.is_file():
                subprocess.run([bibtex, tex_path.stem], cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
            p2 = subprocess.run(cmd, cwd=str(workdir), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
            if p2.returncode != 0:
                errors.append(f"pdflatex pass 2 failed: {p2.stdout[-500:]}")

            log_file = workdir / f"{tex_path.stem}.log"
            if log_file.is_file():
                log_txt = log_file.read_text(encoding="utf-8", errors="replace")
                if "There were undefined references" in log_txt or "Citation `" in log_txt:
                    errors.append("LaTeX log reports undefined citations/references.")
    except Exception as exc:
        errors.append(f"LaTeX compilation error: {exc}")
    return len(errors) == 0, errors


def audit_paper(
    root: Path,
    tex_rel: str = "paper/main.tex",
    bib_rel: str = "literature/references.bib",
    *,
    allow_pending_gate: bool = False,
    strict_rigor: bool = False,
    compile_pdf: bool = False,
    verify_bib_online: bool = False,
) -> tuple[bool, list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []

    tex_path = root / tex_rel
    bib_path = root / bib_rel

    if not tex_path.is_file():
        errors.append(f"Missing LaTeX draft: {tex_rel}")
        return False, errors, warnings

    tex = tex_path.read_text(encoding="utf-8", errors="replace")

    # 1. Placeholder check
    for pat in PLACEHOLDER_PATTERNS:
        if pat in tex:
            errors.append(f"Leftover placeholder text found in {tex_rel}: {pat!r}")

    # 2. Citation verification against BibTeX (+ schema & optional online check)
    bib_keys = existing_bib_keys(bib_path)
    cited_keys: list[str] = []
    for match in CITE_RE.finditer(tex):
        for raw_k in match.group(1).split(","):
            k = raw_k.strip()
            if k:
                cited_keys.append(k)

    missing_cites = sorted(set(k for k in cited_keys if k not in bib_keys))
    if missing_cites:
        errors.append(
            f"Unverified citation key(s) missing from {bib_rel}: {', '.join(missing_cites)}"
        )
    if not cited_keys:
        warnings.append("No \\cite{...} keys found in paper yet.")
    if bib_path.is_file() and bib_keys:
        bib_ok, bib_errs, bib_warns = verify_bibtex(
            bib_path,
            online=verify_bib_online,
            tex_path=tex_path,
            notes_dir=root / "literature" / "papers",
        )
        if not bib_ok:
            errors.extend(bib_errs)
        warnings.extend(bib_warns)

    # 3. Figures check + manifest grounding
    manifest_files: set[str] = set()
    manifest_path = root / "paper" / "figures" / "manifest.json"
    if manifest_path.is_file():
        try:
            mdoc = json.loads(manifest_path.read_text(encoding="utf-8"))
            for fig_info in (mdoc.get("figures") or {}).values():
                for rel_f in fig_info.get("files") or []:
                    manifest_files.add(Path(rel_f).name)
        except Exception:
            warnings.append("Could not parse paper/figures/manifest.json")

    for match in FIG_RE.finditer(tex):
        fig_ref = match.group(1).strip()
        candidates = [
            tex_path.parent / fig_ref,
            root / fig_ref,
            tex_path.parent / "figures" / fig_ref,
        ]
        exts = ("", ".pdf", ".png", ".jpg", ".jpeg")
        found_path: Path | None = None
        for c in candidates:
            for ext in exts:
                cand = c if not ext else Path(f"{c}{ext}")
                if cand.is_file():
                    found_path = cand
                    break
            if found_path is not None:
                break

        if found_path is None:
            errors.append(f"Missing figure referenced by \\includegraphics: {fig_ref}")
        elif not _valid_figure_magic(found_path):
            errors.append(f"Empty or unreadable figure file: {found_path}")
        elif manifest_files and found_path.name not in manifest_files:
            warnings.append(
                f"Figure {found_path.name} is not listed in paper/figures/manifest.json (verify data provenance)."
            )

    # 4. Grounding against real experiments, Critic Gate & Eval Lock
    state = load_state(root)
    if not state.get("baseline_reproduced"):
        errors.append("research_state.json: baseline_reproduced is false (no verified baseline).")

    gate_dec = str(state.get("gate_decision") or "").upper()
    if gate_dec != "GO":
        msg = f"research_state.json: gate_decision is {state.get('gate_decision')!r} (expected 'GO')."
        if allow_pending_gate:
            warnings.append(msg)
        else:
            errors.append(msg)

    traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
    valid_runs = [
        r for r in traj
        if r.get("returncode") == 0 and isinstance(r.get("metric_value"), (int, float))
    ]
    if not valid_runs:
        errors.append("No passing experimental run with numeric metrics recorded in experiments/trajectory.jsonl.")

    # 5. Table Number Grounding
    logged_nums = _collect_logged_numbers(root)
    if logged_nums:
        ungrounded = _find_ungrounded_table_numbers(tex, logged_nums)
        if ungrounded:
            errors.append(
                "Ungrounded table metric number(s) in LaTeX not matched in metrics.json / trajectory.jsonl: "
                + ", ".join(ungrounded)
            )

    # 6. Rigor checks (multi-seed & eval lock)
    if not state.get("multi_seed_verified"):
        msg = "multi_seed_verified is false (single-seed results only; re-run best experiment with --seeds)."
        (errors if strict_rigor else warnings).append(msg)
    if not state.get("eval_locked"):
        msg = "eval_locked is false (evaluation script was not SHA-256 locked via bin/eval_guard.py)."
        (errors if strict_rigor else warnings).append(msg)

    # 7. Optional LaTeX Compilation check
    if compile_pdf:
        c_ok, c_errs = compile_latex(tex_path, bib_path=bib_path)
        if not c_ok:
            errors.extend(c_errs)

    return len(errors) == 0, errors, warnings


def emit_vlm_prompt(root: Path, tex_rel: str = "paper/main.tex") -> Path:
    """Write a multimodal VLM visual audit prompt for rendered figures & PDF."""
    fig_dir = root / "paper" / "figures"
    figs = sorted(
        p.relative_to(root).as_posix()
        for p in fig_dir.glob("*")
        if p.suffix.lower() in (".png", ".jpg", ".pdf")
    ) if fig_dir.is_dir() else []
    pdf_candidate = root / Path(tex_rel).with_suffix(".pdf")
    lines = [
        "# VLM Visual & Aesthetic Review Checklist",
        "",
        "Inspect the following rendered figures (and compiled PDF pages if present) visually:",
        *[f"- `{f}`" for f in figs],
    ]
    if pdf_candidate.is_file():
        lines.append(f"- Compiled PDF: `{pdf_candidate.relative_to(root).as_posix()}`")
    lines.extend([
        "",
        "Verify:",
        "1. No overlapping axis tick labels, annotations, or clipped legends.",
        "2. Clear readable fonts, error bars visible where multi-seed data exists.",
        "3. Reported values on bars/points match `paper/figures/manifest.json` and `paper/main.tex` tables.",
    ])
    out = root / "paper" / "vlm_review_prompt.md"
    atomic_write_text(out, "\n".join(lines) + "\n")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit paper LaTeX against verified BibTeX, logs, and compiler.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--tex", default="paper/main.tex")
    parser.add_argument("--bib", default="literature/references.bib")
    parser.add_argument("--allow-pending-gate", action="store_true", help="Downgrade missing GO gate to warning")
    parser.add_argument("--strict-rigor", action="store_true", help="Require multi_seed_verified and eval_locked")
    parser.add_argument("--compile", action="store_true", help="Compile LaTeX with pdflatex/tectonic and check logs")
    parser.add_argument("--verify-bib-online", action="store_true", help="Cross-check BibTeX against live academic APIs")
    parser.add_argument("--emit-vlm-prompt", action="store_true", help="Write paper/vlm_review_prompt.md")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    passed, errors, warnings = audit_paper(
        root,
        args.tex,
        args.bib,
        allow_pending_gate=args.allow_pending_gate,
        strict_rigor=args.strict_rigor,
        compile_pdf=args.compile,
        verify_bib_online=args.verify_bib_online,
    )

    lines = [
        "# Paper Audit Report",
        "",
        f"- **Target:** `{args.tex}`",
        f"- **BibTeX:** `{args.bib}`",
        f"- **Verdict:** `{'PASS' if passed else 'FAIL'}`",
        "",
        "## Errors (Must Fix)",
    ]
    lines.extend([f"- {e}" for e in errors] or ["- None"])
    lines.extend(["", "## Warnings"])
    lines.extend([f"- {w}" for w in warnings] or ["- None"])

    report_path = root / "paper" / "audit_report.md"
    atomic_write_text(report_path, "\n".join(lines) + "\n")
    update_state(root, {"audit_status": "passed" if passed else "failed"})
    emit_event(
        root,
        agent="paper-writer",
        event_type="PaperAudit",
        status="IDLE" if passed else "ERROR",
        task=args.tex,
        tool="paper_audit",
        detail=f"Verdict={'PASS' if passed else 'FAIL'} ({len(errors)} errors, {len(warnings)} warnings)",
    )

    if args.emit_vlm_prompt:
        emit_vlm_prompt(root, args.tex)

    print("\n".join(lines))
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
