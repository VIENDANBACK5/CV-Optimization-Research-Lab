#!/usr/bin/env python3
"""Per-project isolation manager (projects/<slug>/) with shared knowledge & playbooks."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, atomic_write_text, find_lab_root, resolve_active_project, utc_now_iso
from state import DEFAULT_STATE, load_state


def _slugify(raw: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", raw.strip().lower()).strip("-_")
    if not slug or slug in ("default", "root", "."):
        raise ValueError(f"Invalid project slug: {raw!r}")
    return slug


def ensure_shared_dirs(lab_root: Path) -> Path:
    """Create shared/papers, shared/knowledge, and meta directories cleanly."""
    shared = lab_root / "shared"
    (shared / "papers" / "cache").mkdir(parents=True, exist_ok=True)
    (shared / "knowledge").mkdir(parents=True, exist_ok=True)
    (lab_root / "meta").mkdir(parents=True, exist_ok=True)
    return shared


def init_project(
    lab_root: Path,
    slug: str,
    *,
    topic: str = "",
    seed_paper: str = "",
    target_metric: str = "",
    direction: str = "maximize",
    audit_mode: str = "strict",
    switch: bool = True,
) -> Path:
    """Create an isolated research project under projects/<slug>/."""
    clean_slug = _slugify(slug)
    ensure_shared_dirs(lab_root)
    proj_dir = lab_root / "projects" / clean_slug
    if (proj_dir / "research_state.json").is_file():
        raise FileExistsError(f"Project already exists: {proj_dir}")

    for sub in ("literature", "method", "experiments", "paper/figures", "src", ".locks"):
        (proj_dir / sub).mkdir(parents=True, exist_ok=True)

    st = dict(DEFAULT_STATE)
    st.update({
        "project_name": clean_slug,
        "project_slug": clean_slug,
        "topic": topic,
        "seed_paper": seed_paper,
        "target_metric": target_metric,
        "direction": direction,
        "audit_mode": audit_mode,
        "last_updated": utc_now_iso(),
    })
    atomic_write_json(proj_dir / "research_state.json", st)

    atomic_write_text(
        proj_dir / "findings.md",
        f"# Research Findings: {clean_slug}\n\n"
        "> Isolated project memory. Query shared facts via `python bin/knowledge.py lookup`.\n\n"
        "## 1. Research Question & Scope\n"
        f"- **Topic:** {topic or '*(unset)*'}\n"
        f"- **Seed Paper:** {seed_paper or '*(unset)*'}\n"
        f"- **Target Metric:** {target_metric or '*(unset)*'} ({direction})\n\n"
        "## 2. Verified Knowledge & Baseline Evidence\n"
        "- *(Add only [VERIFIED] facts with URL/arXiv/DOI or local log references)*\n\n"
        "## 3. Lessons & Constraints\n",
    )
    atomic_write_text(
        proj_dir / "research_log.md",
        f"# Research Log: {clean_slug}\n\n"
        "| Timestamp (UTC) | Stage / Loop | Action / Decision | Hypothesis | Outcome / Note |\n"
        "|---|---|---|---|---|\n"
        f"| {utc_now_iso()} | init | Created isolated project | — | audit_mode={audit_mode} |\n",
    )
    atomic_write_text(
        proj_dir / "literature" / "references.bib",
        "% Verified BibTeX entries ONLY (shared cache: shared/papers/references.bib)\n",
    )
    atomic_write_text(proj_dir / "literature" / "survey.md", "# Literature Survey\n\n")
    atomic_write_text(proj_dir / "literature" / "gap_analysis.md", "# Gap Analysis\n\n")
    atomic_write_text(proj_dir / "method" / "proposal.md", "# Method Proposal\n\n")
    atomic_write_text(proj_dir / "method" / "math_proofs.md", "# Mathematical Derivations & Proofs\n\n")
    atomic_write_text(proj_dir / "experiments" / "trajectory.jsonl", "")
    atomic_write_text(proj_dir / "paper" / "main.tex", "% Draft manuscript\n")

    if switch:
        switch_project(lab_root, clean_slug)
    return proj_dir


def switch_project(lab_root: Path, slug: str) -> Path:
    """Switch active project pointer in .locks/active_project.txt ('default' resets to lab root)."""
    clean = slug.strip()
    ptr = lab_root / ".locks" / "active_project.txt"
    ptr.parent.mkdir(parents=True, exist_ok=True)
    if clean in ("default", "root", ""):
        if ptr.is_file():
            ptr.unlink()
        return lab_root

    clean_slug = _slugify(clean)
    proj_dir = lab_root / "projects" / clean_slug
    if not (proj_dir / "research_state.json").is_file():
        raise FileNotFoundError(f"Project not initialized: {proj_dir}")
    atomic_write_text(ptr, clean_slug + "\n")
    return proj_dir


def list_projects(lab_root: Path) -> list[dict[str, Any]]:
    """List root workspace and all isolated projects/<slug> workspaces."""
    active = resolve_active_project(lab_root)
    rows: list[dict[str, Any]] = []
    if (lab_root / "research_state.json").is_file():
        st = load_state(lab_root)
        rows.append({
            "slug": "default",
            "path": str(lab_root),
            "active": active == lab_root,
            "stage": st.get("stage"),
            "audit_mode": st.get("audit_mode", "strict"),
            "topic": st.get("topic") or "",
        })
    proj_root = lab_root / "projects"
    if proj_root.is_dir():
        for d in sorted(p for p in proj_root.iterdir() if p.is_dir() and (p / "research_state.json").is_file()):
            st = load_state(d)
            rows.append({
                "slug": d.name,
                "path": str(d),
                "active": active == d,
                "stage": st.get("stage"),
                "audit_mode": st.get("audit_mode", "strict"),
                "topic": st.get("topic") or "",
            })
    return rows


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage isolated research projects with shared knowledge store.")
    parser.add_argument("--root", type=Path, default=None, help="Override lab root")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Create a new isolated project under projects/<slug>/")
    p_init.add_argument("slug")
    p_init.add_argument("--topic", default="")
    p_init.add_argument("--seed-paper", default="")
    p_init.add_argument("--metric", default="")
    p_init.add_argument("--direction", default="maximize", choices=["maximize", "minimize"])
    p_init.add_argument("--audit", default="strict", choices=["fast", "strict"])
    p_init.add_argument("--no-switch", action="store_true")

    p_sw = sub.add_parser("switch", help="Switch active project (<slug> or 'default')")
    p_sw.add_argument("slug")

    p_ls = sub.add_parser("list", help="List isolated projects and active pointer")
    p_ls.add_argument("--json", action="store_true")

    sub.add_parser("current", help="Print active project workspace path")

    args = parser.parse_args(argv)
    lab_root = (args.root or find_lab_root()).resolve()

    if args.cmd == "init":
        try:
            proj = init_project(
                lab_root,
                args.slug,
                topic=args.topic,
                seed_paper=args.seed_paper,
                target_metric=args.metric,
                direction=args.direction,
                audit_mode=args.audit,
                switch=not args.no_switch,
            )
        except Exception as exc:
            print(f"project error: {exc}", file=sys.stderr)
            return 1
        print(f"project: created {proj} (audit_mode={args.audit}, active={not args.no_switch})")
        return 0

    if args.cmd == "switch":
        try:
            target = switch_project(lab_root, args.slug)
        except Exception as exc:
            print(f"project error: {exc}", file=sys.stderr)
            return 1
        print(f"project: active -> {target}")
        return 0

    if args.cmd == "list":
        rows = list_projects(lab_root)
        if args.json:
            print(json.dumps(rows, indent=2, ensure_ascii=False))
        else:
            for r in rows:
                mark = "*" if r["active"] else " "
                print(f" {mark} {r['slug']:<20} stage={r['stage']} audit={r['audit_mode']} topic={r['topic'] or '(unset)'}")
        return 0

    if args.cmd == "current":
        print(resolve_active_project(lab_root))
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
