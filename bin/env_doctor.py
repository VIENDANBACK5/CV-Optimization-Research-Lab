#!/usr/bin/env python3
"""Environment & readiness check for Windows dev and Ubuntu GPU SSH servers."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys

from _common import find_lab_root, find_repo_root, git_info
from eval_guard import verify_eval
from skill_bridge import discover_skills
from state import load_state


def check_cmd(name: str) -> str | None:
    return shutil.which(name)


def check_gpu() -> str:
    nvidia_smi = check_cmd("nvidia-smi")
    if nvidia_smi:
        try:
            out = subprocess.check_output(
                [nvidia_smi, "--query-gpu=name,memory.total,memory.free", "--format=csv,noheader"],
                text=True,
                timeout=5,
            ).strip()
            if out:
                return f"NVIDIA GPU: {out.replace(os.linesep, ' | ')}"
        except Exception as exc:
            return f"nvidia-smi found but failed ({exc})"
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            return f"PyTorch CUDA: {torch.cuda.get_device_name(0)}"
        return "PyTorch installed (CPU-only)"
    except ImportError:
        return "No GPU detected / PyTorch not installed yet (fine for Windows drafting/analysis)"


def main() -> int:
    root = find_lab_root()
    active_proj = find_repo_root()
    errs = 0
    warns = 0

    print(f"env_doctor: root={root}")
    if active_proj != root:
        print(f"  Active Project: {active_proj}")
    print(f"  OS:     {platform.system()} {platform.release()} ({platform.machine()})")
    print(f"  Python: {sys.version.split()[0]}")
    print(f"  GPU:    {check_gpu()}")

    for tool, required in [("git", True), ("claude", False), ("codex", False)]:
        path = check_cmd(tool)
        if path:
            print(f"  [OK] {tool}: {path}")
        elif required:
            print(f"  [ERR] missing required tool: {tool}")
            errs += 1
        else:
            print(f"  [WARN] optional tool not found on PATH: {tool}")
            warns += 1

    agy_path = check_cmd("agy")
    if agy_path:
        print(f"  [OK] agy (Antigravity CLI): {agy_path}")
    else:
        print("  [INFO] optional headless CLI 'agy' not on PATH — Antigravity App handoff & hooks still active")

    tex_bin = next((t for t in ("tectonic", "pdflatex", "xelatex", "lualatex") if check_cmd(t)), None)
    if tex_bin:
        print(f"  [OK] LaTeX compiler: {check_cmd(tex_bin)}")
    else:
        print("  [WARN] No LaTeX compiler (pdflatex/tectonic/xelatex) on PATH — PDF compilation check skipped")
        warns += 1

    # Optional Python packages
    for mod, hint in [("pymupdf", "PDF extraction"), ("matplotlib", "Plotting"), ("numpy", "Numerics"), ("torch", "GPU training")]:
        try:
            __import__(mod)
            print(f"  [OK] python pkg: {mod} ({hint})")
        except ImportError:
            print(f"  [INFO] optional python pkg not installed: {mod} ({hint})")

    # Git repository check
    ginfo = git_info(root)
    if ginfo["is_repo"]:
        print(f"  [OK] git repo: branch={ginfo['branch']} head={ginfo['head']} dirty={ginfo['dirty']}")
    else:
        print("  [WARN] not a git repository yet — run: python bin/git_lab.py init-git")
        warns += 1

    # Check required workspace files & eval guard
    for rel in ["literature/references.bib", "method/proposal.md", "findings.md", "research_state.json", "CLAUDE.md", "AGENTS.md"]:
        if (root / rel).is_file():
            print(f"  [OK] {rel}")
        else:
            print(f"  [ERR] missing workspace file: {rel}")
            errs += 1

    state = load_state(root)
    ev_ok, ev_errs = verify_eval(root)
    if not ev_ok:
        print(f"  [ERR] eval_guard violation: {ev_errs}")
        errs += 1
    else:
        print(f"  [OK] eval_guard: locked={bool(state.get('eval_locked'))}")

    # Skill & Role parity between Claude Code and Codex CLI
    claude_skills = sorted(p.parent.name for p in (root / ".claude" / "skills").glob("*/SKILL.md"))
    codex_skills = sorted(p.parent.name for p in (root / ".agents" / "skills").glob("*/SKILL.md"))
    if claude_skills != codex_skills:
        print(f"  [WARN] skill drift (.claude={claude_skills} vs .agents={codex_skills}) — run: python bin/sync_agents.py")
        warns += 1
    else:
        print(f"  [OK] Claude & Codex skills in sync ({len(claude_skills)} skill(s))")

    claude_roles = sorted(p.name for p in (root / ".claude" / "agents").glob("*.md"))
    codex_roles = sorted(p.name for p in (root / ".agents" / "roles").glob("*.md") if p.name != "README.md")
    if claude_roles != codex_roles:
        print(f"  [WARN] role drift (.claude/agents={claude_roles} vs .agents/roles={codex_roles}) — run: python bin/sync_agents.py")
        warns += 1
    else:
        print(f"  [OK] Claude & Codex roles in sync ({len(claude_roles)} role(s))")

    catalog = discover_skills(root)
    global_cnt = sum(1 for v in catalog.values() if str(v.get("source", "")).startswith("global"))
    print(f"  [OK] skill_bridge catalog: {len(catalog)} total skill(s) ({global_cnt} external/Orchestra detected)")

    if (root / ".claude" / "settings.json").is_file():
        print("  [OK] Claude Code live hooks configured (.claude/settings.json)")
    else:
        print("  [WARN] Missing .claude/settings.json hooks for live fleet UI")
        warns += 1

    if (root / ".agents" / "hooks.json").is_file():
        print("  [OK] Antigravity live hooks configured (.agents/hooks.json)")
    else:
        print("  [WARN] Missing .agents/hooks.json hooks for Antigravity live telemetry")
        warns += 1

    if (root / ".codex" / "hooks.json").is_file():
        print("  [OK] Codex CLI live hooks configured (.codex/hooks.json)")
    else:
        print("  [WARN] Missing .codex/hooks.json hooks for Codex CLI live telemetry")
        warns += 1

    print(f"Summary: {errs} error(s), {warns} warning(s)")
    return 1 if errs else 0


if __name__ == "__main__":
    raise SystemExit(main())
