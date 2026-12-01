#!/usr/bin/env python3
"""Git worktree isolation & progressive search-tree manager for parallel hypotheses.

Inspired by CORAL (isolated Git worktrees per agent/hypothesis) and
AI-Scientist-v2 (progressive tree search with branch pruning and landing).
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, find_repo_root, git_info, run_git, utc_now_iso
from live_events import emit_event
from state import load_state, update_state


def init_git_repo(root: Path, *, default_branch: str = "main", initial_commit: bool = True) -> dict[str, Any]:
    """Initialize a Git repository if needed and ensure an initial HEAD commit exists."""
    info = git_info(root)
    if not info["is_repo"]:
        run_git(root, ["init", "-b", default_branch], check=False)
        # Fallback for older git versions without init -b
        if not git_info(root)["is_repo"]:
            run_git(root, ["init"], check=True)
        run_git(root, ["checkout", "-B", default_branch], check=False)

    info = git_info(root)
    if initial_commit and info["head"] is None:
        # Ensure local repo has user identity fallback if global git config lacks it
        if not run_git(root, ["config", "user.name"]).stdout.strip():
            run_git(root, ["config", "user.name", "Research Lab Agent"], check=True)
        if not run_git(root, ["config", "user.email"]).stdout.strip():
            run_git(root, ["config", "user.email", "research-lab@local.invalid"], check=True)
        run_git(root, ["add", "-A"], check=True)
        run_git(root, ["commit", "-m", "chore: initialize cv-opt-research-lab workspace"], check=True)
    return git_info(root)


def _tree_path(root: Path) -> Path:
    return root / "experiments" / "tree.json"


def load_tree(root: Path) -> dict[str, Any]:
    tp = _tree_path(root)
    if not tp.is_file():
        return {"nodes": {}}
    try:
        doc = json.loads(tp.read_text(encoding="utf-8"))
        if isinstance(doc, dict) and isinstance(doc.get("nodes"), dict):
            return doc
    except Exception:
        pass
    return {"nodes": {}}


def save_tree(root: Path, tree: dict[str, Any]) -> None:
    atomic_write_json(_tree_path(root), tree)


def spawn_worktree(
    root: Path,
    name: str,
    *,
    parent_exp: str = "baseline",
    base_ref: str = "HEAD",
    hypothesis: str = "",
) -> Path:
    """Create an isolated Git branch exp/<name> and worktree .worktrees/<name>."""
    info = init_git_repo(root)
    if info["head"] is None:
        raise RuntimeError("Cannot spawn worktree without an initial commit.")

    branch = f"exp/{name}"
    wt_dir = root / ".worktrees" / name
    wt_dir.parent.mkdir(parents=True, exist_ok=True)
    if wt_dir.exists():
        raise FileExistsError(f"Worktree already exists: {wt_dir}")

    # Check if branch exists already
    br_chk = run_git(root, ["show-ref", "--verify", f"refs/heads/{branch}"])
    if br_chk.returncode == 0:
        run_git(root, ["worktree", "add", str(wt_dir), branch], check=True)
    else:
        run_git(root, ["worktree", "add", "-b", branch, str(wt_dir), base_ref], check=True)

    # Share .locks/eval_manifest.json if locked so worktree enforces same eval guard
    src_manifest = root / ".locks" / "eval_manifest.json"
    if src_manifest.is_file():
        dst_locks = wt_dir / ".locks"
        dst_locks.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_manifest, dst_locks / "eval_manifest.json")

    tree = load_tree(root)
    tree["nodes"][name] = {
        "name": name,
        "parent": parent_exp,
        "hypothesis": hypothesis or name,
        "git_branch": branch,
        "worktree": str(wt_dir.relative_to(root).as_posix()),
        "decision": "ACTIVE",
        "metric_value": None,
        "updated_at": utc_now_iso(),
    }
    save_tree(root, tree)
    update_state(
        root,
        {
            "active_branch": branch,
            "active_worktree": str(wt_dir.relative_to(root).as_posix()),
            "notes": f"Spawned isolated worktree {branch} (parent={parent_exp})",
        },
    )
    emit_event(root, agent="experiment-coder", event_type="WorktreeSpawn", task=name, tool="git_lab", detail=f"{branch} (parent={parent_exp})")
    return wt_dir


def land_worktree(
    root: Path,
    name: str,
    *,
    target_branch: str | None = None,
    cleanup: bool = True,
) -> dict[str, Any]:
    """Merge a winning experiment branch exp/<name> back into target branch."""
    branch = f"exp/{name}"
    wt_dir = root / ".worktrees" / name
    info = git_info(root)
    if not info["is_repo"]:
        raise RuntimeError("Not a git repository.")

    dest_branch = target_branch or info["branch"] or "main"
    # Commit any pending changes inside worktree first if clean commit needed
    if wt_dir.is_dir():
        wt_info = git_info(wt_dir)
        if wt_info["dirty"]:
            run_git(wt_dir, ["add", "-A"], check=True)
            run_git(wt_dir, ["commit", "-m", f"exp({name}): finalize winning branch"], check=True)

    run_git(root, ["checkout", dest_branch], check=True)
    run_git(root, ["merge", "--no-ff", branch, "-m", f"merge(exp): land {branch}"], check=True)

    if cleanup and wt_dir.is_dir():
        run_git(root, ["worktree", "remove", "--force", str(wt_dir)], check=True)

    tree = load_tree(root)
    if name in tree["nodes"]:
        tree["nodes"][name]["decision"] = "LANDED"
        tree["nodes"][name]["updated_at"] = utc_now_iso()
        save_tree(root, tree)

    update_state(
        root,
        {
            "active_branch": dest_branch,
            "active_worktree": None,
            "notes": f"Landed winning branch {branch} into {dest_branch}",
        },
    )
    emit_event(root, agent="experiment-coder", event_type="WorktreeLand", task=name, tool="git_lab", detail=f"merged {branch} -> {dest_branch}")
    return git_info(root)


def prune_worktree(root: Path, name: str, *, delete_branch: bool = True) -> None:
    """Remove a failed/discarded worktree and mark node PRUNED in experiments/tree.json."""
    branch = f"exp/{name}"
    wt_dir = root / ".worktrees" / name
    if wt_dir.is_dir():
        run_git(root, ["worktree", "remove", "--force", str(wt_dir)], check=False)
        if wt_dir.exists():
            shutil.rmtree(wt_dir, ignore_errors=True)
    run_git(root, ["worktree", "prune"], check=False)
    if delete_branch:
        run_git(root, ["branch", "-D", branch], check=False)

    tree = load_tree(root)
    if name in tree["nodes"]:
        tree["nodes"][name]["decision"] = "PRUNED"
        tree["nodes"][name]["updated_at"] = utc_now_iso()
        save_tree(root, tree)

    state = load_state(root)
    if state.get("active_branch") == branch:
        update_state(
            root,
            {
                "active_branch": git_info(root).get("branch") or "main",
                "active_worktree": None,
                "notes": f"Pruned worktree {branch}",
            },
        )


def format_tree(root: Path) -> str:
    """Render experiments/tree.json as a human-readable progressive search tree."""
    tree = load_tree(root)
    nodes = tree.get("nodes") or {}
    if not nodes:
        return "(empty experiment tree)"

    children: dict[str, list[str]] = {}
    roots: list[str] = []
    for name, node in nodes.items():
        parent = node.get("parent") or "root"
        if parent == "root" or parent not in nodes:
            roots.append(name)
        else:
            children.setdefault(parent, []).append(name)

    lines: list[str] = ["Experiment Search Tree:"]

    def walk(node_name: str, prefix: str = "", is_last: bool = True) -> None:
        nd = nodes[node_name]
        branch = "`-- " if is_last else "|-- "
        val = nd.get("metric_value")
        val_s = f"{val}" if val is not None else "n/a"
        dec = nd.get("decision", "?")
        g_br = nd.get("git_branch") or "-"
        lines.append(f"{prefix}{branch}{node_name} [{dec}] metric={val_s} branch={g_br}")
        kids = sorted(children.get(node_name, []))
        child_prefix = prefix + ("    " if is_last else "|   ")
        for idx, k in enumerate(kids):
            walk(k, child_prefix, idx == len(kids) - 1)

    for idx, r in enumerate(sorted(roots)):
        walk(r, "", idx == len(roots) - 1)
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Git worktree & tree-search manager for parallel experiments.")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init-git", help="Initialize Git repository with initial commit if needed")
    p_init.add_argument("--branch", default="main")

    p_spawn = sub.add_parser("spawn", help="Create isolated worktree & branch exp/<name>")
    p_spawn.add_argument("name")
    p_spawn.add_argument("--parent", default="baseline")
    p_spawn.add_argument("--base", default="HEAD")
    p_spawn.add_argument("--hypothesis", default="")

    p_land = sub.add_parser("land", help="Merge winning exp/<name> back into main/target branch")
    p_land.add_argument("name")
    p_land.add_argument("--target", default=None)
    p_land.add_argument("--keep-worktree", action="store_true")

    p_prune = sub.add_parser("prune", help="Remove discarded/failed worktree and mark PRUNED")
    p_prune.add_argument("name")
    p_prune.add_argument("--keep-branch", action="store_true")

    p_tree = sub.add_parser("tree", help="Display experiment search tree")
    p_tree.add_argument("--json", action="store_true")

    sub.add_parser("status", help="Show current Git repo & worktrees")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    try:
        if args.cmd == "init-git":
            info = init_git_repo(root, default_branch=args.branch)
            print(json.dumps(info, indent=2))
            return 0
        if args.cmd == "spawn":
            wt = spawn_worktree(
                root,
                args.name,
                parent_exp=args.parent,
                base_ref=args.base,
                hypothesis=args.hypothesis,
            )
            print(f"git_lab: spawned worktree at {wt}")
            return 0
        if args.cmd == "land":
            info = land_worktree(root, args.name, target_branch=args.target, cleanup=not args.keep_worktree)
            print(f"git_lab: landed exp/{args.name} -> head={info.get('head')}")
            return 0
        if args.cmd == "prune":
            prune_worktree(root, args.name, delete_branch=not args.keep_branch)
            print(f"git_lab: pruned {args.name}")
            return 0
        if args.cmd == "tree":
            if args.json:
                print(json.dumps(load_tree(root), indent=2))
            else:
                print(format_tree(root))
            return 0
        if args.cmd == "status":
            info = git_info(root)
            wt_out = run_git(root, ["worktree", "list"]).stdout if info["is_repo"] else ""
            print(json.dumps({"git": info, "worktrees": wt_out.splitlines()}, indent=2))
            return 0
    except Exception as exc:
        print(f"git_lab error: {exc}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
