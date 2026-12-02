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

from _common import find_lab_root, find_repo_root, resolve_active_project
from _dashboard_ui import DASHBOARD_HTML
from composer import composer_overview, handle_composer_post
from live_events import build_snapshot, load_fleet, reset_telemetry, _default_fleet
from state import DEFAULT_STATE
from dashboard_data import (annotated_runs, connection_snapshot, demo_agent_inspector, evidence_page,
                            evidence_path, history_page, inspect_agent, read_evidence, tail_text)
from live_runtime import summarize_fleet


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
        root / "literature" / "references.bib",
        root / "literature" / "survey.md",
        root / "literature" / "gap_analysis.md",
        root / "method" / "proposal.md",
        root / "method" / "math_proofs.md",
        root / "paper" / "main.tex",
        root / ".locks" / "eval_manifest.json",
    ]
    for folder in ("method/debate", "paper/debate", "literature/debate"):
        watched.extend(sorted((root / folder).glob("*.md")))
    sig: list[tuple[int, int]] = []
    for p in watched:
        try:
            st = p.stat()
            sig.append((st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((0, 0))
    return tuple(sig)


def run_demo_burst(root: Path) -> dict[str, Any]:
    """Return a synthetic preview; never write demo events into research telemetry."""
    from _common import utc_now_iso

    ts = utc_now_iso()
    fleet = _default_fleet()
    events = []
    for aid, task, tool in (
        ("antigravity", "Mô phỏng: đọc PDF gốc & cào SOTA web", "browser"),
        ("lit-reviewer", "Mô phỏng: tra cứu tài liệu", "lit_fetch"),
        ("method-theorist", "Mô phỏng: xây dựng hàm mất mát IoU", "Edit"),
        ("codex-reviewer", "Mô phỏng: phản biện D1–D6", "codex"),
        ("experiment-coder", "Mô phỏng: thí nghiệm h1_cosine", "exp_runner"),
    ):
        fleet["seats"][aid].update(status="RUNNING", task=task, tool=tool, last_seen=ts, event_count=1)
        events.append({"ts": ts, "agent": aid, "event_type": "Demo", "status": "RUNNING", "task": task, "tool": tool})
    fleet["updated_at"] = ts
    return {
        "ts": ts, "demo": True,
        "state": {**DEFAULT_STATE, "topic": "Mô phỏng đội agent", "stage": "method"},
        "git": {}, "fleet": fleet, "events": events, "trajectory": [], "tree": {"nodes": {}},
        "debate": {"rounds": []}, "findings": "Dữ liệu mô phỏng, không ghi vào dự án.",
        "missing_gates": ["method/proposal.md lacks hypothesis & mathematical formulation"],
        "gate_ready": False, "outer_loop": None, "log_experiments": [], "artifacts": {},
    }


def _handle_action(root: Path, action: str) -> dict[str, Any]:
    if action == "demo_burst":
        return {"ok": True, "message": "Dữ liệu mô phỏng; không ghi vào dự án.", "snapshot": run_demo_burst(root)}
    if action == "outer_eval":
        from orchestrator import evaluate_outer_loop
        res = evaluate_outer_loop(root)
        return {"ok": True, "message": f"Đề xuất hướng nghiên cứu: {res['decision']}", "data": res}
    if action == "report_html":
        from orchestrator import generate_progress_html
        p = generate_progress_html(root)
        return {"ok": True, "message": f"Đã xuất {p.relative_to(root).as_posix()}"}
    if action == "reset_fleet":
        reset_telemetry(root)
        return {"ok": True, "message": "Đã xóa sự kiện và đặt lại trạng thái agent."}
    return {"ok": False, "message": f"Thao tác không hỗ trợ: {action}"}


def make_handler(root: Path) -> type[BaseHTTPRequestHandler]:
    initial_root = root.resolve()
    lab_root = find_lab_root(initial_root).resolve()
    explicit_subproject = initial_root != lab_root
    cache_lock = threading.Lock()
    cached: dict[str, Any] = {}

    def active_root() -> Path:
        ptr = lab_root / ".locks" / "active_project.txt"
        if ptr.is_file() or ((lab_root / "bin" / "_common.py").is_file() and not explicit_subproject):
            return resolve_active_project(lab_root).resolve()
        return initial_root

    def _sig_for(cur_root: Path) -> tuple[str, tuple[tuple[int, int], ...]]:
        return (str(cur_root), _watch_signature(cur_root))

    def snapshot() -> dict[str, Any]:
        with cache_lock:
            cur_root = active_root()
            signature = _sig_for(cur_root)
            if cached.get("signature") != signature or time.monotonic() - cached.get("at", 0) >= 5:
                cached.update(value=build_snapshot(cur_root), signature=signature, at=time.monotonic())
            return cached["value"]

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

        def _read_post_json(self, max_bytes: int = 65536) -> dict[str, Any] | None:
            origin = self.headers.get("Origin")
            if origin and urllib.parse.urlparse(origin).netloc != self.headers.get("Host"):
                self._send_json({"ok": False, "message": "Nguồn yêu cầu không hợp lệ."}, code=HTTPStatus.FORBIDDEN)
                return None
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                self._send_json({"ok": False, "message": "Độ dài yêu cầu không hợp lệ."}, code=HTTPStatus.BAD_REQUEST)
                return None
            if not 0 <= length <= max_bytes:
                self._send_json({"ok": False, "message": "Yêu cầu quá lớn hoặc độ dài không hợp lệ."}, code=HTTPStatus.BAD_REQUEST)
                return None
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                body = json.loads(raw.decode("utf-8"))
                if not isinstance(body, dict):
                    raise TypeError("Body must be a JSON object")
                return body
            except Exception as exc:
                self._send_json({"ok": False, "message": f"JSON không hợp lệ: {exc}"}, code=HTTPStatus.BAD_REQUEST)
                return None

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

            if parsed.path == "/dashboard-ops.js":
                body = Path(__file__).with_name("_dashboard_ops.js").read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/javascript; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/api/snapshot":
                self._send_json(snapshot())
                return

            cur_root = active_root()
            if parsed.path in ("/api/history", "/api/run", "/api/artifacts", "/api/evidence", "/api/evidence/raw", "/api/connections", "/api/agent-inspector", "/api/composer"):
                qs = urllib.parse.parse_qs(parsed.query)
                def arg(name: str, default: str = "") -> str:
                    return (qs.get(name) or [default])[0]
                try:
                    if parsed.path == "/api/history":
                        from state import load_state
                        self._send_json(history_page(cur_root, kind=arg("kind", "events"), offset=int(arg("offset", "0")),
                                                     limit=int(arg("limit", "25")), query=arg("q"), status=arg("status"),
                                                     source=arg("source"), direction=load_state(cur_root).get("direction", "maximize"),
                                                     until=int(arg("until")) if arg("until") else None))
                    elif parsed.path == "/api/run":
                        from state import load_state
                        run_id = int(arg("id", "-1"))
                        run = next((r for r in annotated_runs(cur_root, load_state(cur_root).get("direction", "maximize")) if r["history_id"] == run_id), None)
                        if run is None:
                            raise FileNotFoundError("Không tìm thấy lần chạy.")
                        self._send_json(run)
                    elif parsed.path == "/api/agent-inspector":
                        if arg("demo") == "1":
                            self._send_json(demo_agent_inspector(arg("agent", "method-theorist")))
                        else:
                            fleet = summarize_fleet(load_fleet(cur_root))
                            self._send_json(inspect_agent(cur_root, fleet, agent=arg("agent"), key=arg("key"),
                                                          session_id=arg("session"), limit=int(arg("limit", "40"))))
                    elif parsed.path == "/api/composer":
                        self._send_json(composer_overview(cur_root, lab_root, target_brain=arg("brain", "chatgpt"), user_request=arg("request", "")))
                    elif parsed.path == "/api/connections":
                        self._send_json({"connections": connection_snapshot(cur_root, summarize_fleet(load_fleet(cur_root)), probe=True)})
                    elif parsed.path == "/api/artifacts":
                        self._send_json(evidence_page(cur_root, query=arg("q"), offset=int(arg("offset", "0")), limit=int(arg("limit", "50"))))
                    elif parsed.path == "/api/evidence":
                        self._send_json(read_evidence(cur_root, arg("path"), offset=int(arg("offset", "0"))))
                    else:
                        from dashboard_data import INLINE_TYPES
                        target = evidence_path(cur_root, arg("path"))
                        media = INLINE_TYPES.get(target.suffix.lower())
                        if not media:
                            raise ValueError("Tệp văn bản được đọc bằng trình xem bằng chứng.")
                        if target.stat().st_size > 64 * 1024 * 1024:
                            raise ValueError("Tệp xem trực tiếp vượt giới hạn 64 MiB.")
                        body = target.read_bytes()
                        self.send_response(HTTPStatus.OK)
                        self.send_header("Content-Type", media)
                        self.send_header("Content-Length", str(len(body)))
                        self.send_header("X-Content-Type-Options", "nosniff")
                        self.send_header("Cache-Control", "no-store")
                        self.send_header("Content-Security-Policy", "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox")
                        self.end_headers()
                        self.wfile.write(body)
                except (ValueError, FileNotFoundError, OSError) as exc:
                    self._send_json({"ok": False, "message": str(exc)}, code=HTTPStatus.NOT_FOUND if isinstance(exc, FileNotFoundError) else HTTPStatus.BAD_REQUEST)
                return

            if parsed.path == "/api/demo":
                self._send_json(run_demo_burst(cur_root))
                return

            if parsed.path == "/api/log":
                qs = urllib.parse.parse_qs(parsed.query)
                exp_raw = (qs.get("exp") or [""])[0]
                # Restrict to safe directory names inside experiments/
                safe_exp = exp_raw if exp_raw and all(c.isalnum() or c in ("-", "_", ".") for c in exp_raw) else ""
                try:
                    lines_n = max(1, min(2000, int((qs.get("lines") or ["120"])[0] or 120)))
                except ValueError:
                    lines_n = 120
                log_p = cur_root / "experiments" / safe_exp / "run.log"
                exp_dir = (cur_root / "experiments").resolve()
                if not safe_exp or safe_exp in (".", "..") or not log_p.resolve().is_relative_to(exp_dir) or not log_p.is_file():
                    self._send_json({"exp": safe_exp, "text": "(chưa có tệp nhật ký)"})
                    return
                self._send_json({"exp": safe_exp, "text": tail_text(log_p, lines_n)})
                return

            if parsed.path == "/api/stream":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()

                last_sig: tuple[str, tuple[tuple[int, int], ...]] | None = None
                last_ping = time.monotonic()
                last_snapshot = 0.0
                try:
                    while True:
                        sig = _sig_for(active_root())
                        if sig != last_sig or time.monotonic() - last_snapshot >= 5.0:
                            snap = snapshot()
                            msg = f"data: {json.dumps(snap, ensure_ascii=False)}\n\n".encode("utf-8")
                            self.wfile.write(msg)
                            self.wfile.flush()
                            last_sig = sig
                            last_ping = time.monotonic()
                            last_snapshot = last_ping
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
            if parsed.path not in ("/api/action", "/api/composer"):
                self.send_error(HTTPStatus.NOT_FOUND, "Not Found")
                return
            max_bytes = 524288 if parsed.path == "/api/composer" else 65536
            body = self._read_post_json(max_bytes=max_bytes)
            if body is None:
                return
            cur_root = active_root()
            if parsed.path == "/api/composer":
                try:
                    result = handle_composer_post(cur_root, lab_root, body)
                    self._send_json(result, code=HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST)
                except (ValueError, FileNotFoundError, FileExistsError, OSError) as exc:
                    self._send_json({"ok": False, "message": str(exc)}, code=HTTPStatus.BAD_REQUEST)
                except Exception as exc:
                    self._send_json({"ok": False, "message": f"Lỗi xử lý Composer: {exc}"}, code=HTTPStatus.INTERNAL_SERVER_ERROR)
                return

            action = str(body.get("action") or "")
            try:
                result = _handle_action(cur_root, action)
                self._send_json(result, code=HTTPStatus.OK if result.get("ok") else HTTPStatus.BAD_REQUEST)
            except Exception as exc:
                self._send_json({"ok": False, "message": f"Không thực hiện được thao tác: {exc}"}, code=HTTPStatus.INTERNAL_SERVER_ERROR)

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
    parser.add_argument("--demo", action="store_true", help="Open an isolated in-memory demo preview (never writes telemetry)")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    load_fleet(root)
    server = start_server(root, host=args.host, port=args.port)
    actual_port = server.server_address[1]
    url = f"http://{args.host}:{actual_port}"
    if args.demo:
        url += "/?demo=1"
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
