#!/usr/bin/env python3
"""Cryptographic evaluation guard to prevent reward hacking / eval tampering.

Locks evaluation scripts, validation manifests, or metric definitions with SHA-256
hashes in .locks/eval_manifest.json and research_state.json so experiment runs
cannot silently modify evaluation logic to inflate metrics.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, find_repo_root, sha256_file, utc_now_iso
from live_events import emit_event
from state import load_state, update_state

MANIFEST_REL = Path(".locks") / "eval_manifest.json"


def _expand_targets(root: Path, targets: list[str]) -> list[Path]:
    """Expand file paths, directories, or glob patterns into sorted relative paths."""
    resolved: set[Path] = set()
    for raw in targets:
        p = Path(raw)
        if not p.is_absolute():
            matches = list(root.glob(raw))
            if matches:
                for m in matches:
                    if m.is_file():
                        resolved.add(m.resolve())
                    elif m.is_dir():
                        for sub in m.rglob("*"):
                            if sub.is_file():
                                resolved.add(sub.resolve())
                continue
            p = (root / raw).resolve()
        else:
            p = p.resolve()

        if p.is_file():
            resolved.add(p)
        elif p.is_dir():
            for sub in p.rglob("*"):
                if sub.is_file():
                    resolved.add(sub.resolve())
    return sorted(resolved)


def _manifest_digest(files_map: dict[str, str]) -> str:
    payload = json.dumps(files_map, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def lock_eval(root: Path, targets: list[str], *, note: str = "") -> dict[str, Any]:
    """Lock target evaluation files and record their SHA-256 digests."""
    files = _expand_targets(root, targets)
    if not files:
        raise FileNotFoundError(f"No matching evaluation files found for: {targets}")

    files_map: dict[str, str] = {}
    for fp in files:
        try:
            rel = fp.relative_to(root.resolve()).as_posix()
        except ValueError as exc:
            raise ValueError(f"Eval guard path must live inside workspace root: {fp}") from exc
        files_map[rel] = sha256_file(fp)

    manifest_hash = _manifest_digest(files_map)
    doc = {
        "locked": True,
        "locked_at": utc_now_iso(),
        "manifest_hash": manifest_hash,
        "note": note,
        "files": files_map,
    }
    atomic_write_json(root / MANIFEST_REL, doc)
    update_state(
        root,
        {
            "eval_locked": True,
            "eval_manifest_hash": manifest_hash,
            "notes": f"eval locked ({len(files_map)} file(s))" + (f": {note}" if note else ""),
        },
    )
    emit_event(root, agent="coordinator", event_type="EvalLock", task="eval_guard", tool="sha256", detail=f"locked {len(files_map)} file(s)")
    return doc


def verify_eval(root: Path) -> tuple[bool, list[str]]:
    """Verify locked evaluation files match recorded SHA-256 digests."""
    state = load_state(root)
    m_path = root / MANIFEST_REL
    if not state.get("eval_locked"):
        return True, []
    if not m_path.is_file():
        return False, [f"eval_locked is true in state, but {MANIFEST_REL} is missing"]

    try:
        doc = json.loads(m_path.read_text(encoding="utf-8"))
    except Exception as exc:
        return False, [f"Corrupt eval manifest {MANIFEST_REL}: {exc}"]

    files_map = doc.get("files") or {}
    if not isinstance(files_map, dict) or not files_map:
        return False, ["Empty or invalid file map in eval manifest"]

    expected_manifest_hash = _manifest_digest({str(k): str(v) for k, v in files_map.items()})
    state_hash = str(state.get("eval_manifest_hash") or "")
    errors: list[str] = []
    if state_hash and state_hash != expected_manifest_hash:
        errors.append(
            "Manifest hash mismatch between research_state.json and .locks/eval_manifest.json"
        )

    for rel, expected_sha in sorted(files_map.items()):
        target = root / rel
        if not target.is_file():
            errors.append(f"Locked evaluation file missing: {rel}")
            continue
        actual_sha = sha256_file(target)
        if actual_sha != expected_sha:
            errors.append(
                f"Evaluation file tampered ({rel}): expected {expected_sha[:12]}, got {actual_sha[:12]}"
            )
    return len(errors) == 0, errors


def unlock_eval(root: Path, *, reason: str) -> None:
    """Explicitly unlock evaluation files with a logged audit reason."""
    m_path = root / MANIFEST_REL
    if m_path.is_file():
        doc = json.loads(m_path.read_text(encoding="utf-8"))
        doc["locked"] = False
        doc["unlocked_at"] = utc_now_iso()
        doc["unlock_reason"] = reason
        atomic_write_json(m_path, doc)
    update_state(
        root,
        {
            "eval_locked": False,
            "notes": f"eval unlocked by user: {reason}",
        },
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lock and verify immutable evaluation files.")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_lock = sub.add_parser("lock", help="Lock evaluation files/globs by SHA-256")
    p_lock.add_argument("paths", nargs="+", help="File paths, directories, or globs to lock")
    p_lock.add_argument("--note", default="")

    sub.add_parser("verify", help="Verify locked evaluation files have not changed")
    sub.add_parser("status", help="Show current eval guard status")

    p_unlock = sub.add_parser("unlock", help="Unlock evaluation files (requires explicit reason)")
    p_unlock.add_argument("--reason", required=True)

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "lock":
        try:
            doc = lock_eval(root, args.paths, note=args.note)
        except Exception as exc:
            print(f"eval_guard error: {exc}", file=sys.stderr)
            return 2
        print(f"eval_guard: locked {len(doc['files'])} file(s), hash={doc['manifest_hash'][:12]}")
        return 0

    if args.cmd == "verify":
        ok, errors = verify_eval(root)
        if ok:
            state = load_state(root)
            print(f"eval_guard: OK (locked={state.get('eval_locked')})")
            return 0
        for e in errors:
            print(f"eval_guard VIOLATION: {e}", file=sys.stderr)
        return 4

    if args.cmd == "status":
        state = load_state(root)
        m_path = root / MANIFEST_REL
        files = []
        if m_path.is_file():
            files = sorted((json.loads(m_path.read_text(encoding="utf-8")).get("files") or {}).keys())
        print(
            json.dumps(
                {
                    "eval_locked": bool(state.get("eval_locked")),
                    "eval_manifest_hash": state.get("eval_manifest_hash"),
                    "files": files,
                },
                indent=2,
            )
        )
        return 0

    if args.cmd == "unlock":
        unlock_eval(root, reason=args.reason)
        print(f"eval_guard: unlocked ({args.reason})")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
