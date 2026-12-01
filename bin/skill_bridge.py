#!/usr/bin/env python3
"""Bridge & router to Orchestra-Research/AI-Research-SKILLs, autoresearch, and ARA packs.

Discovers global skill libraries (e.g. ~/.gemini/config/skills, $CV_LAB_SKILLS_DIR,
~/.claude/skills, ~/.codex/skills) alongside workspace skills, routes stage/topic
prompts to exact SKILL.md and references/*.md files, copies conference LaTeX
templates into paper/, and writes a portable catalog index (.agents/skill_catalog.md).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_text, find_repo_root

CORE_RESEARCH_PACK: tuple[str, ...] = (
    "0-autoresearch-skill",
    "brainstorming-research-ideas",
    "creative-thinking-for-research",
    "ml-training-recipes",
    "academic-plotting",
    "ml-paper-writing",
    "rigor-reviewer",
    "research-manager",
    "compiler",
    "clip",
    "segment-anything",
    "flash-attention",
    "pytorch-lightning",
    "pytorch-fsdp2",
    "accelerate",
    "tensorboard",
    "weights-and-biases",
    "mlflow",
    "swanlab",
    "presenting-conference-talks",
)

STAGE_SKILL_MAP: dict[str, list[dict[str, Any]]] = {
    "intake": [
        {"skill": "run-research", "refs": []},
        {"skill": "autoresearch-loop", "refs": []},
        {"skill": "0-autoresearch-skill", "refs": []},
        {"skill": "brainstorming-research-ideas", "refs": []},
    ],
    "lit_review": [
        {"skill": "ml-paper-writing", "refs": ["references/citation-workflow.md"]},
        {"skill": "compiler", "refs": []},
        {"skill": "0-autoresearch-skill", "refs": []},
    ],
    "gap_analysis": [
        {"skill": "research-ideation", "refs": []},
        {"skill": "brainstorming-research-ideas", "refs": []},
        {"skill": "creative-thinking-for-research", "refs": []},
    ],
    "method": [
        {"skill": "research-ideation", "refs": []},
        {"skill": "brainstorming-research-ideas", "refs": []},
        {"skill": "creative-thinking-for-research", "refs": []},
        {"skill": "ml-training-recipes", "refs": ["references/architecture.md", "references/optimizers.md"]},
    ],
    "critic_gate": [
        {"skill": "rigor-reviewer", "refs": ["references/review-dimensions.md"]},
        {"skill": "ml-paper-writing", "refs": ["references/reviewer-guidelines.md"]},
    ],
    "baseline": [
        {"skill": "cv-sanity-check", "refs": []},
        {"skill": "cv-training-recipes", "refs": []},
        {"skill": "ml-training-recipes", "refs": ["references/domain-specific.md", "references/experiment-loop.md"]},
    ],
    "experimenting": [
        {"skill": "autoresearch-loop", "refs": []},
        {"skill": "cv-training-recipes", "refs": []},
        {"skill": "cv-sanity-check", "refs": []},
        {"skill": "ml-training-recipes", "refs": ["references/optimizers.md", "references/domain-specific.md", "references/experiment-loop.md"]},
        {"skill": "0-autoresearch-skill", "refs": ["references/skill-routing.md"]},
    ],
    "paper_writing": [
        {"skill": "paper-writing-and-plotting", "refs": []},
        {"skill": "ml-paper-writing", "refs": ["references/writing-guide.md", "references/checklists.md", "references/reviewer-guidelines.md"]},
        {"skill": "academic-plotting", "refs": ["references/data-visualization.md", "references/style-guide.md", "references/diagram-generation.md"]},
        {"skill": "presenting-conference-talks", "refs": []},
    ],
    "done": [
        {"skill": "research-manager", "refs": ["references/session-protocol.md", "references/provenance-tags.md"]},
        {"skill": "rigor-reviewer", "refs": []},
        {"skill": "autoresearch-loop", "refs": []},
    ],
}


def _parse_frontmatter(text: str) -> dict[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n", text, re.DOTALL)
    if not m:
        return {}
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip()
    return meta


def candidate_skill_roots(root: Path, extra_dirs: list[Path] | None = None) -> list[tuple[str, Path]]:
    """Return ordered (source_label, directory) pairs to search for skills."""
    home = Path.home()
    candidates: list[tuple[str, Path]] = [
        ("workspace-claude", root / ".claude" / "skills"),
        ("workspace-agents", root / ".agents" / "skills"),
    ]
    env_dir = os.environ.get("CV_LAB_SKILLS_DIR", "").strip()
    if env_dir:
        candidates.append(("env", Path(env_dir)))
    if extra_dirs:
        for idx, d in enumerate(extra_dirs):
            candidates.append((f"extra-{idx}", d))
    candidates.extend([
        ("global-gemini", home / ".gemini" / "config" / "skills"),
        ("global-claude", home / ".claude" / "skills"),
        ("global-codex", home / ".codex" / "skills"),
        ("global-agents", home / ".agents" / "skills"),
    ])
    return [(lbl, p) for lbl, p in candidates if p.is_dir()]


def discover_skills(root: Path, extra_dirs: list[Path] | None = None) -> dict[str, dict[str, Any]]:
    """Discover all skills across workspace and global skill roots."""
    catalog: dict[str, dict[str, Any]] = {}
    for source_label, base_dir in candidate_skill_roots(root, extra_dirs=extra_dirs):
        for skill_md in sorted(base_dir.glob("*/SKILL.md")):
            sdir = skill_md.parent
            folder_name = sdir.name
            if folder_name.startswith("."):
                continue
            raw = skill_md.read_text(encoding="utf-8", errors="replace")
            meta = _parse_frontmatter(raw)
            refs = sorted(
                p.relative_to(sdir).as_posix()
                for p in (sdir / "references").glob("*.md")
            ) if (sdir / "references").is_dir() else []
            templates = sorted(
                p.name for p in (sdir / "templates").iterdir()
                if not p.name.startswith(".")
            ) if (sdir / "templates").is_dir() else []

            entry = {
                "id": folder_name,
                "name": meta.get("name") or folder_name,
                "description": meta.get("description") or "",
                "tags": meta.get("tags") or "",
                "source": source_label,
                "dir": str(sdir),
                "skill_md": str(skill_md),
                "references": refs,
                "templates": templates,
            }
            # Prefer workspace skills over global; avoid overwriting same-name entries with lower-priority sources
            if folder_name not in catalog:
                catalog[folder_name] = entry
    return catalog


def search_skills(root: Path, query: str, *, extra_dirs: list[Path] | None = None, limit: int = 10) -> list[dict[str, Any]]:
    catalog = discover_skills(root, extra_dirs=extra_dirs)
    toks = [t for t in re.findall(r"[a-z0-9_-]+", query.lower()) if len(t) >= 2]
    if not toks:
        return list(catalog.values())[:limit]

    scored: list[tuple[int, dict[str, Any]]] = []
    for entry in catalog.values():
        blob = " ".join([
            entry["id"],
            entry["name"],
            entry["description"],
            entry["tags"],
            " ".join(entry["references"]),
        ]).lower()
        score = sum(3 if t in entry["id"].lower() else 1 for t in toks if t in blob)
        if score > 0:
            scored.append((score, entry))
    scored.sort(key=lambda x: (-x[0], x[1]["id"]))
    return [e for _, e in scored[:limit]]


def route_for_stage(
    root: Path,
    stage_or_topic: str,
    *,
    extra_dirs: list[Path] | None = None,
) -> list[dict[str, Any]]:
    """Return ordered skill + reference paths tailored to a pipeline stage or CV/ML topic."""
    catalog = discover_skills(root, extra_dirs=extra_dirs)
    key = stage_or_topic.strip().lower()
    routed: list[dict[str, Any]] = []
    seen_ids: set[str] = set()

    if key in STAGE_SKILL_MAP:
        for spec in STAGE_SKILL_MAP[key]:
            sid = spec["skill"]
            entry = catalog.get(sid)
            if not entry:
                continue
            seen_ids.add(sid)
            sdir = Path(entry["dir"])
            resolved_refs = [
                str(sdir / r) for r in spec.get("refs", [])
                if (sdir / r).is_file()
            ]
            routed.append({
                "id": sid,
                "source": entry["source"],
                "skill_md": entry["skill_md"],
                "recommended_refs": resolved_refs,
                "description": entry["description"],
            })

    # Also append keyword matches when searching a technical topic or stage
    if key not in STAGE_SKILL_MAP or len(routed) < 3:
        for entry in search_skills(root, stage_or_topic, extra_dirs=extra_dirs, limit=6):
            if entry["id"] in seen_ids:
                continue
            seen_ids.add(entry["id"])
            routed.append({
                "id": entry["id"],
                "source": entry["source"],
                "skill_md": entry["skill_md"],
                "recommended_refs": [str(Path(entry["dir"]) / r) for r in entry["references"][:3]],
                "description": entry["description"],
            })
    return routed


def write_catalog_index(root: Path, *, extra_dirs: list[Path] | None = None) -> Path:
    """Write .agents/skill_catalog.md summarizing workspace & discovered Orchestra skills."""
    catalog = discover_skills(root, extra_dirs=extra_dirs)
    local_rows: list[str] = []
    global_rows: list[str] = []
    for sid in sorted(catalog):
        e = catalog[sid]
        refs = ", ".join(e["references"][:4]) if e["references"] else "—"
        desc = (e["description"][:95] + "...") if len(e["description"]) > 95 else e["description"]
        row = f"| `{sid}` | {e['source']} | `{e['skill_md']}` | {refs} | {desc} |"
        if e["source"].startswith("workspace"):
            local_rows.append(row)
        else:
            global_rows.append(row)

    lines = [
        "# Skill Catalog (Workspace + Orchestra-Research Bridge)",
        "",
        "Generated by `python bin/skill_bridge.py catalog --write-index`. Use `python bin/skill_bridge.py route <stage|topic>` or `show <skill>` to load exact instructions on demand.",
        "",
        "## Workspace Skills (Portable across Windows & Ubuntu SSH)",
        "",
        "| Skill | Source | SKILL.md | References | Description |",
        "|---|---|---|---|---|",
        *(local_rows or ["| *(none)* | — | — | — | — |"]),
        "",
        f"## Discovered Global Skills ({len(global_rows)} found)",
        "",
        "| Skill | Source | SKILL.md | References | Description |",
        "|---|---|---|---|---|",
        *(global_rows or ["| *(none detected on this host; workspace skills remain active)* | — | — | — | — |"]),
        "",
    ]
    out = root / ".agents" / "skill_catalog.md"
    atomic_write_text(out, "\n".join(lines))
    return out


def install_conference_template(
    root: Path,
    venue: str,
    *,
    out_rel: str = "paper",
    extra_dirs: list[Path] | None = None,
) -> dict[str, Any]:
    """Copy an official conference LaTeX template from ml-paper-writing/templates/<venue> into paper/."""
    catalog = discover_skills(root, extra_dirs=extra_dirs)
    mpw = catalog.get("ml-paper-writing")
    if not mpw:
        raise FileNotFoundError(
            "Global skill `ml-paper-writing` (with conference templates) not found. "
            "Set CV_LAB_SKILLS_DIR or install Orchestra-Research/AI-Research-SKILLs."
        )
    tpl_root = Path(mpw["dir"]) / "templates"
    if not tpl_root.is_dir():
        raise FileNotFoundError(f"No templates/ directory inside {mpw['dir']}")

    available = sorted(p.name for p in tpl_root.iterdir() if p.is_dir())
    norm_venue = venue.strip().lower()
    matched = next((a for a in available if a.lower() == norm_venue or norm_venue in a.lower()), None)
    if not matched:
        raise ValueError(f"Unknown venue {venue!r}. Available templates: {', '.join(available)}")

    src_dir = tpl_root / matched
    dst_dir = root / out_rel
    dst_dir.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []
    for item in src_dir.iterdir():
        if item.name.startswith("."):
            continue
        dst = dst_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dst, dirs_exist_ok=True)
        else:
            shutil.copy2(item, dst)
        copied.append(item.name)
    return {"venue": matched, "target_dir": str(dst_dir), "files": sorted(copied)}


def export_skills(
    root: Path,
    skill_ids: list[str],
    *,
    target: str,
    extra_dirs: list[Path] | None = None,
) -> list[str]:
    """Copy selected global skills into ~/.claude/skills, ~/.codex/skills, or workspace .claude/skills."""
    catalog = discover_skills(root, extra_dirs=extra_dirs)
    home = Path.home()
    if target == "claude":
        dst_root = home / ".claude" / "skills"
    elif target == "codex":
        dst_root = home / ".codex" / "skills"
    elif target == "project":
        dst_root = root / ".claude" / "skills"
    else:
        raise ValueError(f"Unsupported export target: {target}")
    dst_root.mkdir(parents=True, exist_ok=True)

    exported: list[str] = []
    for sid in skill_ids:
        entry = catalog.get(sid)
        if not entry:
            continue
        src_dir = Path(entry["dir"])
        dst_dir = dst_root / sid
        if src_dir.resolve() == dst_dir.resolve():
            exported.append(sid)
            continue
        if dst_dir.exists():
            shutil.rmtree(dst_dir)
        shutil.copytree(src_dir, dst_dir)
        exported.append(sid)
    if target == "project":
        from sync_agents import sync_all
        sync_all(root)
    return exported


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Discover, route, and apply Orchestra-Research & autoresearch skills.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--skills-dir", type=Path, action="append", default=None, help="Additional skills directory")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cat = sub.add_parser("catalog", help="List all workspace and global skills")
    p_cat.add_argument("--json", action="store_true")
    p_cat.add_argument("--write-index", action="store_true", help="Write .agents/skill_catalog.md")

    p_srch = sub.add_parser("search", help="Search skills & references by keyword")
    p_srch.add_argument("query")
    p_srch.add_argument("--limit", type=int, default=10)
    p_srch.add_argument("--json", action="store_true")

    p_rt = sub.add_parser("route", help="Recommend skills and reference files for a stage or topic")
    p_rt.add_argument("stage_or_topic")
    p_rt.add_argument("--json", action="store_true")

    p_show = sub.add_parser("show", help="Print a skill's SKILL.md or a specific reference markdown")
    p_show.add_argument("skill_id")
    p_show.add_argument("--ref", default=None, help="Relative path like references/optimizers.md")

    p_tpl = sub.add_parser("use-template", help="Copy an official conference LaTeX template into paper/")
    p_tpl.add_argument("venue", help="e.g. neurips2025, icml2026, iclr2026, aaai2026, acl, colm2025")
    p_tpl.add_argument("--out", default="paper")

    p_exp = sub.add_parser("export-to-cli", help="Copy selected skills to claude (~/.claude), codex (~/.codex), or project")
    p_exp.add_argument("--target", required=True, choices=["claude", "codex", "project"])
    p_exp.add_argument("--pack", choices=["core-research", "all-global"], default="core-research")
    p_exp.add_argument("--skills", default=None, help="Comma-separated skill IDs (overrides --pack)")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()
    extra = args.skills_dir

    if args.cmd == "catalog":
        catalog = discover_skills(root, extra_dirs=extra)
        if args.write_index:
            out = write_catalog_index(root, extra_dirs=extra)
            print(f"skill_bridge: wrote {len(catalog)} skill(s) to {out}")
            return 0
        if args.json:
            print(json.dumps(catalog, indent=2, ensure_ascii=False))
        else:
            for sid in sorted(catalog):
                e = catalog[sid]
                print(f"- {sid} [{e['source']}] ({len(e['references'])} refs, {len(e['templates'])} templates)")
        return 0

    if args.cmd == "search":
        hits = search_skills(root, args.query, extra_dirs=extra, limit=args.limit)
        if args.json:
            print(json.dumps(hits, indent=2, ensure_ascii=False))
        else:
            for h in hits:
                print(f"- {h['id']} [{h['source']}]: {h['skill_md']}")
                if h["references"]:
                    print(f"    refs: {', '.join(h['references'])}")
        return 0

    if args.cmd == "route":
        routed = route_for_stage(root, args.stage_or_topic, extra_dirs=extra)
        if args.json:
            print(json.dumps(routed, indent=2, ensure_ascii=False))
        else:
            print(f"Skill routing for `{args.stage_or_topic}`:")
            for r in routed:
                print(f"  - {r['id']} [{r['source']}] -> {r['skill_md']}")
                for ref in r["recommended_refs"]:
                    print(f"      ref: {ref}")
        return 0

    if args.cmd == "show":
        catalog = discover_skills(root, extra_dirs=extra)
        entry = catalog.get(args.skill_id)
        if not entry:
            print(f"skill_bridge: skill {args.skill_id!r} not found", file=sys.stderr)
            return 1
        target_p = Path(entry["dir"]) / args.ref if args.ref else Path(entry["skill_md"])
        if not target_p.is_file():
            print(f"skill_bridge: file not found: {target_p}", file=sys.stderr)
            return 1
        print(target_p.read_text(encoding="utf-8", errors="replace"))
        return 0

    if args.cmd == "use-template":
        try:
            res = install_conference_template(root, args.venue, out_rel=args.out, extra_dirs=extra)
        except Exception as exc:
            print(f"skill_bridge error: {exc}", file=sys.stderr)
            return 1
        print(f"skill_bridge: installed template `{res['venue']}` -> {res['target_dir']} ({len(res['files'])} files)")
        return 0

    if args.cmd == "export-to-cli":
        catalog = discover_skills(root, extra_dirs=extra)
        if args.skills:
            ids = [s.strip() for s in args.skills.split(",") if s.strip()]
        elif args.pack == "all-global":
            ids = [sid for sid, e in catalog.items() if e["source"].startswith("global")]
        else:
            ids = list(CORE_RESEARCH_PACK)
        exported = export_skills(root, ids, target=args.target, extra_dirs=extra)
        print(f"skill_bridge: exported {len(exported)} skill(s) to target={args.target}: {', '.join(exported)}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
