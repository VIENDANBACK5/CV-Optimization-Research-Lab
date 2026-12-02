#!/usr/bin/env python3
"""Sync skills and role agents cleanly between Claude Code (.claude/) and Codex CLI (.agents/) without symlinks."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path

from _common import atomic_write_text, find_lab_root


def sync_skills(root: Path) -> list[str]:
    """Mirror .claude/skills/*/SKILL.md into .agents/skills/."""
    src_root = root / ".claude" / "skills"
    dst_root = root / ".agents" / "skills"
    dst_root.mkdir(parents=True, exist_ok=True)
    synced: list[str] = []
    if not src_root.is_dir():
        return synced

    expected: set[str] = set()
    for skill_dir in sorted(p for p in src_root.iterdir() if p.is_dir()):
        skill_file = skill_dir / "SKILL.md"
        if not skill_file.is_file():
            continue
        expected.add(skill_dir.name)
        target_dir = dst_root / skill_dir.name
        if target_dir.exists():
            shutil.rmtree(target_dir)
        shutil.copytree(skill_dir, target_dir)
        synced.append(skill_dir.name)

    # Remove stale mirrored skills
    for existing in list(dst_root.iterdir()):
        if existing.is_dir() and existing.name not in expected:
            shutil.rmtree(existing)
    return synced


def _parse_frontmatter(text: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
    if not m:
        return {}, text
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            value = v.strip()
            if value.startswith('"'):
                try:
                    value = json.loads(value)
                except ValueError:
                    pass
            meta[k.strip()] = value
    return meta, m.group(2).lstrip()


def sync_roles(root: Path) -> list[str]:
    """Convert .claude/agents/*.md into Codex-compatible playbooks in .agents/roles/."""
    src_root = root / ".claude" / "agents"
    dst_root = root / ".agents" / "roles"
    dst_root.mkdir(parents=True, exist_ok=True)
    synced: list[str] = []
    if not src_root.is_dir():
        return synced

    rows: list[str] = []
    expected: set[str] = set()
    for agent_file in sorted(src_root.glob("*.md")):
        raw = agent_file.read_text(encoding="utf-8", errors="replace")
        meta, body = _parse_frontmatter(raw)
        name = meta.get("name") or agent_file.stem
        desc = meta.get("description") or ""
        claude_model = meta.get("model") or "inherit CLI configuration (runtime model unknown)"

        role_md = (
            f"# Role Playbook: `{name}` (Codex CLI Mirror)\n\n"
            f"> Synced automatically from `.claude/agents/{agent_file.name}` by `bin/sync_agents.py`.\n"
            f"> **Description:** {desc}\n"
            f"> **Declared model hint:** `{claude_model}`; metadata does not select or verify the dispatched backend model.\n\n"
            f"{body.rstrip()}\n"
        )
        atomic_write_text(dst_root / agent_file.name, role_md)
        expected.add(agent_file.name)
        synced.append(name)
        rows.append(f"| `{name}` | `.claude/agents/{agent_file.name}` | `.agents/roles/{agent_file.name}` | {desc} |")

    for existing in list(dst_root.glob("*.md")):
        if existing.name != "README.md" and existing.name not in expected:
            existing.unlink()

    index_md = (
        "# Codex CLI Role Playbooks\n\n"
        "Codex CLI reads `AGENTS.md` and `.agents/skills/`, while subagent role prompts live here in parity with `.claude/agents/`.\n\n"
        "| Role | Claude Source | Codex Playbook | Responsibility |\n"
        "|---|---|---|---|\n"
        + "\n".join(rows)
        + "\n"
    )
    atomic_write_text(dst_root / "README.md", index_md)
    return synced


def sync_all(root: Path) -> tuple[list[str], list[str]]:
    return sync_skills(root), sync_roles(root)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Mirror .claude/skills and .claude/agents into .agents/ for Codex CLI.")
    parser.add_argument("--root", type=Path, default=None)
    args = parser.parse_args(argv)
    root = (args.root or find_lab_root()).resolve()
    skills, roles = sync_all(root)
    print(f"Synced {len(skills)} skill(s) to .agents/skills: {', '.join(skills)}")
    print(f"Synced {len(roles)} role(s) to .agents/roles: {', '.join(roles)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
