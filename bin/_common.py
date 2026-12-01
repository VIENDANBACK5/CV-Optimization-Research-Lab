"""Cross-platform filesystem locks, atomic JSON writes, hashing, and Git helpers."""

from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any

if os.name == "nt":
    import msvcrt
else:
    import fcntl


def _find_base_root(start: Path | None = None) -> Path:
    """Resolve the nearest ancestor with research_state.json, or fallback to lab root."""
    candidates = [start or Path.cwd(), Path(__file__).resolve().parent.parent]
    for base in candidates:
        cur = base.resolve()
        for p in (cur, *cur.parents):
            if (p / "research_state.json").is_file():
                return p
    return Path(__file__).resolve().parent.parent


def find_lab_root(start: Path | None = None) -> Path:
    """Resolve the shared lab root containing bin/ and shared libraries."""
    if start is not None:
        cur = start.resolve()
        for p in (cur, *cur.parents):
            if (p / "bin" / "_common.py").is_file():
                return p
        if cur.parent.name == "projects" and (cur.parent.parent / "research_state.json").is_file():
            return cur.parent.parent
        # Preserve isolated temp workspaces in tests
        return cur
    return _find_base_root(None) if (Path.cwd() / "bin" / "_common.py").is_file() else Path(__file__).resolve().parent.parent


def resolve_active_project(lab_root: Path) -> Path:
    """Return active projects/<slug> workspace when switched via env or .locks/active_project.txt."""
    slug = os.environ.get("CV_LAB_PROJECT", "").strip()
    if not slug:
        ptr = lab_root / ".locks" / "active_project.txt"
        if ptr.is_file():
            slug = ptr.read_text(encoding="utf-8", errors="replace").strip()
    if slug and slug not in ("default", "root", "."):
        cand = lab_root / "projects" / slug
        if (cand / "research_state.json").is_file():
            return cand
    return lab_root


def find_repo_root(start: Path | None = None) -> Path:
    """Resolve active project root (respecting switched projects/<slug> when start is None)."""
    if start is not None:
        return _find_base_root(start)
    base = _find_base_root(None)
    if (base / "bin" / "_common.py").is_file():
        return resolve_active_project(base)
    return base


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format."""
    return _dt.datetime.now(_dt.timezone.utc).replace(microsecond=0).isoformat()


def atomic_write_text(path: Path, text: str) -> None:
    """Atomically write UTF-8 text via a temporary file in the same directory."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(
        dir=str(path.parent), prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        os.replace(tmp_name, path)
    except BaseException:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def atomic_write_json(path: Path, data: Any) -> None:
    """Atomically write pretty-formatted JSON."""
    atomic_write_text(path, json.dumps(data, indent=2, ensure_ascii=False) + "\n")


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read valid JSON object lines from a JSONL file."""
    if not path.is_file():
        return []
    items: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            items.append(obj)
    return items


def append_jsonl(path: Path, record: dict[str, Any]) -> None:
    """Append a single JSON record to a JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


def run_git(
    root: Path,
    args: list[str],
    *,
    check: bool = False,
    timeout: float = 30.0,
) -> subprocess.CompletedProcess[str]:
    """Run a git command inside root with UTF-8 output capture."""
    proc = subprocess.run(
        ["git", *args],
        cwd=str(root),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
    )
    if check and proc.returncode != 0:
        raise RuntimeError(
            f"git {' '.join(args)} failed (rc={proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
        )
    return proc


def git_info(root: Path) -> dict[str, Any]:
    """Inspect current Git repository status cleanly without failing outside a repo."""
    info: dict[str, Any] = {
        "is_repo": False,
        "head": None,
        "branch": None,
        "dirty": False,
        "changed_files": [],
    }
    try:
        top = run_git(root, ["rev-parse", "--is-inside-work-tree"])
    except (FileNotFoundError, subprocess.SubprocessError):
        return info
    if top.returncode != 0 or top.stdout.strip().lower() != "true":
        return info

    info["is_repo"] = True
    head_p = run_git(root, ["rev-parse", "--short", "HEAD"])
    if head_p.returncode == 0:
        info["head"] = head_p.stdout.strip() or None
    br_p = run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"])
    if br_p.returncode == 0:
        info["branch"] = br_p.stdout.strip() or None
    st_p = run_git(root, ["status", "--porcelain"])
    if st_p.returncode == 0:
        changed = [line[3:].strip() for line in st_p.stdout.splitlines() if len(line) > 3]
        info["changed_files"] = changed
        info["dirty"] = len(changed) > 0
    return info


class CrossPlatformLock:
    """Exclusive file lock compatible with Windows (msvcrt) and Linux/macOS (fcntl)."""

    def __init__(self, lock_file: Path, timeout_sec: float = 1800.0, poll_sec: float = 0.25) -> None:
        self.lock_file = lock_file
        self.timeout_sec = timeout_sec
        self.poll_sec = poll_sec
        self._fh = None

    def _try_acquire(self) -> bool:
        assert self._fh is not None
        if os.name == "nt":
            try:
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_NBLCK, 1)
                return True
            except OSError:
                return False
        else:
            try:
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                return True
            except BlockingIOError:
                return False

    def _release(self) -> None:
        if self._fh is None:
            return
        try:
            if os.name == "nt":
                self._fh.seek(0)
                msvcrt.locking(self._fh.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
        finally:
            self._fh.close()
            self._fh = None

    def __enter__(self) -> "CrossPlatformLock":
        self.lock_file.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.lock_file, "a+b")
        if os.name == "nt" and self.lock_file.stat().st_size == 0:
            self._fh.write(b"\x00")
            self._fh.flush()

        deadline = time.monotonic() + self.timeout_sec
        while not self._try_acquire():
            if time.monotonic() >= deadline:
                self._fh.close()
                self._fh = None
                raise TimeoutError(
                    f"Timed out after {self.timeout_sec:.0f}s waiting for lock: {self.lock_file}"
                )
            time.sleep(self.poll_sec)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self._release()
