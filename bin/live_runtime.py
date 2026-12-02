"""Instance identity, honest freshness, and heartbeat for harness-owned processes."""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import subprocess
import threading
import time
import uuid
from pathlib import Path
from typing import Any

HEARTBEAT_INTERVAL = 5.0
HEARTBEAT_TTL = 20.0
ACTIVITY_TTL = 120.0


def instance_key(source: str, session_id: str, instance_id: str) -> str:
    return hashlib.sha256(f"{source}\0{session_id}\0{instance_id}".encode()).hexdigest()[:24]


def epoch(value: Any) -> float | None:
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except (ValueError, TypeError, OverflowError):
        return None


def instance_health(instance: dict[str, Any], *, now: float | None = None) -> dict[str, Any]:
    now = time.time() if now is None else now
    seen = epoch(instance.get("last_seen"))
    beat = epoch(instance.get("last_heartbeat"))
    status = instance.get("status", "IDLE")
    if status not in ("RUNNING", "IDLE"):
        health = "finished" if status == "DONE" else "error"
    elif beat is not None and now - beat <= HEARTBEAT_TTL:
        health = "alive"
    elif beat is not None:
        health = "stale"
    elif status == "IDLE":
        health = "idle"
    elif seen is not None and now - seen <= ACTIVITY_TTL:
        health = "activity"
    else:
        health = "unknown"
    return {**instance, "health": health, "age_sec": max(0, round(now - seen)) if seen is not None else None}


def summarize_fleet(fleet: dict[str, Any]) -> dict[str, Any]:
    """Derive role state from all instances, retaining legacy roles without identity."""
    instances = [instance_health(v) for v in fleet.get("instances", {}).values() if isinstance(v, dict)]
    for aid, seat in fleet.get("seats", {}).items():
        members = [v for v in instances if v.get("agent") == aid]
        if not members:
            seat["health"] = instance_health(seat)["health"]
            continue
        active = [v for v in members if v.get("status") == "RUNNING"]
        recent = max(active or members, key=lambda v: str(v.get("last_seen") or ""))
        health_order = ("alive", "activity", "stale", "unknown")
        seat.update({k: recent.get(k) for k in ("task", "tool", "detail", "last_seen", "started_at")})
        seat["status"] = "RUNNING" if active else recent.get("status", "IDLE")
        seat["health"] = next((h for h in health_order if any(v["health"] == h for v in active)), recent["health"])
        seat["instance_count"] = len(members)
        seat["running_instances"] = len(active)
    fleet["instance_list"] = sorted(instances, key=lambda v: str(v.get("last_seen") or ""), reverse=True)
    return fleet


class RunHeartbeat:
    """Heartbeat only while the actual Popen handle (or owning SDK context) is alive."""

    def __init__(self, root: Path, *, agent: str, source: str, task: str = "", process: Any = None,
                 session_id: str = "", instance_id: str = "", interval: float = HEARTBEAT_INTERVAL):
        self.root, self.agent, self.source, self.task, self.process = root, agent, source, task, process
        self.session_id = session_id or os.environ.get("CV_LAB_SESSION_ID") or uuid.uuid4().hex
        self.instance_id = instance_id or uuid.uuid4().hex
        self.interval = interval
        self.stop = threading.Event()
        self.thread: threading.Thread | None = None
        self.error: str | None = None

    def emit(self, event_type: str, status: str | None = None, **kwargs: Any) -> None:
        from live_events import emit_event
        try:
            emit_event(self.root, agent=self.agent, source=self.source, session_id=self.session_id,
                       instance_id=self.instance_id, pid=self.process.pid if self.process else os.getpid(),
                       event_type=event_type, status=status, task=self.task, **kwargs)
        except (OSError, TimeoutError, ValueError):
            # Losing telemetry must not leak or kill an already-started child process.
            pass

    def __enter__(self) -> "RunHeartbeat":
        self.emit("ProcessStart", "RUNNING")
        self.emit("Heartbeat", heartbeat=True)

        def pulse() -> None:
            while not self.stop.wait(self.interval):
                if self.process is not None and self.process.poll() is not None:
                    return
                try:
                    self.emit("Heartbeat", heartbeat=True)
                except Exception:
                    # Telemetry failure must not turn successful research into a failed run.
                    continue

        self.thread = threading.Thread(target=pulse, daemon=True)
        self.thread.start()
        return self

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.stop.set()
        if self.thread:
            self.thread.join(timeout=12)
        failed = exc is not None or self.error is not None or (self.process is not None and self.process.returncode not in (None, 0))
        self.emit("ProcessEnd", "ERROR" if failed else "DONE", detail=str(exc or self.error or ""))


def run_tracked(cmd: list[str], root: Path, *, source: str, agent: str, task: str,
                capture_output: bool = True, timeout: float | None = None,
                env: dict[str, str] | None = None, live_log: Path | None = None) -> tuple[int, bool, str]:
    """Subprocess execution with real heartbeats and optional immediately readable log."""
    child_env = dict(os.environ if env is None else env)
    from state import is_managed_agent
    if is_managed_agent():
        child_env["CV_LAB_MANAGED_AGENT"] = "1"
    session_id = child_env.get("CV_LAB_SESSION_ID") or uuid.uuid4().hex
    process_instance = uuid.uuid4().hex
    child_env.update(CV_LAB_SESSION_ID=session_id, CV_LAB_INSTANCE_ID=process_instance, CV_LAB_AGENT_ID=agent)
    child_env.setdefault("PYTHONUNBUFFERED", "1")
    log_target = live_log
    if log_target is None and capture_output:
        log_target = root / ".locks" / "agent_logs" / f"{instance_key(source, session_id, process_instance)}.log"
    log_file = None
    start_offset = 0
    if log_target is not None:
        log_target.parent.mkdir(parents=True, exist_ok=True)
        log_file = log_target.open("ab")
        start_offset = log_file.tell()
    try:
        proc = subprocess.Popen(cmd, cwd=str(root), env=child_env,
                                stdout=log_file if log_file else (subprocess.PIPE if capture_output else None),
                                stderr=subprocess.STDOUT if log_file or capture_output else None,
                                text=True, encoding="utf-8", errors="replace")
        timed_out = False
        output = ""
        with RunHeartbeat(root, agent=agent, source=source, task=task, process=proc, session_id=session_id, instance_id=process_instance) as pulse:
            try:
                if log_file:
                    proc.wait(timeout=timeout)
                else:
                    output, _ = proc.communicate(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                pulse.error = f"Vượt thời hạn {timeout} giây"
                proc.kill()
                if log_file:
                    proc.wait()
                else:
                    output, _ = proc.communicate()
            except BaseException:
                proc.kill()
                if log_file:
                    proc.wait()
                else:
                    proc.communicate()
                raise
        if log_file:
            log_file.close()
            with log_target.open("rb") as reader:
                reader.seek(start_offset)
                output = reader.read().decode("utf-8", "replace")
        if timed_out:
            output = (output or "") + f"\n[exp_runner] TIMED OUT after {timeout}s\n"
        return 124 if timed_out else proc.returncode, timed_out, output or ""
    finally:
        if log_file:
            log_file.close()
