"""Read-only dashboard history, comparison, evidence, GPU and connection diagnostics."""

from __future__ import annotations

import csv
import io
import json
import math
import os
import shutil
import subprocess
import threading
import time
from collections import deque
from pathlib import Path
from typing import Any

from _common import find_lab_root, utc_now_iso
from live_events import parse_apply_patch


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
    by_id: dict[str, Any] = {}
    for index, original in enumerate(iter_records(root / "experiments/trajectory.jsonl")):
        run = {**original, "history_id": index}
        key = str(run.get("metric_key") or "")
        is_baseline = run.get("is_baseline") is True or run.get("experiment") == "baseline"
        valid = run.get("returncode") == 0 and finite(run.get("metric_value")) and not run.get("anomalies")
        if is_baseline and valid:
            baselines[key] = run
            if run.get('run_id'):
                by_id[run['run_id']] = run
        baseline_id = run.get('baseline_run_id')
        reference = by_id.get(baseline_id) if baseline_id else baselines.get(key)
        run["comparison"] = compare_run(run, reference, run.get("direction") or direction)
        run['comparison']['pairing'] = 'declared' if baseline_id and reference else 'missing_declared_baseline' if baseline_id else 'latest_compatible'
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
    lab = find_lab_root(root)
    for source, executable, config in (
        ("claude", "claude", ".claude/settings.json"), ("codex", "codex", ".codex/hooks.json"),
        ("antigravity", "agy", ".agents/hooks.json"), ("harness", "python", None),
    ):
        path = shutil.which(executable)
        members = [v for v in fleet.get("instance_list", []) if v.get("source") == source]
        latest = max((str(v.get("last_seen") or "") for v in members), default="")
        configured = ((root / config).is_file() or (lab / config).is_file()) if config else None
        info = {"source": source, "runtime_found": bool(path), "hook_configured": configured,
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


def _clip(text: Any, limit: int = 2400) -> str:
    s = str(text or "")
    return s if len(s) <= limit else s[: limit - 15] + "\n...[truncated]"


def _safe_transcript_path(raw: str, root: Path, *, extra_roots: tuple[Path, ...] = ()) -> Path | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        resolved = Path(text).expanduser().resolve()
    except OSError:
        return None
    if resolved.suffix.lower() not in (".jsonl", ".json") or not resolved.is_file():
        return None
    allowed_roots = [root.resolve()]
    home = Path.home()
    for folder in (Path(".claude"), Path(".gemini"), Path(".codex") / "sessions"):
        try:
            allowed_roots.append((home / folder).resolve())
        except OSError:
            pass
    for extra in extra_roots:
        try:
            allowed_roots.append(extra.resolve())
        except OSError:
            pass
    return resolved if any(resolved.is_relative_to(base) for base in allowed_roots) else None


def _same_workspace_dir(raw_cwd: Any, root: Path) -> bool:
    text = str(raw_cwd or "").strip()
    if not text:
        return False
    try:
        cand = os.path.normcase(str(Path(text).resolve()))
        target = os.path.normcase(str(root.resolve()))
    except OSError:
        return False
    return cand == target


def _probe_external_rollout(path: Path, root: Path, *, kind: str) -> dict[str, Any] | None:
    cwd = ""
    sid = ""
    model = ""
    max_lines = 25 if kind == "codex" else 40
    lines_after_cwd = 0
    try:
        with path.open("r", encoding="utf-8", errors="replace") as reader:
            for idx, line in enumerate(reader):
                if idx >= max_lines:
                    break
                if not line.strip():
                    continue
                try:
                    row = json.loads(line, parse_constant=lambda _: None)
                except (ValueError, TypeError):
                    continue
                if not isinstance(row, dict):
                    continue
                if kind == "codex":
                    rt = str(row.get("type") or "")
                    pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
                    if rt == "session_meta":
                        cwd = cwd or str(pl.get("cwd") or "")
                        sid = sid or str(pl.get("session_id") or pl.get("id") or "")
                    elif rt == "turn_context":
                        cwd = cwd or str(pl.get("cwd") or "")
                        model = model or str(pl.get("model") or "")
                else:
                    if not cwd and row.get("cwd"):
                        cwd = str(row.get("cwd") or "")
                    if not sid and (row.get("sessionId") or row.get("session_id")):
                        sid = str(row.get("sessionId") or row.get("session_id") or "")
                    msg = row.get("message") if isinstance(row.get("message"), dict) else {}
                    model = model or str(msg.get("model") or row.get("model") or row.get("requestedModel") or "")
                if cwd:
                    if not _same_workspace_dir(cwd, root):
                        return None
                    lines_after_cwd += 1
                    if model or lines_after_cwd >= 12:
                        break
    except OSError:
        return None
    if not _same_workspace_dir(cwd, root):
        return None
    try:
        st = path.stat()
    except OSError:
        return None
    age = max(0.0, time.time() - st.st_mtime)
    resolved_sid = sid or path.stem
    return {
        "key": f"ext:{kind}:{resolved_sid[:24]}",
        "source": "codex" if kind == "codex" else "claude",
        "agent": "codex-reviewer" if kind == "codex" else "coordinator",
        "session_id": resolved_sid,
        "instance_id": path.name,
        "model": model,
        "task": ("Phiên Codex CLI cục bộ" if kind == "codex" else "Phiên Claude Code cục bộ") + f" ({path.name})",
        "status": "RUNNING" if age < 90 else "IDLE",
        "health": "activity" if age < 90 else "stale",
        "last_seen": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(st.st_mtime)),
        "transcript_path": str(path),
        "external": True,
    }


def _discover_external_sessions(
    root: Path,
    *,
    agent: str = "",
    codex_dir: Path | None = None,
    claude_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Find external Codex/Claude CLI transcripts matching this project's working directory."""
    found: list[dict[str, Any]] = []
    scans: list[tuple[str, Path, str]] = []
    if agent in ("", "codex-reviewer", "critic-gate"):
        c_dir = codex_dir if codex_dir is not None else (Path.home() / ".codex" / "sessions")
        scans.append(("codex", c_dir, "*.jsonl"))
    if agent in ("", "coordinator"):
        cl_dir = claude_dir if claude_dir is not None else (Path.home() / ".claude" / "projects")
        scans.append(("claude", cl_dir, "*/*.jsonl"))

    for kind, base_dir, pattern in scans:
        if not base_dir.is_dir():
            continue
        try:
            candidates = sorted(
                (p for p in (base_dir.rglob(pattern) if kind == "codex" else base_dir.glob(pattern)) if p.is_file()),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )[:30]
        except OSError:
            continue
        matched_kind = 0
        for p in candidates:
            info = _probe_external_rollout(p, root, kind=kind)
            if info is not None:
                if kind == "codex" and agent == "critic-gate":
                    info["agent"] = "critic-gate"
                found.append(info)
                matched_kind += 1
                if matched_kind >= 4:
                    break
    return found


def _append_turn(out: list[dict[str, Any]], item: dict[str, Any], recent: deque[tuple[str, str]] | None = None) -> None:
    role = str(item.get("role") or "")
    text = str(item.get("text") or "").strip()
    if not text:
        return
    if recent is not None and role in ("user", "assistant", "thinking"):
        sig = (role, text)
        if sig in recent:
            return
        recent.append(sig)
    out.append(item)


def _extract_patch_payload(raw_args: Any) -> str:
    if isinstance(raw_args, dict):
        return str(raw_args.get("input") or raw_args.get("patch") or raw_args.get("raw") or "")
    text = str(raw_args or "")
    if "*** " in text:
        return text
    if text.lstrip().startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return str(obj.get("input") or obj.get("patch") or "")
        except (ValueError, TypeError):
            pass
    return ""


def _extract_content_blocks(
    blocks: Any,
    *,
    ts: str,
    role: str,
    out: list[dict[str, Any]],
    model: str = "",
    recent: deque[tuple[str, str]] | None = None,
) -> None:
    def _with_model(rec: dict[str, Any]) -> dict[str, Any]:
        if model and rec.get("role") in ("assistant", "thinking"):
            rec["model"] = model
        return rec

    if isinstance(blocks, str):
        if blocks.strip():
            _append_turn(out, _with_model({"ts": ts, "role": role, "text": _clip(blocks, 2800), "source": "transcript"}), recent)
        return
    if not isinstance(blocks, list):
        return
    for item in blocks:
        if isinstance(item, str) and item.strip():
            _append_turn(out, _with_model({"ts": ts, "role": role, "text": _clip(item, 2800), "source": "transcript"}), recent)
            continue
        if not isinstance(item, dict):
            continue
        btype = str(item.get("type") or "").lower()
        if btype == "tool_result":
            continue
        if btype == "thinking" or "thinking" in item:
            txt = item.get("thinking") or item.get("text") or ""
            if str(txt).strip():
                _append_turn(out, _with_model({"ts": ts, "role": "thinking", "text": _clip(txt, 2800), "source": "transcript"}), recent)
        elif btype == "text" or "text" in item:
            txt = item.get("text") or ""
            if str(txt).strip():
                _append_turn(out, _with_model({"ts": ts, "role": role, "text": _clip(txt, 2800), "source": "transcript"}), recent)
        elif btype in ("tool_use", "tooluse", "function_call") or "toolCall" in item:
            tc = item.get("toolCall") if isinstance(item.get("toolCall"), dict) else item
            name = str(tc.get("name") or "")
            args = tc.get("input") if "input" in tc else tc.get("args")
            if name:
                out.append({"ts": ts, "role": "tool", "tool": name, "text": _clip(json.dumps(args, ensure_ascii=False) if isinstance(args, (dict, list)) else args, 1200), "source": "transcript"})


def _parse_transcript_turns(path: Path, *, limit: int = 36) -> list[dict[str, Any]]:
    try:
        with path.open("rb") as reader:
            reader.seek(0, 2)
            start = max(0, reader.tell() - 524288)
            reader.seek(start)
            raw = reader.read(524288)
    except OSError:
        return []
    if start:
        raw = raw.partition(b"\n")[2] or raw
    turns: list[dict[str, Any]] = []
    current_model = ""
    recent: deque[tuple[str, str]] = deque(maxlen=12)
    for line in raw.decode("utf-8", "replace").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line, parse_constant=lambda _: None)
        except (ValueError, TypeError):
            continue
        if not isinstance(row, dict):
            continue
        ts = str(row.get("created_at") or row.get("timestamp") or row.get("ts") or "")
        row_raw = str(row.get("type") or "").strip()
        row_type = row_raw.upper()
        row_lower = row_raw.lower()
        if row_type in ("GENERIC", "SYSTEM_MESSAGE", "CHECKPOINT") or row_lower in (
            "mode", "permission-mode", "session-owner", "atis-latch",
            "file-history-snapshot", "attachment", "progress",
            "session_meta", "world_state", "token_usage_record", "compacted", "additional_tools",
        ):
            continue
        if row_lower == "turn_context":
            pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            if isinstance(pl.get("model"), str) and pl["model"].strip():
                current_model = pl["model"].strip()
            continue
        if row_lower == "event_msg":
            pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            pt = str(pl.get("type") or "")
            if pt == "task_complete":
                last_msg = str(pl.get("last_agent_message") or "").strip()
                if last_msg:
                    rec = {"ts": ts, "role": "assistant", "text": _clip(last_msg, 2800), "source": "transcript"}
                    if current_model:
                        rec["model"] = current_model
                    _append_turn(turns, rec, recent)
            elif pt == "item_completed" and isinstance(pl.get("item"), dict):
                it = pl["item"]
                it_type = str(it.get("type") or "")
                if it_type == "UserMessage":
                    _extract_content_blocks(it.get("content"), ts=ts, role="user", out=turns, recent=recent)
                elif it_type == "AgentMessage":
                    _extract_content_blocks(it.get("content"), ts=ts, role="assistant", out=turns, model=current_model, recent=recent)
            elif pt in ("user_message", "agent_message", "agent_reasoning"):
                mtxt = str(pl.get("message") or pl.get("text") or "").strip()
                if mtxt:
                    mrole = "user" if pt == "user_message" else ("thinking" if pt == "agent_reasoning" else "assistant")
                    rec = {"ts": ts, "role": mrole, "text": _clip(mtxt, 2800), "source": "transcript"}
                    if current_model and mrole in ("assistant", "thinking"):
                        rec["model"] = current_model
                    _append_turn(turns, rec, recent)
            continue
        if row_lower == "response_item":
            pl = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            pt = str(pl.get("type") or "")
            if pt == "reasoning":
                parts: list[str] = []
                for s in pl.get("summary") or []:
                    stxt = s.get("text") if isinstance(s, dict) else s
                    if isinstance(stxt, str) and stxt.strip():
                        parts.append(stxt.strip())
                if not parts and isinstance(pl.get("content"), list):
                    for c in pl["content"]:
                        ctxt = c.get("text") if isinstance(c, dict) else c
                        if isinstance(ctxt, str) and ctxt.strip():
                            parts.append(ctxt.strip())
                if parts:
                    rec = {"ts": ts, "role": "thinking", "text": _clip("\n".join(parts), 2800), "source": "transcript"}
                    if current_model:
                        rec["model"] = current_model
                    _append_turn(turns, rec, recent)
            elif pt == "message":
                mrole = str(pl.get("role") or "").lower()
                if mrole in ("user", "assistant"):
                    _extract_content_blocks(
                        pl.get("content"),
                        ts=ts,
                        role=mrole,
                        out=turns,
                        model=current_model if mrole == "assistant" else "",
                        recent=recent,
                    )
            elif pt in ("function_call", "custom_tool_call"):
                tname = str(pl.get("name") or "")
                raw_args = pl.get("arguments") if "arguments" in pl else pl.get("input")
                if tname:
                    arg_txt = json.dumps(raw_args, ensure_ascii=False) if isinstance(raw_args, (dict, list)) else str(raw_args or "")
                    turns.append({"ts": ts, "role": "tool", "tool": tname, "text": _clip(arg_txt, 800), "source": "transcript"})
                    if tname == "apply_patch":
                        patch_raw = _extract_patch_payload(raw_args)
                        for fdiff in parse_apply_patch(patch_raw):
                            turns.append({
                                "ts": ts,
                                "role": "diff",
                                "tool": "apply_patch",
                                "file": fdiff["file"],
                                "is_write": fdiff["is_write"],
                                "hunks": fdiff["hunks"],
                                "source": "transcript",
                            })
            continue
        if row_type == "PLANNER_RESPONSE":
            model = str(row.get("model") or "")
            thinking = str(row.get("thinking") or "").strip()
            if thinking:
                _append_turn(turns, {"ts": ts, "role": "thinking", "text": _clip(thinking, 2800), "model": model, "source": "transcript"}, recent)
            raw_content = row.get("content")
            if isinstance(raw_content, list):
                txt = "\n".join(str(x).strip() for x in raw_content if isinstance(x, str) and str(x).strip())
                if txt:
                    _append_turn(turns, {"ts": ts, "role": "assistant", "text": _clip(txt, 2800), "model": model, "source": "transcript"}, recent)
            elif isinstance(raw_content, str) and raw_content.strip():
                _append_turn(turns, {"ts": ts, "role": "assistant", "text": _clip(raw_content, 2800), "model": model, "source": "transcript"}, recent)
            for tc in row.get("tool_calls") or []:
                if isinstance(tc, dict) and tc.get("name"):
                    args = tc.get("args") if "args" in tc else tc.get("arguments_json")
                    arg_txt = json.dumps(args, ensure_ascii=False) if isinstance(args, (dict, list)) else str(args or "")
                    turns.append({"ts": ts, "role": "tool", "tool": str(tc["name"]), "text": _clip(arg_txt, 800), "source": "transcript"})
            continue
        if row_type == "USER_INPUT":
            raw_content = row.get("content")
            if isinstance(raw_content, list):
                txt = "\n".join(str(x).strip() for x in raw_content if isinstance(x, str) and str(x).strip())
                if txt:
                    _append_turn(turns, {"ts": ts, "role": "user", "text": _clip(txt, 2800), "source": "transcript"}, recent)
            else:
                _extract_content_blocks(raw_content, ts=ts, role="user", out=turns, recent=recent)
            continue

        msg = row.get("message") if isinstance(row.get("message"), dict) else row
        row_model = str(msg.get("model") or row.get("model") or row.get("requestedModel") or "")
        role = str(msg.get("role") or row.get("type") or "assistant").lower()
        if role not in ("user", "assistant", "thinking", "system", "model"):
            role = "assistant"
        if role == "model":
            role = "assistant"
        if isinstance(msg.get("thinking"), str) and msg["thinking"].strip():
            rec = {"ts": ts, "role": "thinking", "text": _clip(msg["thinking"], 2800), "source": "transcript"}
            if row_model:
                rec["model"] = row_model
            _append_turn(turns, rec, recent)
        content = msg.get("content") if "content" in msg else (msg.get("parts") if "parts" in msg else msg.get("text"))
        _extract_content_blocks(content, ts=ts, role=role, out=turns, model=row_model, recent=recent)
    return turns[-max(limit * 3, 60):]


def _git_working_diff(root: Path, touched: list[str] | None = None, *, limit: int = 8) -> list[dict[str, Any]]:
    if not (root / ".git").exists():
        return []
    rel_paths: list[str] = []
    r_res = root.resolve()
    for raw in (touched or []):
        if not raw:
            continue
        try:
            p = Path(raw)
            if not p.is_absolute():
                p = root / p
            res = p.resolve()
            if res.is_relative_to(r_res):
                rel = res.relative_to(r_res).as_posix()
                if not rel.startswith(".locks/") and rel not in rel_paths:
                    rel_paths.append(rel)
        except OSError:
            continue
    cmd = ["git", "-C", str(root), "diff", "--no-ext-diff", "-U3"]
    if rel_paths:
        cmd.extend(["--", *rel_paths[:limit]])
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=2.5, encoding="utf-8", errors="replace")
    except (OSError, subprocess.SubprocessError):
        return []
    if proc.returncode != 0 or not proc.stdout.strip():
        return []
    chunks = proc.stdout.split("\ndiff --git ")
    out: list[dict[str, Any]] = []
    for idx, chunk in enumerate(chunks):
        block = chunk if idx == 0 else "diff --git " + chunk
        lines = block.splitlines()
        if not lines:
            continue
        header = lines[0]
        fname = header.split(" b/")[-1].strip() if " b/" in header else header.replace("diff --git ", "")
        if fname.startswith(".locks/"):
            continue
        out.append({"file": fname[:260], "patch": _clip("\n".join(lines), 5000)})
        if len(out) >= limit:
            break
    return out


def _collect_debate_comms(root: Path, target_agent: str, *, limit: int = 12) -> list[dict[str, Any]]:
    participants = {
        "coordinator": ("method", "paper", "gap"),
        "critic-gate": ("method", "paper", "gap"),
        "codex-reviewer": ("method", "paper", "gap"),
        "method-theorist": ("method",),
        "paper-writer": ("paper",),
        "paper-analyst": ("gap",),
        "lit-reviewer": ("gap",),
    }
    scopes = participants.get(target_agent, ())
    items: list[dict[str, Any]] = []
    for scope, folder in (("method", "method/debate"), ("paper", "paper/debate"), ("gap", "literature/debate")):
        if scope not in scopes:
            continue
        ddir = root / folder
        if not ddir.is_dir():
            continue
        for md in sorted(ddir.glob("round_*.md"))[-limit:]:
            is_critic = "critic" in md.name
            try:
                preview = _clip(md.read_text(encoding="utf-8", errors="replace"), 1800)
                ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(md.stat().st_mtime))
            except OSError:
                continue
            items.append({
                "ts": ts,
                "direction": "debate",
                "from_agent": "codex-reviewer" if is_critic else target_agent,
                "to_agent": target_agent if is_critic else "critic-gate",
                "tool": "debate",
                "title": md.relative_to(root).as_posix(),
                "body": preview,
                "file": md.relative_to(root).as_posix(),
            })
    handoff = root / ".locks" / "next_prompt.md"
    if target_agent in ("coordinator", "antigravity") and handoff.is_file():
        try:
            body = _clip(handoff.read_text(encoding="utf-8", errors="replace"), 1800)
            ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(handoff.stat().st_mtime))
            items.append({
                "ts": ts,
                "direction": "dispatch",
                "from_agent": "coordinator",
                "to_agent": "antigravity",
                "tool": "next_prompt.md",
                "title": "Prompt bàn giao (.locks/next_prompt.md)",
                "body": body,
            })
        except OSError:
            pass
    return items


def inspect_agent(
    root: Path,
    fleet: dict[str, Any],
    *,
    agent: str = "",
    key: str = "",
    session_id: str = "",
    limit: int = 40,
    codex_dir: Path | None = None,
    claude_dir: Path | None = None,
) -> dict[str, Any]:
    """Return full agent trace inspection: reasoning, tool edits/diffs, comms, and logs."""
    limit = max(1, min(100, limit))
    all_instances = list(fleet.get("instance_list") or [])
    if key:
        matched = [dict(i) for i in all_instances if i.get("key") == key]
    elif agent:
        matched = [dict(i) for i in all_instances if i.get("agent") == agent and (not session_id or i.get("session_id") == session_id)]
    else:
        matched = [dict(i) for i in all_instances if not session_id or i.get("session_id") == session_id]

    target_agent = agent or (str(matched[0].get("agent")) if matched else "coordinator")
    ext_candidates = _discover_external_sessions(root, agent=agent, codex_dir=codex_dir, claude_dir=claude_dir)
    if key:
        if matched:
            m_sids = {str(m.get("session_id")) for m in matched if m.get("session_id")}
            ext_filtered = [e for e in ext_candidates if e.get("session_id") in m_sids]
        else:
            ext_filtered = [e for e in ext_candidates if e.get("key") == key]
    elif session_id:
        ext_filtered = [e for e in ext_candidates if e.get("session_id") == session_id]
    else:
        ext_filtered = ext_candidates

    known_sids = {str(i.get("session_id")) for i in matched if i.get("session_id")}
    known_tpaths: set[str] = set()
    for i in matched:
        tp = str(i.get("transcript_path") or "").strip()
        if tp:
            try:
                known_tpaths.add(os.path.normcase(str(Path(tp).resolve())))
            except OSError:
                pass
    for ext in ext_filtered:
        e_sid = str(ext.get("session_id") or "")
        e_tp = ""
        try:
            e_tp = os.path.normcase(str(Path(str(ext.get("transcript_path") or "")).resolve()))
        except OSError:
            pass
        if (e_sid and e_sid in known_sids) or (e_tp and e_tp in known_tpaths):
            for existing in matched:
                ex_tp = str(existing.get("transcript_path") or "")
                same_tp = False
                if e_tp and ex_tp:
                    try:
                        same_tp = os.path.normcase(str(Path(ex_tp).resolve())) == e_tp
                    except OSError:
                        pass
                if (e_sid and existing.get("session_id") == e_sid) or same_tp:
                    if not existing.get("model") and ext.get("model"):
                        existing["model"] = ext["model"]
                    if not existing.get("transcript_path") and ext.get("transcript_path"):
                        existing["transcript_path"] = ext["transcript_path"]
            continue
        matched.append(ext)

    if not agent and matched:
        target_agent = str(matched[0].get("agent") or target_agent)
    seat = dict((fleet.get("seats") or {}).get(target_agent, {"id": target_agent, "status": "IDLE"}))
    if not seat.get("model"):
        seat_model = next((str(m.get("model")) for m in matched if m.get("model")), "")
        if seat_model:
            seat["model"] = seat_model
    if seat.get("status") == "IDLE" and any(m.get("status") == "RUNNING" for m in matched):
        seat["status"] = "RUNNING"

    matched_keys = {str(i.get("key")) for i in matched if i.get("key")}
    if key:
        matched_keys.add(key)
    traces_dir = root / ".locks" / "agent_traces"
    trace_files: list[Path] = []
    if traces_dir.is_dir():
        candidates = sorted(traces_dir.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)[:60]
        trace_files = candidates

    reasoning: list[dict[str, Any]] = []
    diffs: list[dict[str, Any]] = []
    comms: list[dict[str, Any]] = []
    tools: list[dict[str, Any]] = []
    touched_files: list[str] = []

    unscoped = not (key or session_id)
    for tf in trace_files:
        is_direct = (tf.stem in matched_keys) if (key or matched_keys) else False
        for rec in iter_records(tf):
            r_agent = str(rec.get("agent") or "")
            r_key = str(rec.get("instance_key") or tf.stem)
            belongs_self = (r_key in matched_keys) or (unscoped and r_agent == target_agent)
            kind = str(rec.get("kind") or "")
            is_comm_link = kind == "comm" and unscoped and (rec.get("from_agent") == target_agent or rec.get("to_agent") == target_agent)
            if not (is_direct or belongs_self or is_comm_link):
                continue
            if kind == "reasoning":
                reasoning.append(rec)
            elif kind == "diff" and (is_direct or belongs_self):
                diffs.append(rec)
                if rec.get("file"):
                    touched_files.append(str(rec["file"]))
            elif kind == "comm":
                comms.append(rec)
            elif kind == "tool" and (is_direct or belongs_self):
                tools.append(rec)

    raw_transcripts: list[str] = []
    for src_obj in (matched if not unscoped else [*matched, seat]):
        tp = str((src_obj or {}).get("transcript_path") or "").strip()
        if tp and tp not in raw_transcripts:
            raw_transcripts.append(tp)
    valid_transcripts: list[Path] = []
    transcript_reasoning: list[dict[str, Any]] = []
    transcript_tools: list[dict[str, Any]] = []
    transcript_diffs: list[dict[str, Any]] = []
    extra_roots = tuple(p for p in (codex_dir, claude_dir) if p is not None)
    for raw_tp in raw_transcripts[:4]:
        safe_tp = _safe_transcript_path(raw_tp, root, extra_roots=extra_roots)
        if safe_tp is not None:
            valid_transcripts.append(safe_tp)
            for turn in _parse_transcript_turns(safe_tp, limit=limit):
                trole = turn.get("role")
                if trole == "tool":
                    transcript_tools.append({
                        "ts": turn.get("ts") or "",
                        "ev": "Transcript",
                        "tool": turn.get("tool") or "tool",
                        "summary": turn.get("tool") or "",
                        "args_preview": turn.get("text") or "",
                    })
                elif trole == "diff":
                    transcript_diffs.append({
                        "ts": turn.get("ts") or "",
                        "tool": turn.get("tool") or "apply_patch",
                        "file": turn.get("file") or "",
                        "is_write": bool(turn.get("is_write")),
                        "hunks": turn.get("hunks") or [],
                        "source": "transcript",
                    })
                    if turn.get("file"):
                        touched_files.append(str(turn["file"]))
                else:
                    transcript_reasoning.append(turn)

    merged_reasoning: list[dict[str, Any]] = []
    seen_prompt_texts: set[str] = set()
    prev_sig: tuple[str, str] | None = None
    for item in transcript_reasoning + reasoning:
        role_k = str(item.get("role") or "")
        txt_k = str(item.get("text") or "").strip()
        if not txt_k or txt_k == "Antigravity reasoning":
            continue
        sig = (role_k, txt_k)
        if sig == prev_sig:
            continue
        if role_k == "user":
            if txt_k in seen_prompt_texts:
                continue
            seen_prompt_texts.add(txt_k)
        prev_sig = sig
        merged_reasoning.append(item)
    merged_reasoning.sort(key=lambda r: str(r.get("ts") or ""))
    all_reasoning = merged_reasoning[-limit:]
    merged_tools = tools if tools else transcript_tools
    merged_diffs: list[dict[str, Any]] = []
    seen_diff_sigs: set[tuple[str, str]] = set()
    for d in diffs + transcript_diffs:
        dsig = (str(d.get("file") or ""), json.dumps(d.get("hunks") or [], sort_keys=True))
        if dsig in seen_diff_sigs:
            continue
        seen_diff_sigs.add(dsig)
        merged_diffs.append(d)

    matching_events: list[dict[str, Any]] = []
    comm_event_types = {"SubagentDispatch", "StageDispatch", "StageFinish", "AntigravityHandoff"}
    ev_tail: deque[dict[str, Any]] = deque(maxlen=limit)
    for rec in iter_records(root / ".locks" / "live_events.jsonl"):
        r_agent = str(rec.get("agent") or "")
        r_key = str(rec.get("instance_key") or "")
        if key and r_key != key:
            continue
        if not key and agent and r_agent != target_agent and not (rec.get("event_type") in comm_event_types and target_agent in ("coordinator", "antigravity")):
            continue
        ev_tail.append(rec)
    matching_events = list(ev_tail)[::-1]

    for ev in reversed(matching_events):
        et = str(ev.get("event_type") or "")
        if et in ("StageDispatch", "StageFinish", "AntigravityHandoff"):
            comms.append({
                "ts": ev.get("ts") or "",
                "direction": "handoff",
                "from_agent": "coordinator" if et != "StageFinish" else ev.get("agent"),
                "to_agent": ev.get("agent") if et != "StageFinish" else "coordinator",
                "tool": et,
                "title": ev.get("task") or et,
                "body": ev.get("detail") or "",
            })

    comms.extend(_collect_debate_comms(root, target_agent, limit=10))
    comms_sorted = sorted(comms, key=lambda c: str(c.get("ts") or ""), reverse=True)[:limit]

    logs: list[dict[str, Any]] = []
    logs_dir = root / ".locks" / "agent_logs"
    for inst in matched[:6]:
        ikey = str(inst.get("key") or "")
        lp = logs_dir / f"{ikey}.log"
        if lp.is_file():
            logs.append({
                "label": f"{inst.get('source', 'cli')} · {inst.get('session_id', '')[:12]}",
                "path": lp.relative_to(root).as_posix(),
                "text": tail_text(lp, 120),
            })
    if target_agent == "experiment-coder" and (root / "experiments").is_dir():
        exp_logs = sorted((root / "experiments").glob("*/run.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        for ep in exp_logs[:2]:
            logs.append({
                "label": f"Thí nghiệm · {ep.parent.name}",
                "path": ep.relative_to(root).as_posix(),
                "text": tail_text(ep, 120),
            })

    git_diffs = _git_working_diff(root, touched_files) if not key or touched_files else []
    return {
        "agent": target_agent,
        "key": key,
        "session_id": session_id,
        "seat": seat,
        "instances": matched,
        "reasoning": all_reasoning,
        "tools": merged_tools[-limit:][::-1],
        "diffs": merged_diffs[-limit:][::-1],
        "git_diffs": git_diffs,
        "comms": comms_sorted,
        "logs": logs,
        "events": matching_events,
        "transcripts": [str(p.name) for p in valid_transcripts],
        "demo": False,
    }


def demo_agent_inspector(agent: str = "method-theorist") -> dict[str, Any]:
    """Synthetic read-only sample payload for Agent Inspector UI preview (zero disk I/O)."""
    aid = agent or "method-theorist"
    ts = utc_now_iso()
    return {
        "agent": aid,
        "key": "demo-instance",
        "session_id": "demo-session",
        "seat": {"id": aid, "status": "RUNNING", "task": "Mô phỏng: xây dựng & kiểm chứng công thức"},
        "instances": [{
            "key": "demo-instance", "agent": aid, "source": "antigravity" if aid == "antigravity" else ("codex" if "codex" in aid else "claude"),
            "session_id": "demo-session", "instance_id": "worker-1", "status": "RUNNING", "health": "alive",
            "task": "Mô phỏng suy luận, sửa code & giao tiếp", "last_seen": ts, "model": "claude-opus / gpt-5-codex",
        }],
        "reasoning": [
            {"ts": ts, "role": "user", "source": "hook", "text": "Kiểm tra điều kiện biên mẫu số bằng 0 trong adaptive IoU loss và cập nhật src/loss.py."},
            {"ts": ts, "role": "thinking", "source": "transcript", "text": "Khi diện tích union(B_pred, B_gt) tiến tới 0 ở degenerate bbox, gradient dL/d(box) bùng nổ nếu chỉ cộng eps=1e-7 trước pow(gamma).\nGiải pháp: clamp cả tử và mẫu bằng eps=1e-6 và detached scale factor."},
            {"ts": ts, "role": "assistant", "source": "transcript", "text": "Đã bổ sung clamp(min=1e-6) và tách gradient ở trọng số biên, chuẩn bị bàn giao Codex CLI phản biện D1-D6."},
        ],
        "diffs": [{
            "ts": ts, "tool": "Edit", "file": "src/loss.py",
            "hunks": [{"old": "iou = inter / (union + 1e-7)\nloss = (1.0 - iou) ** gamma", "new": "iou = inter.clamp(min=0.0) / union.clamp(min=1e-6)\nscale = (1.0 - iou.detach()).clamp(min=1e-4) ** gamma\nloss = scale * (1.0 - iou)"}],
        }],
        "git_diffs": [],
        "comms": [
            {"ts": ts, "direction": "dispatch", "from_agent": "coordinator", "to_agent": aid, "tool": "Agent",
             "title": "Thiết kế hàm mất mát bất biến tỷ lệ & chứng minh bị chặn",
             "body": "Nhiệm vụ: kiểm tra điều kiện degenerate box và viết bản đề xuất vào method/proposal.md."},
            {"ts": ts, "direction": "reply", "from_agent": aid, "to_agent": "critic-gate", "tool": "SubagentStop",
             "title": "Hoàn tất phương pháp · gửi phản biện D1-D6",
             "body": "Đã hoàn thành chứng minh Bổ đề 1 về gradient boundedness và sửa src/loss.py. Chuyển Codex CLI kiểm toán."},
        ],
        "tools": [
            {"ts": ts, "tool": "Bash", "summary": "python bin/sanity_check.py", "args_preview": "python bin/sanity_check.py", "output_preview": "PASS: zero-area bbox finite grad = 0.0184"},
        ],
        "logs": [{"label": "Mô phỏng tiến trình CLI", "path": ".locks/agent_logs/demo.log", "text": "[sanity] checking shape & gradient flow...\n[sanity] ALL CHECKS PASSED"}],
        "events": [],
        "transcripts": ["demo_session.jsonl"],
        "demo": True,
    }
