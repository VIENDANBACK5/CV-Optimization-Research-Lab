#!/usr/bin/env python3
"""Atomic state manager for cv-opt-research-lab with stage validation."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from _common import CrossPlatformLock, atomic_write_json, find_repo_root, utc_now_iso

STAGE_ORDER: tuple[str, ...] = (
    "intake",
    "lit_review",
    "gap_analysis",
    "method",
    "critic_gate",
    "baseline",
    "experimenting",
    "paper_writing",
    "done",
)

DEFAULT_STATE: dict[str, Any] = {
    "project_name": "cv-opt-research-lab",
    "project_slug": "",
    "topic": "",
    "seed_paper": "",
    "stage": "intake",
    "status": "idle",
    "audit_mode": "strict",
    "target_metric": "",
    "direction": "maximize",
    "baseline_reproduced": False,
    "baseline_value": None,
    "best_experiment": None,
    "best_value": None,
    "active_hypothesis": "",
    "active_branch": "main",
    "active_worktree": None,
    "gate_decision": "pending",
    "audit_status": "pending",
    "eval_locked": False,
    "eval_manifest_hash": "",
    "multi_seed_verified": False,
    "iteration": 0,
    "stagnant_iters": 0,
    "max_inner_iters": 5,
    "outer_decision": None,
    "last_updated": "",
    "notes": "",
}


def parse_typed_value(raw: str) -> Any:
    """Convert CLI string values into native JSON scalars when appropriate."""
    low = raw.lower()
    if low == "true":
        return True
    if low == "false":
        return False
    if low in ("null", "none"):
        return None
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


def state_paths(root: Path) -> tuple[Path, Path]:
    return root / "research_state.json", root / ".locks" / "state.lock"


def load_state(root: Path) -> dict[str, Any]:
    state_file, _ = state_paths(root)
    if not state_file.is_file():
        return dict(DEFAULT_STATE)
    with open(state_file, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    merged = dict(DEFAULT_STATE)
    merged.update(data)
    return merged


def update_state(root: Path, updates: dict[str, Any]) -> dict[str, Any]:
    state_file, lock_file = state_paths(root)
    if "stage" in updates and updates["stage"] not in STAGE_ORDER:
        raise ValueError(
            f"Invalid stage {updates['stage']!r}; expected one of {', '.join(STAGE_ORDER)}"
        )
    with CrossPlatformLock(lock_file, timeout_sec=30.0):
        doc = load_state(root)
        doc.update(updates)
        doc["last_updated"] = utc_now_iso()
        atomic_write_json(state_file, doc)
        return doc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read or update research_state.json safely.")
    parser.add_argument("--root", type=Path, default=None, help="Override workspace root")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("init", help="Reset research_state.json to defaults")

    p_get = sub.add_parser("get", help="Print whole state JSON or a single key")
    p_get.add_argument("key", nargs="?", default=None)

    p_set = sub.add_parser("set", help="Update one or more key=value pairs")
    p_set.add_argument("pairs", nargs="*", help="key=value updates (empty bumps timestamp)")

    p_gate = sub.add_parser("gate", help="Record Critic Gate verdict (GO|NO-GO|pending)")
    p_gate.add_argument("verdict", choices=["GO", "NO-GO", "pending"])
    p_gate.add_argument("--note", default="")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "init":
        state_file, lock_file = state_paths(root)
        with CrossPlatformLock(lock_file, timeout_sec=30.0):
            doc = dict(DEFAULT_STATE)
            doc["last_updated"] = utc_now_iso()
            atomic_write_json(state_file, doc)
        print(json.dumps(doc, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "get":
        doc = load_state(root)
        if args.key:
            val = doc.get(args.key, "")
            print("" if val is None else val)
        else:
            print(json.dumps(doc, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "set":
        updates: dict[str, Any] = {}
        for item in args.pairs:
            if "=" not in item:
                print(f"error: expected key=value, got {item!r}", file=sys.stderr)
                return 2
            k, v = item.split("=", 1)
            updates[k] = parse_typed_value(v)
        try:
            doc = update_state(root, updates)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        print(f"state updated: stage={doc['stage']} status={doc['status']} iter={doc['iteration']}")
        return 0

    if args.cmd == "gate":
        updates = {"gate_decision": args.verdict}
        if args.note:
            updates["notes"] = args.note
        doc = update_state(root, updates)
        print(f"gate_decision={doc['gate_decision']}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
