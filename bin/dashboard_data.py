"""Read-only dashboard history, comparison, evidence, GPU and connection diagnostics."""

from __future__ import annotations

import csv
import io
import json
import math
import mimetypes
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from _common import utc_now_iso


def iter_records(path: Path):
    if not path.is_file():
        return
    with path.open(encoding="utf-8", errors="replace") as reader:
        for line in reader:
            try:
                value = json.loads(line, parse_constant=lambda _: None)
                if isinstance(value, dict):
                    yield value
            except (ValueError, TypeError):
                continue


def finite(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def compare_run(run: dict[str, Any], baseline: dict[str, Any] | None, direction: str) -> dict[str, Any]:
    result: dict[str, Any] = {"baseline": None, "delta": None, "improvement": None, "improvement_pct": None, "costs": {}}
    if not baseline or run.get("metric_key") != baseline.get("metric_key") or not finite(run.get("metric_value")) or not finite(baseline.get("metric_value")):
        return result
    base = baseline["metric_value"]
    delta = run["metric_value"] - base
    gain = delta if direction == "maximize" else -delta
    result.update(baseline={k: baseline.get(k) for k in ("experiment", "metric_value", "history_id", "git_commit")},
                  delta=delta, improvement=gain, improvement_pct=100 * gain / abs(base) if base != 0 else None)
    for key in ("params_m", "flops_g", "epochs", "wall_sec"):
        candidate = run.get(key) if key == "wall_sec" else (run.get("metrics") or {}).get(key)
        reference = baseline.get(key) if key == "wall_sec" else (baseline.get("metrics") or {}).get(key)
        result["costs"][key] = {"value": candidate, "baseline": reference,
                                "ratio": candidate / reference if finite(candidate) and finite(reference) and reference != 0 else None}
    return result


def annotated_runs(root: Path, direction: str = "maximize"):
    baselines: dict[str, Any] = {}
    for index, original in enumerate(iter_records(root / "experiments/trajectory.jsonl")):
        run = {**original, "history_id": index}
        key = str(run.get("metric_key") or "")
        is_baseline = run.get("is_baseline") is True or run.get("experiment") == "baseline"
        valid = run.get("returncode") == 0 and finite(run.get("metric_value")) and not run.get("anomalies")
        if is_baseline and valid:
            baselines[key] = run
        run["comparison"] = compare_run(run, baselines.get(key), run.get("direction") or direction)
        yield run


def run_overview(root: Path, state: dict[str, Any]) -> dict[str, Any]:
    latest: deque[dict[str, Any]] = deque(maxlen=50)
    best: list[dict[str, Any]] = []
    kept_best: list[dict[str, Any]] = []
    summary = {"total": 0, "kept": 0, "discarded": 0, "failed": 0}
    for run in annotated_runs(root, state.get("direction", "maximize")):
        summary["total"] += 1
        summary["kept"] += run.get("decision") == "KEEP"
        summary["discarded"] += str(run.get("decision", "")).startswith("DISCARD")
        summary["failed"] += run.get("returncode") != 0 or bool(run.get("anomalies"))
        latest.append(run)
        if run.get("returncode") == 0 and not run.get("anomalies") and finite(run.get("metric_value")) and (not state.get("target_metric") or run.get("metric_key") == state["target_metric"]):
            best.append(run)
            best.sort(key=lambda r: r["metric_value"], reverse=state.get("direction") != "minimize")
            del best[10:]
            if run.get("decision") == "KEEP":
                kept_best.append(run)
                kept_best.sort(key=lambda r: r["metric_value"], reverse=state.get("direction") != "minimize")
                del kept_best[10:]
    return {"latest": list(latest), "leaderboard": best, "leaderboard_kept": kept_best, "summary": summary}


def history_page(root: Path, *, kind: str = "events", offset: int = 0, limit: int = 25,
                 query: str = "", status: str = "", source: str = "", direction: str = "maximize", until: int | None = None) -> dict[str, Any]:
    if kind not in ("events", "runs"):
        raise ValueError("Loại lịch sử không hợp lệ.")
    offset, limit = max(0, offset), max(1, min(100, limit))
    query = query.casefold()
    # Maintain only the requested window from the newest end, never load all event text.
    window: deque[dict[str, Any]] = deque(maxlen=offset + limit)
    count = 0
    cursor = 0
    rows = annotated_runs(root, direction) if kind == "runs" else iter_records(root / ".locks/live_events.jsonl")
    for index, row in enumerate(rows):
        if until is not None and index >= until:
            break
        cursor = index + 1
        if status and row.get("status" if kind == "events" else "decision") != status:
            continue
        if source and row.get("source", "legacy") != source:
            continue
        if query and query not in json.dumps(row, ensure_ascii=False).casefold():
            continue
        count += 1
        window.append({**row, "history_id": row.get("history_id", index)})
    newest = list(reversed(window))
    return {"kind": kind, "items": newest[offset:offset + limit], "total": count, "offset": offset, "limit": limit, "cursor": cursor}


TEXT_EXTENSIONS = {".md", ".txt", ".tex", ".bib", ".json", ".jsonl", ".log", ".csv", ".tsv", ".py"}
INLINE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".pdf": "application/pdf", ".html": "text/html; charset=utf-8"}
EVIDENCE_ROOTS = {"literature", "method", "experiments", "paper", "to_human", "src"}
EVIDENCE_FILES = {"findings.md", "research_log.md", "research_state.json"}


def evidence_path(root: Path, raw: str) -> Path:
    relative = Path(raw)
    if not raw or relative.is_absolute() or any(p.startswith(".") or ":" in p for p in relative.parts):
        raise ValueError("Đường dẫn bằng chứng không hợp lệ.")
    if relative.parts[0] not in EVIDENCE_ROOTS and raw not in EVIDENCE_FILES:
        raise ValueError("Tệp không thuộc vùng bằng chứng của dự án.")
    target = (root / relative).resolve()
    if not target.is_relative_to(root.resolve()) or target.suffix.lower() not in TEXT_EXTENSIONS | INLINE_TYPES.keys():
        raise ValueError("Loại tệp hoặc đường dẫn không được hỗ trợ.")
    if not target.is_file():
        raise FileNotFoundError("Chưa có tệp bằng chứng.")
    return target


def read_evidence(root: Path, raw: str, *, offset: int = 0, limit: int = 65536) -> dict[str, Any]:
    target = evidence_path(root, raw)
    size = target.stat().st_size
    media_type = INLINE_TYPES.get(target.suffix.lower())
    data: dict[str, Any] = {"path": raw, "size": size, "media_type": media_type, "offset": max(0, offset)}
    if media_type:
        return data
    offset, limit = max(0, offset), max(4, min(262144, limit))
    with target.open("rb") as reader:
        reader.seek(offset)
        chunk = reader.read(limit)
        # Avoid losing a multibyte Vietnamese character at a pagination boundary.
        if reader.tell() < size:
            for _ in range(3):
                try:
                    chunk.decode("utf-8")
                    break
                except UnicodeDecodeError as exc:
                    if exc.reason != "unexpected end of data":
                        break
                    chunk += reader.read(1)
        next_offset = reader.tell()
    return {**data, "text": chunk.decode("utf-8", "replace"), "next_offset": next_offset, "has_more": next_offset < size}


def evidence_page(root: Path, *, query: str = "", offset: int = 0, limit: int = 50) -> dict[str, Any]:
    files = [root / name for name in EVIDENCE_FILES]
    for folder in EVIDENCE_ROOTS:
        files.extend((root / folder).rglob("*"))
    paths = []
    for target in files:
        raw = target.relative_to(root).as_posix()
        if query.casefold() not in raw.casefold():
            continue
        try:
            evidence_path(root, raw)
            paths.append(raw)
        except (ValueError, FileNotFoundError, OSError):
            continue
    paths.sort()
    offset, limit = max(0, offset), min(100, max(1, limit))
    return {"items": paths[offset:offset + limit], "total": len(paths), "offset": offset, "limit": limit}


def tail_text(path: Path, lines: int = 120, max_bytes: int = 262144) -> str:
    with path.open("rb") as reader:
        reader.seek(0, 2)
        start = max(0, reader.tell() - max_bytes)
        reader.seek(start)
        raw = reader.read(max_bytes)
    if start:
        raw = raw.partition(b"\n")[2] or raw
    return "\n".join(raw.decode("utf-8", "replace").splitlines()[-lines:])


_gpu_lock = threading.Lock()
_gpu_cache: tuple[float, dict[str, Any]] = (0, {})


def gpu_snapshot(*, refresh: bool = False) -> dict[str, Any]:
    global _gpu_cache
    with _gpu_lock:
        if not refresh and time.monotonic() - _gpu_cache[0] < 5:
            return _gpu_cache[1]
        result: dict[str, Any] = {"available": False, "devices": [], "ts": utc_now_iso()}
        executable = shutil.which("nvidia-smi")
        if not executable:
            result["message"] = "Không tìm thấy nvidia-smi; chưa có số liệu GPU NVIDIA."
        else:
            try:
                proc = subprocess.run([executable, "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,temperature.gpu", "--format=csv,noheader,nounits"],
                                      capture_output=True, text=True, timeout=3, encoding="utf-8", errors="replace")
                if proc.returncode:
                    raise RuntimeError(proc.stderr.strip() or f"nvidia-smi: rc={proc.returncode}")
                def number(value: str) -> float | None:
                    try:
                        parsed = float(value.strip())
                        return parsed if math.isfinite(parsed) else None
                    except ValueError:
                        return None
                for row in csv.reader(io.StringIO(proc.stdout)):
                    if len(row) == 6:
                        result["devices"].append(dict(zip(("index", "name", "utilization_pct", "memory_used_mib", "memory_total_mib", "temperature_c"),
                                                         (row[0].strip(), row[1].strip(), *(number(v) for v in row[2:])))))
                result["available"] = bool(result["devices"])
                result["message"] = "Số liệu trên máy đang phục vụ dashboard, dùng chung toàn GPU." if result["available"] else "Không có GPU NVIDIA được báo cáo."
            except (OSError, subprocess.SubprocessError, RuntimeError) as exc:
                result["message"] = f"Không đọc được GPU: {exc}"
        _gpu_cache = time.monotonic(), result
        return result


def connection_snapshot(root: Path, fleet: dict[str, Any], *, probe: bool = False) -> list[dict[str, Any]]:
    result = []
    for source, executable, config in (
        ("claude", "claude", ".claude/settings.json"), ("codex", "codex", None),
        ("antigravity", "agy", ".agents/hooks.json"), ("harness", "python", None),
    ):
        path = shutil.which(executable)
        members = [v for v in fleet.get("instance_list", []) if v.get("source") == source]
        latest = max((str(v.get("last_seen") or "") for v in members), default="")
        info = {"source": source, "runtime_found": bool(path), "hook_configured": (root / config).is_file() if config else None,
                "last_seen": latest or None, "instances": len(members), "alive": sum(v.get("health") == "alive" for v in members),
                "activity": sum(v.get("health") == "activity" for v in members), "tested_at": utc_now_iso() if probe else None}
        if probe and path:
            try:
                check = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=3, encoding="utf-8", errors="replace")
                info.update(version=(check.stdout or check.stderr).strip()[:250], runtime_ok=check.returncode == 0)
            except (OSError, subprocess.SubprocessError) as exc:
                info.update(runtime_ok=False, error=str(exc))
        result.append(info)
    return result
