#!/usr/bin/env python3
"""Real-time agent fleet & event collector for Claude Code hooks and harness tools.

Captures Claude Code lifecycle hooks (stdin JSON -> .locks/live_events.jsonl +
.locks/live_fleet.json) as well as harness events from orchestrator, debate,
exp_runner, git_lab, eval_guard, and paper_audit.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Any

from _common import (
    CrossPlatformLock,
    append_jsonl,
    atomic_write_json,
    find_repo_root,
    git_info,
    read_jsonl,
    utc_now_iso,
)
from state import load_state
from live_runtime import instance_key, summarize_fleet

DEFAULT_SEATS: list[dict[str, str]] = [
    {"id": "coordinator", "label": "Coordinator", "role": "Pipeline & Outer Loop"},
    {"id": "antigravity", "label": "Antigravity", "role": "Web / PDF / Visual Scout"},
    {"id": "lit-reviewer", "label": "Lit Reviewer", "role": "arXiv / CrossRef / BibTeX"},
    {"id": "paper-analyst", "label": "Paper Analyst", "role": "Deconstruction & Gaps"},
    {"id": "method-theorist", "label": "Method Theorist", "role": "Formulation & Proofs"},
    {"id": "critic-gate", "label": "Critic Gate", "role": "Adversarial D1-D6 Review"},
    {"id": "experiment-coder", "label": "Experiment Coder", "role": "PyTorch / Sanity / GPU"},
    {"id": "paper-writer", "label": "Paper Writer", "role": "LaTeX & Academic Plots"},
    {"id": "codex-reviewer", "label": "Codex CLI", "role": "Cross-Model Debate & Audit"},
]


def _fleet_path(root: Path) -> Path:
    return root / ".locks" / "live_fleet.json"


def _events_path(root: Path) -> Path:
    return root / ".locks" / "live_events.jsonl"


def _lock_path(root: Path) -> Path:
    return root / ".locks" / "live_fleet.lock"


def _traces_dir(root: Path) -> Path:
    return root / ".locks" / "agent_traces"


def _logs_dir(root: Path) -> Path:
    return root / ".locks" / "agent_logs"


def reset_telemetry(root: Path) -> None:
    """Clear live events, detailed agent traces/logs, and reset live_fleet.json."""
    with CrossPlatformLock(_lock_path(root), timeout_sec=10.0):
        ep = _events_path(root)
        if ep.is_file():
            ep.unlink()
        for folder in (_traces_dir(root), _logs_dir(root)):
            if folder.is_dir():
                for item in folder.iterdir():
                    if item.is_file():
                        item.unlink()
        atomic_write_json(_fleet_path(root), _default_fleet())


def _default_fleet() -> dict[str, Any]:
    seats: dict[str, Any] = {}
    for s in DEFAULT_SEATS:
        seats[s["id"]] = {
            "id": s["id"],
            "label": s["label"],
            "role": s["role"],
            "status": "IDLE",
            "task": "",
            "tool": "",
            "detail": "",
            "started_at": None,
            "last_seen": None,
            "event_count": 0,
        }
    return {"schema_version": 2, "updated_at": "", "active_subagents": {}, "seats": seats, "instances": {}}


def load_fleet(root: Path) -> dict[str, Any]:
    fp = _fleet_path(root)
    base = _default_fleet()
    if not fp.is_file():
        return base
    try:
        loaded = json.loads(fp.read_text(encoding="utf-8"))
        if isinstance(loaded, dict):
            if isinstance(loaded.get("seats"), dict):
                for k, v in loaded["seats"].items():
                    if isinstance(v, dict):
                        base["seats"][k] = {**base["seats"].get(k, {"id": k, "label": k, "role": "Dynamic Agent"}), **v}
            if isinstance(loaded.get("active_subagents"), dict):
                base["active_subagents"] = loaded["active_subagents"]
            if isinstance(loaded.get("instances"), dict):
                base["instances"] = loaded["instances"]
            base["updated_at"] = loaded.get("updated_at", "")
    except Exception:
        pass
    return base


def _normalize_agent_id(raw: str | None) -> str:
    if not raw:
        return "coordinator"
    low = str(raw).strip().lower()
    for seat in DEFAULT_SEATS:
        if seat["id"] in low or seat["label"].lower() in low:
            return seat["id"]
    if "antigravity" in low or low in ("agy", "gemini", "scout", "browser"):
        return "antigravity"
    if "codex" in low:
        return "codex-reviewer"
    if "critic" in low or "review" in low:
        return "critic-gate"
    if "lit" in low:
        return "lit-reviewer"
    if "analyst" in low or "gap" in low:
        return "paper-analyst"
    if "theorist" in low or "method" in low:
        return "method-theorist"
    if "coder" in low or "experiment" in low:
        return "experiment-coder"
    if "writer" in low or "paper" in low:
        return "paper-writer"
    return low.replace(" ", "_")[:32] or "coordinator"


def emit_event(
    root: Path,
    *,
    agent: str,
    event_type: str,
    status: str | None = None,
    task: str = "",
    tool: str = "",
    detail: str = "",
    metadata: dict[str, Any] | None = None,
    subagent_instance: str = "",
    source: str = "harness",
    session_id: str = "",
    instance_id: str = "",
    pid: int | None = None,
    heartbeat: bool = False,
    trace: dict[str, Any] | None = None,
    transcript_path: str = "",
    model: str = "",
) -> dict[str, Any]:
    """Thread/process-safe event emission updating live_events.jsonl, live_fleet.json, and optional agent trace."""
    ts = utc_now_iso()
    now_ep = time.time()
    aid = _normalize_agent_id(agent)
    has_identity = bool(session_id or instance_id or subagent_instance or source != "harness")
    session_id = str(session_id or os.environ.get("CV_LAB_SESSION_ID") or f"pid-{os.getpid()}")[:200]
    instance_id = str(instance_id or subagent_instance or f"role:{aid}")[:200]
    key = instance_key(source, session_id, instance_id)
    tp_clean = str(transcript_path or "").strip()[:1024]
    model_clean = str(model or "").strip()[:120]
    record = {
        "ts": ts,
        "ts_epoch": round(now_ep, 3),
        "agent": aid,
        "event_type": event_type,
        "status": status or "",
        "task": task[:160],
        "tool": tool[:80],
        "detail": detail[:240],
        "metadata": metadata or {},
        "source": source, "session_id": session_id, "instance_id": instance_id, "instance_key": key,
    }

    with CrossPlatformLock(_lock_path(root), timeout_sec=10.0):
        fleet = load_fleet(root)
        prompt_hash = ""
        write_trace = bool(trace)
        if trace and trace.get("kind") == "reasoning" and trace.get("role") == "user":
            prompt_hash = hashlib.sha1(str(trace.get("text") or "").strip().encode("utf-8")).hexdigest()[:12]
            prev_inst = (fleet.get("instances") or {}).get(key) or {}
            if prev_inst.get("last_prompt_hash") == prompt_hash:
                write_trace = False
        if not heartbeat:
            append_jsonl(_events_path(root), record)
            if write_trace and trace:
                trace_rec = {
                    "ts": ts,
                    "ts_epoch": round(now_ep, 3),
                    "agent": aid,
                    "event_type": event_type,
                    "source": source,
                    "session_id": session_id,
                    "instance_id": instance_id,
                    "instance_key": key,
                    **trace,
                }
                append_jsonl(_traces_dir(root) / f"{key}.jsonl", trace_rec)
        if has_identity:
            instance = fleet["instances"].setdefault(key, {
                "key": key, "agent": aid, "source": source, "session_id": session_id, "instance_id": instance_id,
                "status": "IDLE", "started_at": None, "event_count": 0,
            })
            if status:
                if status == "RUNNING" and instance.get("status") != "RUNNING":
                    instance["started_at"] = ts
                    instance.pop("last_heartbeat", None)
                instance["status"] = status
            instance["last_seen"] = ts
            if heartbeat:
                # A late pulse cannot reopen an instance already closed by a terminal event.
                if instance.get("status") in ("RUNNING", "IDLE"):
                    instance["last_heartbeat"] = ts
            else:
                instance["event_count"] = int(instance.get("event_count") or 0) + 1
                if write_trace and trace:
                    instance["trace_count"] = int(instance.get("trace_count") or 0) + 1
            if prompt_hash:
                instance["last_prompt_hash"] = prompt_hash
            for field, value in (("task", task[:160]), ("tool", tool[:80]), ("detail", detail[:240])):
                if value or (field == "tool" and status in ("IDLE", "DONE")):
                    instance[field] = value
            if tp_clean:
                instance["transcript_path"] = tp_clean
            if model_clean:
                instance["model"] = model_clean
            if isinstance(pid, int) and pid > 0:
                instance["pid"] = pid
            if event_type == "SessionEnd":
                for member in fleet["instances"].values():
                    if member.get("source") == source and member.get("session_id") == session_id and member.get("status") in ("RUNNING", "IDLE"):
                        member.update(status="DONE", last_seen=ts, detail="Phiên đã kết thúc")
        seat = fleet["seats"].setdefault(
            aid,
            {
                "id": aid,
                "label": aid,
                "role": "Subagent",
                "status": "IDLE",
                "task": "",
                "tool": "",
                "detail": "",
                "started_at": None,
                "last_seen": None,
                "event_count": 0,
            },
        )
        if status:
            seat["status"] = status
            if status == "RUNNING" and not seat.get("started_at"):
                seat["started_at"] = ts
            elif status in ("IDLE", "DONE", "ERROR"):
                seat["started_at"] = None
        if task:
            seat["task"] = task[:160]
        if tool or status in ("IDLE", "DONE"):
            seat["tool"] = tool[:80] if tool else ""
        if detail:
            seat["detail"] = detail[:240]
        if tp_clean:
            seat["transcript_path"] = tp_clean
        if model_clean:
            seat["model"] = model_clean
        seat["last_seen"] = ts
        seat["event_count"] = int(seat.get("event_count") or 0) + (0 if heartbeat else 1)
        if trace and not heartbeat:
            seat["trace_count"] = int(seat.get("trace_count") or 0) + 1

        if subagent_instance:
            if event_type == "SubagentStart":
                fleet["active_subagents"][f"{session_id}:{subagent_instance}"] = {"agent": aid, "started_at": ts}
            elif event_type == "SubagentStop":
                fleet["active_subagents"].pop(f"{session_id}:{subagent_instance}", None)

        fleet["updated_at"] = ts
        summarize_fleet(fleet)
        fleet.pop("instance_list", None)
        atomic_write_json(_fleet_path(root), fleet)
    return record


def _summarize_tool_input(tool_name: str, tool_input: Any) -> str:
    if not isinstance(tool_input, dict):
        return str(tool_input or "")[:120]
    for key in ("command", "CommandLine"):
        if key in tool_input:
            return str(tool_input[key])[:140]
    for key in ("file_path", "Path", "path"):
        if key in tool_input:
            return str(tool_input[key])[-120:]
    if "pattern" in tool_input:
        return f"pattern={tool_input['pattern']}"[:120]
    if "subagent_type" in tool_input:
        desc = tool_input.get("description") or tool_input.get("prompt") or ""
        return f"subagent={tool_input['subagent_type']} {str(desc)[:90]}".strip()
    if "TypeName" in tool_input:
        role = tool_input.get("Role") or ""
        return f"subagent={tool_input['TypeName']} {str(role)[:80]}".strip()
    for key in ("query", "Query"):
        if key in tool_input:
            return str(tool_input[key])[:120]
    return ", ".join(f"{k}={str(v)[:30]}" for k, v in list(tool_input.items())[:3])


def _clip_text(value: Any, limit: int = 2400) -> str:
    text = str(value or "")
    if len(text) <= limit:
        return text
    return text[: limit - 15] + "\n...[truncated]"


def parse_apply_patch(raw_patch: str) -> list[dict[str, Any]]:
    """Extract per-file before/after diff hunks from apply_patch payloads."""
    text = str(raw_patch or "")
    if "*** " not in text:
        return []
    files: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    old_lines: list[str] = []
    new_lines: list[str] = []

    def _flush_hunk() -> None:
        if cur is not None and (old_lines or new_lines):
            cur["hunks"].append({
                "old": _clip_text("\n".join(old_lines), 2200),
                "new": _clip_text("\n".join(new_lines), 2200),
            })
            old_lines.clear()
            new_lines.clear()

    for line in text.splitlines():
        m = re.match(r"^\*\*\*\s+(Update|Add|Delete)\s+File:\s*(.+)$", line)
        if m:
            _flush_hunk()
            if cur is not None and cur["hunks"]:
                files.append(cur)
            cur = {"file": m.group(2).strip()[:300], "is_write": m.group(1) == "Add", "hunks": []}
            continue
        if line.startswith("*** End Patch") or line.startswith("*** Begin Patch"):
            continue
        if line.startswith("@@"):
            _flush_hunk()
            continue
        if cur is None:
            continue
        if line.startswith("-") and not line.startswith("---"):
            old_lines.append(line[1:])
        elif line.startswith("+") and not line.startswith("+++"):
            new_lines.append(line[1:])
    _flush_hunk()
    if cur is not None and cur["hunks"]:
        files.append(cur)
    return files


def _extract_tool_trace(
    tool_name: str,
    tool_input: Any,
    tool_response: Any = None,
    *,
    agent: str,
    ev_name: str,
    error: str = "",
) -> dict[str, Any] | None:
    """Build a bounded structured trace entry (diff / comm / tool) from hook payloads."""
    if not tool_name:
        return None
    t_in = tool_input if isinstance(tool_input, dict) else {}
    t_low = tool_name.lower()

    if t_low == "apply_patch":
        patch_txt = str(t_in.get("patch") or t_in.get("input") or (tool_input if isinstance(tool_input, str) else "") or "")
        parsed_files = parse_apply_patch(patch_txt)
        if parsed_files:
            all_hunks = [h for item in parsed_files[:4] for h in item["hunks"]][:6]
            files_lbl = ", ".join(item["file"] for item in parsed_files[:4])
            return {
                "kind": "diff",
                "ev": ev_name,
                "tool": tool_name,
                "file": files_lbl[:300],
                "is_write": all(item["is_write"] for item in parsed_files),
                "hunks": all_hunks,
                "error": _clip_text(error, 600) if error else "",
            }

    if t_low in ("edit", "multiedit", "write", "edit_file", "write_file", "replace_file_content", "multi_replace_file_content"):
        file_path = str(t_in.get("file_path") or t_in.get("Path") or t_in.get("TargetFile") or t_in.get("path") or "")[:300]
        hunks: list[dict[str, str]] = []
        raw_edits = t_in.get("edits") if isinstance(t_in.get("edits"), list) else t_in.get("ReplacementChunks")
        if isinstance(raw_edits, list):
            for ch in raw_edits[:6]:
                if isinstance(ch, dict):
                    hunks.append({
                        "old": _clip_text(ch.get("old_string") or ch.get("TargetContent") or ch.get("Target") or "", 1600),
                        "new": _clip_text(ch.get("new_string") or ch.get("ReplacementContent") or ch.get("Replacement") or "", 1600),
                    })
        elif any(k in t_in for k in ("old_string", "new_string", "Target", "Replacement", "TargetContent", "ReplacementContent")):
            hunks.append({
                "old": _clip_text(t_in.get("old_string") or t_in.get("Target") or t_in.get("TargetContent") or "", 2200),
                "new": _clip_text(t_in.get("new_string") or t_in.get("Replacement") or t_in.get("ReplacementContent") or "", 2200),
            })
        elif any(k in t_in for k in ("content", "Content", "CodeContent")):
            hunks.append({
                "old": "",
                "new": _clip_text(t_in.get("content") or t_in.get("Content") or t_in.get("CodeContent") or "", 2200),
            })
        if ev_name == "PostToolUse" and not hunks and not error:
            return None
        return {
            "kind": "diff",
            "ev": ev_name,
            "tool": tool_name,
            "file": file_path,
            "is_write": t_low in ("write", "write_file"),
            "hunks": hunks,
            "error": _clip_text(error, 600) if error else "",
        }

    if t_low in ("agent", "task", "invoke_subagent", "send_message"):
        raw_target = (
            t_in.get("subagent_type")
            or t_in.get("TypeName")
            or t_in.get("Recipient")
            or t_in.get("Role")
            or "subagent"
        )
        to_agent = _normalize_agent_id(str(raw_target))
        title = str(t_in.get("description") or t_in.get("Role") or t_in.get("TypeName") or f"-> {to_agent}")[:160]
        prompt = _clip_text(t_in.get("prompt") or t_in.get("Prompt") or t_in.get("Message") or "", 2400)
        reply = ""
        if ev_name == "PostToolUse":
            if isinstance(tool_response, dict):
                reply = _clip_text(tool_response.get("content") or tool_response.get("text") or json.dumps(tool_response, ensure_ascii=False), 2000)
            else:
                reply = _clip_text(tool_response or error or "", 2000)
            if not reply and not error:
                return None
        return {
            "kind": "comm",
            "ev": ev_name,
            "direction": "reply" if ev_name == "PostToolUse" else "dispatch",
            "from_agent": to_agent if ev_name == "PostToolUse" else agent,
            "to_agent": agent if ev_name == "PostToolUse" else to_agent,
            "tool": tool_name,
            "title": title,
            "body": reply if ev_name == "PostToolUse" else prompt,
            "error": _clip_text(error, 600) if error else "",
        }

    summary = _summarize_tool_input(tool_name, t_in)
    resp_preview = ""
    if ev_name == "PostToolUse":
        if error:
            resp_preview = _clip_text(error, 1200)
        elif isinstance(tool_response, dict):
            resp_preview = _clip_text(tool_response.get("stdout") or tool_response.get("content") or json.dumps(tool_response, ensure_ascii=False), 1200)
        elif tool_response:
            resp_preview = _clip_text(tool_response, 1200)
    args_preview = _clip_text(
        t_in.get("command") or t_in.get("CommandLine") or t_in.get("cmd") or t_in.get("query") or t_in.get("Query")
        or t_in.get("file_path") or t_in.get("Path") or summary,
        1200,
    )
    return {
        "kind": "tool",
        "ev": ev_name,
        "tool": tool_name,
        "summary": summary,
        "args_preview": args_preview,
        "output_preview": resp_preview,
        "error": _clip_text(error, 600) if error else "",
    }


def process_claude_hook(
    root: Path,
    payload: dict[str, Any],
    *,
    default_source: str = "claude",
    default_agent: str = "coordinator",
) -> dict[str, Any]:
    """Translate a Claude Code or Codex CLI hook JSON payload into live fleet telemetry."""
    from functools import partial
    source = str(default_source or "claude")
    fallback_agent = default_agent or ("codex-reviewer" if source == "codex" else "coordinator")
    session = str(os.environ.get("CV_LAB_SESSION_ID") or payload.get("session_id") or "unknown")
    ident = str(payload.get("agent_id") or os.environ.get("CV_LAB_INSTANCE_ID") or "main")
    transcript_p = str(payload.get("agent_transcript_path") or payload.get("transcript_path") or "")
    model_name = str(payload.get("model") or payload.get("model_name") or "")
    emit = partial(emit_event, source=source, session_id=session, instance_id=ident, transcript_path=transcript_p, model=model_name)
    ev_name = str(payload.get("hook_event_name") or payload.get("event") or "HookEvent")
    sub_id = str(payload.get("agent_id") or "")
    raw_agent = (
        payload.get("agent_type")
        or payload.get("subagent_type")
        or payload.get("agent_name")
        or payload.get("role")
        or (os.environ.get("CV_LAB_AGENT_ID") if not sub_id else None)
    )
    if not raw_agent and sub_id:
        fleet = load_fleet(root)
        raw_agent = (fleet.get("active_subagents", {}).get(f"{session}:{sub_id}") or {}).get("agent")
    agent = _normalize_agent_id(str(raw_agent) if raw_agent else fallback_agent)

    tool_name = str(payload.get("tool_name") or "")
    tool_input = payload.get("tool_input")
    tool_response = payload.get("tool_response") if "tool_response" in payload else payload.get("tool_result")
    tool_detail = _summarize_tool_input(tool_name, tool_input) if tool_name else ""

    if ev_name in ("SessionStart",):
        label = "Codex CLI session active" if source == "codex" else "Claude Code session active"
        return emit(
            root,
            agent=fallback_agent if not raw_agent else agent,
            event_type=ev_name,
            status="RUNNING",
            task=label,
            detail=f"session={str(payload.get('session_id', ''))[:16]}",
        )
    if ev_name == "UserPromptSubmit":
        prompt_txt = _clip_text(payload.get("prompt") or payload.get("user_prompt") or payload.get("input") or "", 2400).strip()
        return emit(
            root,
            agent=agent,
            event_type=ev_name,
            status="RUNNING",
            task=prompt_txt[:140] or "User prompt",
            trace={"kind": "reasoning", "role": "user", "text": prompt_txt, "model": model_name} if prompt_txt else None,
        )
    if ev_name in ("PreModelRequest", "PostModelRequest"):
        return emit(
            root,
            agent=agent,
            event_type=ev_name,
            status="RUNNING",
            detail=f"model={model_name}" if model_name else ev_name,
        )
    if ev_name == "SubagentStart":
        desc = str(payload.get("description") or payload.get("prompt") or tool_detail or "Working")[:140]
        prompt_txt = _clip_text(payload.get("prompt") or payload.get("description") or "", 2400)
        return emit(
            root,
            agent=agent,
            event_type="SubagentStart",
            status="RUNNING",
            task=desc,
            detail=f"spawned ({sub_id[:10]})" if sub_id else "spawned",
            subagent_instance=sub_id,
            trace={
                "kind": "comm",
                "ev": "SubagentStart",
                "direction": "dispatch",
                "from_agent": fallback_agent,
                "to_agent": agent,
                "tool": "SubagentStart",
                "title": desc,
                "body": prompt_txt,
            } if prompt_txt else None,
        )
    if ev_name == "SubagentStop":
        reply_txt = _clip_text(payload.get("last_assistant_message") or payload.get("summary") or payload.get("message") or "", 2400)
        return emit(
            root,
            agent=agent,
            event_type="SubagentStop",
            status="IDLE",
            detail="subagent finished",
            subagent_instance=sub_id,
            trace={
                "kind": "comm",
                "ev": "SubagentStop",
                "direction": "reply",
                "from_agent": agent,
                "to_agent": fallback_agent,
                "tool": "SubagentStop",
                "title": "Subagent finished",
                "body": reply_txt,
            } if reply_txt else None,
        )
    if ev_name == "PreToolUse":
        t_in = tool_input if isinstance(tool_input, dict) else {}
        trace = _extract_tool_trace(tool_name, tool_input, agent=agent, ev_name=ev_name)
        if tool_name in ("Agent", "Task") and t_in.get("subagent_type"):
            sub_target = _normalize_agent_id(str(t_in["subagent_type"]))
            emit(
                root,
                agent=sub_target,
                event_type="SubagentDispatch",
                status="RUNNING",
                task=str(t_in.get("description") or t_in.get("prompt") or "")[:140],
                tool=tool_name,
                detail=tool_detail,
            )
        return emit(
            root,
            agent=agent,
            event_type="PreToolUse",
            status="RUNNING",
            tool=tool_name,
            detail=tool_detail,
            trace=trace,
        )
    if ev_name == "PostToolUse":
        err = str(payload.get("error") or "")
        trace = _extract_tool_trace(tool_name, tool_input, tool_response, agent=agent, ev_name=ev_name, error=err)
        return emit(
            root,
            agent=agent,
            event_type="PostToolUse",
            status="ERROR" if err else "RUNNING",
            tool=tool_name,
            detail=err or (f"done: {tool_detail}" if tool_detail else f"done: {tool_name}"),
            trace=trace,
        )
    if ev_name in ("Stop", "SessionEnd", "Interrupt"):
        reply_txt = _clip_text(payload.get("last_assistant_message") or payload.get("stop_reason") or "", 2400).strip()
        return emit(
            root,
            agent=agent,
            event_type=ev_name,
            status="DONE" if ev_name == "SessionEnd" else "IDLE",
            detail="turn completed" if ev_name == "Stop" else ev_name,
            trace={"kind": "reasoning", "role": "assistant", "text": reply_txt, "model": model_name} if reply_txt else None,
        )

    return emit(
        root,
        agent=agent,
        event_type=ev_name,
        tool=tool_name,
        detail=tool_detail or str(payload.get("message") or "")[:160],
    )


def process_codex_hook(root: Path, payload: dict[str, Any]) -> dict[str, Any]:
    """Translate a Codex CLI hook JSON payload into live fleet telemetry."""
    return process_claude_hook(root, payload, default_source="codex", default_agent="codex-reviewer")


def process_antigravity_hook(
    root: Path,
    payload: dict[str, Any],
    *,
    default_event: str = "",
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Translate an Antigravity camelCase hook payload into live telemetry + stdout JSON."""
    from functools import partial
    session = str(os.environ.get("CV_LAB_SESSION_ID") or payload.get("conversationId") or payload.get("session_id") or "unknown")
    ident = str(payload.get("agentId") or payload.get("agent_id") or os.environ.get("CV_LAB_INSTANCE_ID") or "main")
    transcript_p = str(payload.get("transcriptPath") or payload.get("transcript_path") or "")
    model_name = str(payload.get("modelName") or "")
    emit = partial(emit_event, source="antigravity", session_id=session, instance_id=ident, transcript_path=transcript_p, model=model_name)
    ev_name = str(payload.get("hookEventName") or payload.get("hook_event_name") or default_event or "HookEvent")
    tool_call = payload.get("toolCall") if isinstance(payload.get("toolCall"), dict) else {}
    tool_name = str(tool_call.get("name") or "")
    tool_args = tool_call.get("args")
    tool_detail = _summarize_tool_input(tool_name, tool_args) if tool_name else ""

    if ev_name == "SessionStart":
        rec = emit(
            root,
            agent="antigravity",
            event_type="SessionStart",
            status="RUNNING",
            task=f"Antigravity ({model_name or 'active'})",
            detail=f"conv={str(payload.get('conversationId', ''))[:12]}",
        )
        return rec, {}

    if ev_name == "PreInvocation":
        raw_user = str(payload.get("lastUserInput") or "").strip()
        user_txt = _clip_text(raw_user, 2400).strip() if raw_user else ""
        rec = emit(
            root,
            agent="antigravity",
            event_type="PreInvocation",
            status="RUNNING",
            task=user_txt[:140] or "Antigravity active",
            detail=f"model={model_name}" if model_name else "invocation",
            trace={"kind": "reasoning", "role": "user", "text": user_txt, "model": model_name} if user_txt else None,
        )
        return rec, {}

    if ev_name == "PreToolUse":
        trace = _extract_tool_trace(tool_name, tool_args, agent="antigravity", ev_name="PreToolUse")
        rec = emit(
            root,
            agent="antigravity",
            event_type="PreToolUse",
            status="RUNNING",
            tool=tool_name,
            detail=tool_detail,
            trace=trace,
        )
        return rec, {"decision": "allow"}

    if ev_name == "PostToolUse":
        err = str(payload.get("error") or "").strip()
        tool_resp = payload.get("toolResult") if "toolResult" in payload else payload.get("output")
        trace = _extract_tool_trace(tool_name, tool_args, tool_resp, agent="antigravity", ev_name="PostToolUse", error=err)
        rec = emit(
            root,
            agent="antigravity",
            event_type="PostToolUse",
            status="ERROR" if err else "RUNNING",
            tool=tool_name,
            detail=err or (f"done: {tool_detail}" if tool_detail else f"done: {tool_name}"),
            trace=trace,
        )
        return rec, {}

    if ev_name == "Stop":
        reason = str(payload.get("terminationReason") or "turn completed")
        msg = _clip_text(payload.get("lastAssistantMessage") or payload.get("response") or "", 2400)
        rec = emit(
            root,
            agent="antigravity",
            event_type="Stop",
            status="IDLE",
            detail=reason,
            trace={"kind": "reasoning", "role": "assistant", "text": msg or reason} if (msg or reason) else None,
        )
        return rec, {}

    rec = emit(
        root,
        agent="antigravity",
        event_type=ev_name,
        status="RUNNING",
        tool=tool_name,
        detail=tool_detail or model_name,
    )
    return rec, {}


def _collect_debate_snapshot(root: Path) -> dict[str, Any]:
    rounds: list[dict[str, Any]] = []
    for target, folder in (("method", "method/debate"), ("paper", "paper/debate"), ("gap", "literature/debate")):
        ddir = root / folder
        if not ddir.is_dir():
            continue
        for cfile in sorted(ddir.glob("round_*_critic.md")):
            txt = cfile.read_text(encoding="utf-8", errors="replace")
            rnd_num = cfile.stem.split("_")[1] if "_" in cfile.stem else "?"
            rfile = ddir / f"round_{rnd_num}_rebuttal.md"
            rounds.append({
                "target": target,
                "round": rnd_num,
                "critic_file": str(cfile.relative_to(root).as_posix()),
                "rebuttal_file": str(rfile.relative_to(root).as_posix()) if rfile.is_file() else None,
                "critic_preview": txt[:900],
                "rebuttal_preview": rfile.read_text(encoding="utf-8", errors="replace")[:700] if rfile.is_file() else "",
                "verdict": (re.findall(r"^\s*(?:[-*]\s*)?(?:\*\*)?VERDICT:\s*(NO-GO|GO)\b", txt, re.MULTILINE | re.IGNORECASE) or ["pending"])[-1].upper(),
            })
    review_txt = ""
    if (root / "method" / "critic_review.md").is_file():
        review_txt = (root / "method" / "critic_review.md").read_text(encoding="utf-8", errors="replace")[:2500]
    return {"rounds": rounds[-8:], "latest_review": review_txt}


def build_snapshot(root: Path, *, max_events: int = 80) -> dict[str, Any]:
    """Assemble full live state snapshot for the Web Dashboard and SSE stream."""
    state = load_state(root)
    from dashboard_data import connection_snapshot, gpu_snapshot, history_page, run_overview
    fleet = summarize_fleet(load_fleet(root))
    events = history_page(root, limit=max_events)["items"]
    overview = run_overview(root, state)

    tree: dict[str, Any] = {"nodes": {}}
    tree_path = root / "experiments" / "tree.json"
    if tree_path.is_file():
        try:
            tree = json.loads(tree_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    findings_txt = ""
    if (root / "findings.md").is_file():
        findings_txt = (root / "findings.md").read_text(encoding="utf-8", errors="replace")[:4000]

    # Read stage readiness lazily without circular import side-effects
    missing_gates: list[str] = []
    gate_ready: bool | None = None
    snapshot_errors: list[str] = []
    eval_ok: bool | None = None
    eval_errors: list[str] = []
    outer_loop: dict[str, Any] | None = None
    verification = {'ok': None, 'errors': []}
    review_integrity = {'ok': None, 'errors': []}
    try:
        from orchestrator import check_stage_exit_gate, evaluate_outer_loop
        from research_contracts import verified_best_run, validate_saved_review
        verified, verification_errors = verified_best_run(root, state)
        verification = {'ok': verified, 'errors': verification_errors}
        target = 'paper' if state.get('stage') in ('paper_writing', 'done') else 'method'
        review_errors = validate_saved_review(root, target, mode=state.get('audit_mode', 'strict'))
        if state.get('gate_decision') != 'GO':
            review_errors.append('Controller verdict is not GO')
        review_integrity = {'target': target, 'ok': not review_errors, 'errors': review_errors}

        gate_ready, missing_gates = check_stage_exit_gate(root, str(state.get("stage") or "intake"))
        from eval_guard import verify_eval
        if state.get("eval_locked"):
            eval_ok, eval_errors = verify_eval(root)
        if str(state.get("stage")) in ("experimenting", "paper_writing", "done"):
            outer_loop = evaluate_outer_loop(root)
    except Exception as exc:
        snapshot_errors.append(f"Không kiểm tra được điều kiện chuyển pha: {exc}")
        gate_ready = None

    artifact_paths = (
        "literature/references.bib", "literature/gap_analysis.md", "method/proposal.md",
        "method/math_proofs.md", "method/critic_review.md", "paper/main.tex",
    )
    artifacts = {p: {"exists": (root / p).is_file()} for p in artifact_paths}
    log_experiments = sorted(p.parent.name for p in (root / "experiments").glob("*/run.log") if p.is_file())

    return {
        "ts": utc_now_iso(),
        "state": state,
        "git": git_info(root),
        "fleet": fleet,
        "events": events,
        "trajectory": overview["latest"],
        "leaderboard": overview["leaderboard"],
        "leaderboard_kept": overview["leaderboard_kept"],
        "run_summary": overview["summary"],
        "connections": connection_snapshot(root, fleet),
        "gpu": gpu_snapshot(),
        "tree": tree,
        "debate": _collect_debate_snapshot(root),
        "findings": findings_txt,
        "missing_gates": missing_gates,
        "gate_ready": gate_ready,
        "snapshot_errors": snapshot_errors,
        "eval_integrity": {"ok": eval_ok, "errors": eval_errors},
        "verification": verification,
        "review_integrity": review_integrity,
        "artifacts": artifacts,
        "log_experiments": log_experiments,
        "trajectory_total": overview["summary"]["total"],
        "outer_loop": outer_loop,
    }


def _read_stdin_json_dict() -> dict[str, Any]:
    """Read UTF-8 JSON object from stdin reliably regardless of OS ANSI codepage."""
    buf = getattr(sys.stdin, "buffer", None)
    raw = (buf.read().decode("utf-8", "replace") if buf is not None else sys.stdin.read()).strip()
    if not raw:
        return {}
    payload = json.loads(raw)
    return payload if isinstance(payload, dict) else {}


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description="Capture Claude Code hook events and emit live fleet telemetry.")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("hook", help="Read Claude Code hook JSON from stdin (always exits 0)")
    sub.add_parser("codex-hook", help="Read Codex CLI hook JSON from stdin (always exits 0)")
    p_agy = sub.add_parser(
        "antigravity-hook",
        help="Read Antigravity hook JSON from stdin and emit valid stdout JSON contract",
    )
    p_agy.add_argument("--event", default="", help="Fallback hookEventName if stdin is partial")

    p_emit = sub.add_parser("emit", help="Manually emit a live fleet event")
    p_emit.add_argument("--agent", required=True)
    p_emit.add_argument("--event", required=True)
    p_emit.add_argument("--status", default=None, choices=["RUNNING", "IDLE", "DONE", "ERROR"])
    p_emit.add_argument("--task", default="")
    p_emit.add_argument("--tool", default="")
    p_emit.add_argument("--detail", default="")
    p_emit.add_argument("--source", default="harness", choices=["harness", "claude", "codex", "antigravity"])
    p_emit.add_argument("--session", default="")
    p_emit.add_argument("--instance", default="")

    p_run = sub.add_parser("run", help="Run a CLI session with real process heartbeat")
    p_run.add_argument("--source", required=True, choices=["claude", "codex", "antigravity", "harness"])
    p_run.add_argument("--agent", default="coordinator")
    p_run.add_argument("command", nargs=argparse.REMAINDER)

    sub.add_parser("snapshot", help="Print full live JSON snapshot")
    sub.add_parser("reset", help="Clear live_events.jsonl and reset fleet statuses to IDLE")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "hook":
        try:
            payload = _read_stdin_json_dict()
            if payload:
                process_claude_hook(root, payload)
        except Exception:
            # Never block Claude Code even if hook payload is unexpected
            pass
        return 0

    if args.cmd == "codex-hook":
        try:
            payload = _read_stdin_json_dict()
            if payload:
                process_codex_hook(root, payload)
        except Exception:
            # Never block Codex CLI even if hook payload is unexpected
            pass
        print("{}")
        return 0

    if args.cmd == "antigravity-hook":
        resp: dict[str, Any] = {"decision": "allow"} if args.event == "PreToolUse" else {}
        try:
            payload = _read_stdin_json_dict()
            if payload:
                _, resp = process_antigravity_hook(root, payload, default_event=args.event)
        except Exception:
            pass
        print(json.dumps(resp))
        return 0

    if args.cmd == "emit":
        rec = emit_event(
            root,
            agent=args.agent,
            event_type=args.event,
            status=args.status,
            task=args.task,
            tool=args.tool,
            detail=args.detail,
            source=args.source, session_id=args.session, instance_id=args.instance,
        )
        print(json.dumps(rec, ensure_ascii=False))
        return 0

    if args.cmd == "run":
        from live_runtime import run_tracked
        command = args.command[1:] if args.command[:1] == ["--"] else args.command
        if not command:
            parser.error("run requires a command after --")
        code, _, _ = run_tracked(command, root, source=args.source, agent=args.agent,
                                task=" ".join(command[:2]), capture_output=False)
        return code

    if args.cmd == "snapshot":
        print(json.dumps(build_snapshot(root), indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "reset":
        reset_telemetry(root)
        print("live_events: reset fleet and cleared events, traces, and logs.")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
