#!/usr/bin/env python3
"""Cross-run meta-learning store & skill synthesizer (inspired by MetaClaw).

Distills failures, anomalies, critic rejections, and findings across research runs
into a persistent playbook (`meta/playbooks.jsonl`) and can synthesize reusable
`.claude/skills/learned-*/SKILL.md` (synced to `.agents/skills/`).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from _common import append_jsonl, atomic_write_text, find_lab_root, find_repo_root, read_jsonl, utc_now_iso
from state import load_state


def _default_store(root: Path, store_arg: Path | None) -> Path:
    if store_arg is not None:
        return store_arg if store_arg.is_absolute() else (root / store_arg)
    return find_lab_root(root) / "meta" / "playbooks.jsonl"


def _extract_lessons_from_findings(text: str) -> list[str]:
    lessons: list[str] = []
    in_section = False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("## "):
            in_section = ("Lessons" in line) or ("Patterns" in line)
            continue
        if in_section and line.startswith("- ") and not line.startswith("- *("):
            lessons.append(line[2:].strip())
    return lessons


def _extract_critic_issues(text: str) -> list[str]:
    issues: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if "NO-GO" in line or line.startswith("- [") or line.startswith("- Error") or line.startswith("- Bug"):
            issues.append(line.lstrip("- ").strip())
    return issues


def extract_project_lessons(root: Path, *, store_path: Path | None = None) -> int:
    """Distill failures, anomalies, and insights from the current project into playbooks.jsonl."""
    store = _default_store(root, store_path)
    state = load_state(root)
    project = str(state.get("project_name") or root.name)
    topic = str(state.get("topic") or "general-cv-opt")
    existing = read_jsonl(store)
    seen = {(e.get("kind"), e.get("signature"), e.get("lesson")) for e in existing}

    candidates: list[dict[str, Any]] = []

    # 1. Trajectory anomalies & DISCARD lessons
    for rec in read_jsonl(root / "experiments" / "trajectory.jsonl"):
        anomalies = rec.get("anomalies") or []
        exp_name = rec.get("experiment") or "unknown"
        hyp = rec.get("hypothesis") or ""
        if anomalies:
            sig = ",".join(str(a) for a in anomalies)
            lesson = f"Experiment '{exp_name}' failed with anomalies [{sig}] under hypothesis '{hyp}'."
            safeguard = (
                "Run /cv-sanity-check (FP16 finite check, gradient check, strict metrics schema) "
                "before scaling training."
            )
            candidates.append({
                "kind": "experiment_anomaly",
                "signature": sig,
                "lesson": lesson,
                "safeguard": safeguard,
            })
        elif rec.get("decision") == "KEEP" and exp_name != "baseline":
            mval = rec.get("metric_value")
            mkey = rec.get("metric_key")
            candidates.append({
                "kind": "winning_pattern",
                "signature": str(exp_name),
                "lesson": f"Hypothesis '{hyp}' achieved KEEP with {mkey}={mval}.",
                "safeguard": "Replicate with multi-seed (--seeds 0,1,2) and fair-budget verification.",
            })

    # 2. Findings.md lessons
    f_path = root / "findings.md"
    if f_path.is_file():
        for les in _extract_lessons_from_findings(f_path.read_text(encoding="utf-8", errors="replace")):
            candidates.append({
                "kind": "finding_lesson",
                "signature": re.sub(r"[^a-z0-9]+", "_", les.lower())[:40],
                "lesson": les,
                "safeguard": les,
            })

    # 3. Critic Gate issues
    c_path = root / "method" / "critic_review.md"
    if c_path.is_file():
        for iss in _extract_critic_issues(c_path.read_text(encoding="utf-8", errors="replace")):
            candidates.append({
                "kind": "critic_gate",
                "signature": "critic_nogo",
                "lesson": iss,
                "safeguard": "Address mathematical soundness & falsifiability checks in method/math_proofs.md.",
            })

    added = 0
    for c in candidates:
        key = (c["kind"], c["signature"], c["lesson"])
        if key in seen:
            continue
        seen.add(key)
        provenance = "ai-executed" if c["kind"] in ("experiment_anomaly", "winning_pattern") else "ai-suggested"
        append_jsonl(
            store,
            {
                "ts": utc_now_iso(),
                "project": project,
                "topic": topic,
                "provenance": provenance,
                **c,
            },
        )
        added += 1
    return added


def query_lessons(store: Path, query: str, *, limit: int = 5) -> list[dict[str, Any]]:
    entries = read_jsonl(store)
    if not entries:
        return []
    q_toks = {w for w in re.findall(r"[a-z0-9_]+", query.lower()) if len(w) >= 2}
    if not q_toks:
        return entries[-limit:]

    scored: list[tuple[int, dict[str, Any]]] = []
    for e in entries:
        blob = f"{e.get('topic', '')} {e.get('kind', '')} {e.get('signature', '')} {e.get('lesson', '')} {e.get('safeguard', '')}".lower()
        score = sum(1 for t in q_toks if t in blob)
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [e for _, e in scored[:limit]]


def synthesize_skill(
    root: Path,
    name: str,
    *,
    store_path: Path | None = None,
    query: str = "",
) -> Path:
    """Create a reusable learned-<name> skill from playbooks and sync to Codex (.agents/skills)."""
    from sync_agents import sync_all

    store = _default_store(root, store_path)
    entries = query_lessons(store, query, limit=12) if query else read_jsonl(store)[-12:]
    if not entries:
        raise ValueError(f"No playbook entries found in {store} to synthesize skill.")

    lab_root = find_lab_root(root)
    slug = re.sub(r"[^a-z0-9-]+", "-", name.lower()).strip("-") or "safeguards"
    skill_dir = lab_root / ".claude" / "skills" / f"learned-{slug}"
    skill_path = skill_dir / "SKILL.md"

    bullets = "\n".join(
        f"- **[{e.get('kind')}]** {e.get('lesson')} -> *Safeguard:* {e.get('safeguard')}"
        for e in entries
    )
    content = (
        f"---\n"
        f"name: learned-{slug}\n"
        f"description: Cross-run learned safeguards synthesized from prior experiments and critic reviews.\n"
        f"---\n\n"
        f"# Learned Safeguards ({slug})\n\n"
        f"Avoid repeating previously observed failures across research runs:\n\n"
        f"{bullets}\n"
    )
    atomic_write_text(skill_path, content)
    sync_all(lab_root)
    return skill_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Cross-run meta-learning playbook & skill synthesizer.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--store", type=Path, default=None, help="Override playbooks.jsonl path")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("extract", help="Extract lessons/anomalies from current project into playbooks.jsonl")

    p_q = sub.add_parser("query", help="Query matching cross-run safeguards")
    p_q.add_argument("keywords", nargs="?", default="")
    p_q.add_argument("--limit", type=int, default=5)

    p_syn = sub.add_parser("synthesize-skill", help="Generate reusable learned-<name> skill and sync to Codex")
    p_syn.add_argument("name")
    p_syn.add_argument("--query", default="")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()
    store = _default_store(root, args.store)

    if args.cmd == "extract":
        added = extract_project_lessons(root, store_path=store)
        print(f"meta_learn: extracted {added} new lesson(s) -> {store}")
        return 0
    if args.cmd == "query":
        hits = query_lessons(store, args.keywords, limit=args.limit)
        print(json.dumps(hits, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "synthesize-skill":
        try:
            sp = synthesize_skill(root, args.name, store_path=store, query=args.query)
        except Exception as exc:
            print(f"meta_learn error: {exc}", file=sys.stderr)
            return 1
        print(f"meta_learn: synthesized {sp} and synced to .agents/skills/")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
