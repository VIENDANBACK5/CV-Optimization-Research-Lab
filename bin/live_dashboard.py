#!/usr/bin/env python3
"""Live PequalNp-style HTTP + SSE Web Dashboard for cv-opt-research-lab.

Serves a zero-dependency real-time monitoring UI tracking active Claude Code /
Codex CLI agents, debate rounds, Git worktree exploration trees, experiment
trajectories, and run logs over Server-Sent Events (SSE).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

from _common import find_repo_root
from _dashboard_ui import DASHBOARD_HTML
from live_events import build_snapshot, emit_event, load_fleet, _default_fleet, _events_path, _fleet_path, _lock_path
from _common import CrossPlatformLock, atomic_write_json


def _watch_signature(root: Path) -> tuple[tuple[int, int], ...]:
    """Compute lightweight mtime/size fingerprint of tracked live telemetry files."""
    watched = [
        root / "research_state.json",
        root / "findings.md",
        root / "experiments" / "trajectory.jsonl",
        root / "experiments" / "tree.json",
        root / "method" / "critic_review.md",
        root / ".locks" / "live_events.jsonl",
        root / ".locks" / "live_fleet.json",
    ]
    sig: list[tuple[int, int]] = []
    for p in watched:
        try:
            st = p.stat()
            sig.append((st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((0, 0))
    return tuple(sig)


def run_demo_burst(root: Path) -> None:
    """Emit a brief non-destructive live event sequence so the UI animates immediately."""
    emit_event(root, agent="lit-reviewer", event_type="SubagentStart", status="RUNNING", task="Fetching arXiv + OpenAlex", tool="lit_fetch")
    emit_event(root, agent="method-theorist", event_type="SubagentStart", status="RUNNING", task="Drafting bounded IoU loss", tool="Edit")
    emit_event(root, agent="codex-reviewer", event_type="DebateCriticStart", status="RUNNING", task="Round 1 D1-D6 audit", tool="codex")
    emit_event(root, agent="experiment-coder", event_type="ExperimentStart", status="RUNNING", task="h1_cosine (val_map)", tool="exp_runner")


def _handle_action(root: Path, action: str) -> dict[str, Any]:
    if action == "demo_burst":
        run_demo_burst(root)
        return {"ok": True, "message": "Emitted live demo fleet events."}
    if action == "outer_eval":
        from orchestrator import evaluate_outer_loop
        res = evaluate_outer_loop(root)
        return {"ok": True, "message": f"Outer loop: {res['decision']}", "data": res}
    if action == "report_html":
        from orchestrator import generate_progress_html
        p = generate_progress_html(root)
        return {"ok": True, "message": f"Exported {p.relative_to(root).as_posix()}"}
    if action == "reset_fleet":
        with CrossPlatformLock(_lock_path(root), timeout_sec=10.0):
            ep = _events_path(root)
            if ep.is_file():
                ep.unlink()
            atomic_write_json(_fleet_path(root), _default_fleet())
        return {"ok": True, "message": "Cleared live events & reset fleet to IDLE."}
    return {"ok": False, "message": f"Unknown action: {action}"}


def make_handler(root: Path) -> type[BaseHTTPRequestHandler]:
    class DashboardHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
            return

        def _send_json(self, payload: Any, code: int = HTTPStatus.OK) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path == "/favicon.ico":
                icon = (
                    b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">'
                    b'<circle cx="16" cy="16" r="14" fill="#171717"/>'
                    b'<circle cx="16" cy="16" r="10" fill="none" stroke="#E0A43A" stroke-width="2"/>'
                    b'<circle cx="16" cy="16" r="4" fill="#E0A43A"/>'
                    b"</svg>"
                )
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/svg+xml")
                self.send_header("Cache-Control", "max-age=86400")
                self.send_header("Content-Length", str(len(icon)))
                self.end_headers()
                self.wfile.write(icon)
                return

            if parsed.path in ("/", "/index.html"):
                body = DASHBOARD_HTML.encode("utf-8")
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/api/snapshot":
                self._send_json(build_snapshot(root))
                return

            if parsed.path == "/api/log":
                qs = urllib.parse.parse_qs(parsed.query)
                exp_raw = (qs.get("exp") or [""])[0]
                # Restrict to safe directory names inside experiments/
                safe_exp = "".join(c for c in exp_raw if c.isalnum() or c in ("-", "_", "."))
                try:
                    lines_n = max(1, min(2000, int((qs.get("lines") or ["120"])[0] or 120)))
                except ValueError:
                    lines_n = 120
                log_p = root / "experiments" / safe_exp / "run.log"
                if not safe_exp or not log_p.is_file():
                    self._send_json({"exp": safe_exp, "text": "(log file not found)"})
                    return
                tail = log_p.read_text(encoding="utf-8", errors="replace").splitlines()[-lines_n:]
                self._send_json({"exp": safe_exp, "text": "\n".join(tail)})
                return

            if parsed.path == "/api/stream":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                last_sig: tuple[tuple[int, int], ...] | None = None
                last_ping = time.monotonic()
                try:
                    while True:
                        sig = _watch_signature(root)
                        if sig != last_sig:
                            snap = build_snapshot(root)
                            msg = f"data: {json.dumps(snap, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                            last_sig = sig
                            last_ping = time.monotonic()
                        elif time.monotonic() - last_ping >= 15.0:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                            last_ping = time.monotonic()
                        time.sleep(0.35)
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
                    return

            self.send_error(HTTPStatus.NOT_FOUND, "Not Found")

        def do_POST(self) -> None:  # noqa: N802
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/api/action":
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            length = min(65536, max(0, int(self.headers.get("Content-Length") or 0)))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                action = str(body.get("action") or "")
            except Exception as exc:
                self._send_json({"ok": False, "message": f"Bad JSON: {exc}"}, code=HTTPStatus.BAD_REQUEST)
                return
            self._send_json(_handle_action(root, action))

    return DashboardHandler


def start_server(root: Path, *, host: str = "127.0.0.1", port: int = 8765) -> ThreadingHTTPServer:
    """Create and bind the live dashboard server."""
    # On Windows, SO_REUSEADDR lets a second server shadow an already-bound port.
    ThreadingHTTPServer.allow_reuse_address = os.name != "nt"
    server = ThreadingHTTPServer((host, port), make_handler(root))
    server.daemon_threads = True
    return server


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Start live PequalNp-style Web Dashboard for cv-opt-research-lab.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--open", action="store_true", help="Open dashboard URL in default web browser")
    parser.add_argument("--demo", action="store_true", help="Emit initial live demo events on startup")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    load_fleet(root)
    if args.demo:
        run_demo_burst(root)

    server = start_server(root, host=args.host, port=args.port)
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}"
    print(f"live_dashboard: serving {root}")
    print(f"live_dashboard: open {url}")
    print(f"live_dashboard: (if on Ubuntu SSH, forward with: ssh -L {actual_port}:{args.host}:{actual_port} user@server)")

    if args.open:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nlive_dashboard: stopped.")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
