"""Regression checks for dashboard isolation, live evidence, and HTTP failures."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
import live_dashboard
import live_events
import state
import dashboard_data
import live_runtime
from _common import append_jsonl


class TestDashboard(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory(prefix="dashboard_test_")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "experiments").mkdir()
        state.update_state(self.root, {"stage": "method"})

    def test_demo_has_no_filesystem_side_effects(self) -> None:
        before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        snap = live_dashboard.run_demo_burst(self.root)
        self.assertTrue(snap["demo"])
        for aid in ("lit-reviewer", "method-theorist", "codex-reviewer", "experiment-coder"):
            self.assertEqual(snap["fleet"]["seats"][aid]["status"], "RUNNING")
        self.assertEqual(sum(s["status"] == "RUNNING" for s in snap["fleet"]["seats"].values()), len(snap["events"]))
        after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_snapshot_reports_gate_failures_and_live_logs(self) -> None:
        exp = self.root / "experiments" / "still_running"
        exp.mkdir()
        (exp / "run.log").write_text("epoch 1", encoding="utf-8")
        snap = live_events.build_snapshot(self.root)
        self.assertFalse(snap["gate_ready"])
        self.assertIn("still_running", snap["log_experiments"])
        self.assertFalse(snap["artifacts"]["method/proposal.md"]["exists"])
        with patch("orchestrator.check_stage_exit_gate", side_effect=ValueError("broken evidence")):
            broken = live_events.build_snapshot(self.root)
        self.assertIsNone(broken["gate_ready"])
        self.assertIn("broken evidence", broken["snapshot_errors"][0])

    def test_debate_verdict_uses_full_document(self) -> None:
        folder = self.root / "method" / "debate"
        folder.mkdir(parents=True)
        (folder / "round_1_critic.md").write_text("review\n" * 300 + "\n**VERDICT: GO**\n", encoding="utf-8")
        (folder / "round_2_critic.md").write_text("Review without a verdict.", encoding="utf-8")
        rounds = live_events.build_snapshot(self.root)["debate"]["rounds"]
        self.assertEqual(rounds[0]["verdict"], "GO")
        self.assertEqual(rounds[1]["verdict"], "PENDING")

    def test_artifact_changes_invalidate_stream_signature(self) -> None:
        before = live_dashboard._watch_signature(self.root)
        (self.root / "method").mkdir()
        (self.root / "method" / "proposal.md").write_text("new evidence", encoding="utf-8")
        self.assertNotEqual(before, live_dashboard._watch_signature(self.root))

    def test_two_sessions_same_role_do_not_stop_each_other(self) -> None:
        for session in ("one", "two"):
            live_events.process_claude_hook(self.root, {"hook_event_name": "SubagentStart", "session_id": session,
                                                       "agent_id": "same-id", "agent_type": "method-theorist"})
        live_events.process_claude_hook(self.root, {"hook_event_name": "SubagentStop", "session_id": "one", "agent_id": "same-id"})
        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        self.assertEqual(fleet["seats"]["method-theorist"]["status"], "RUNNING")
        self.assertEqual(fleet["seats"]["method-theorist"]["running_instances"], 1)
        self.assertEqual(len(fleet["instance_list"]), 2)
        live_events.process_claude_hook(self.root, {"hook_event_name": "SessionEnd", "session_id": "two"})
        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        self.assertNotEqual(fleet["seats"]["method-theorist"]["status"], "RUNNING")

    def test_heartbeat_has_fresh_stale_and_terminal_states_without_event_spam(self) -> None:
        proc = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(0.25)"])
        try:
            with live_runtime.RunHeartbeat(self.root, source="codex", agent="codex-reviewer", process=proc, interval=0.05):
                fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
                member = fleet["instance_list"][0]
                self.assertEqual(member["health"], "alive")
                self.assertEqual(member["pid"], proc.pid)
                stale = live_runtime.instance_health(member, now=live_runtime.epoch(member["last_heartbeat"]) + 30)
                self.assertEqual(stale["health"], "stale")
                proc.wait(timeout=3)
            fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
            self.assertEqual(fleet["instance_list"][0]["status"], "DONE")
            events = list(dashboard_data.iter_records(self.root / ".locks/live_events.jsonl"))
            self.assertEqual([e["event_type"] for e in events], ["ProcessStart", "ProcessEnd"])
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()

    def test_hook_activity_does_not_claim_process_is_alive(self) -> None:
        live_events.process_antigravity_hook(self.root, {"hookEventName": "SessionStart", "conversationId": "agy-session"})
        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        member = fleet["instance_list"][0]
        self.assertEqual(member["health"], "activity")
        self.assertEqual(live_runtime.instance_health(member, now=live_runtime.epoch(member["last_seen"]) + 180)["health"], "unknown")

    def test_wrapped_hook_shares_identity_with_owning_process(self) -> None:
        with patch.dict(os.environ, {"CV_LAB_SESSION_ID": "wrapped", "CV_LAB_INSTANCE_ID": "process", "CV_LAB_AGENT_ID": "method-theorist"}):
            live_events.emit_event(self.root, agent="method-theorist", source="claude", session_id="wrapped", instance_id="process", event_type="ProcessStart", status="RUNNING")
            live_events.process_claude_hook(self.root, {"hook_event_name": "PreToolUse", "session_id": "native-session", "tool_name": "Read"})
        fleet = live_events.load_fleet(self.root)
        self.assertEqual(len(fleet["instances"]), 1)
        self.assertEqual(next(iter(fleet["instances"].values()))["tool"], "Read")

    def test_full_history_pagination_has_stable_cursor_and_global_ranking(self) -> None:
        path = self.root / "experiments/trajectory.jsonl"
        for i in range(125):
            append_jsonl(path, {"experiment": f"run-{i}", "metric_key": "score", "metric_value": 200 - i,
                               "returncode": 0, "decision": "KEEP", "ts": str(i)})
        first = dashboard_data.history_page(self.root, kind="runs", limit=25)
        self.assertEqual(first["total"], 125)
        self.assertEqual(first["items"][0]["history_id"], 124)
        append_jsonl(path, {"experiment": "new", "metric_key": "score", "metric_value": 1, "returncode": 0})
        second = dashboard_data.history_page(self.root, kind="runs", offset=25, limit=25, until=first["cursor"])
        self.assertEqual(second["total"], 125)
        self.assertEqual(second["items"][0]["history_id"], 99)
        overview = dashboard_data.run_overview(self.root, {"target_metric": "score", "direction": "maximize"})
        self.assertEqual(overview["leaderboard"][0]["experiment"], "run-0")
        self.assertEqual(overview["summary"]["total"], 126)
        self.assertEqual(len(overview["latest"]), 50)

    def test_comparison_respects_baseline_time_metric_direction_and_zero(self) -> None:
        rows = [
            {"experiment":"baseline","metric_key":"loss","metric_value":10,"returncode":0,"metrics":{"params_m":5}},
            {"experiment":"candidate","metric_key":"loss","metric_value":8,"returncode":0,"metrics":{"params_m":6}},
            {"experiment":"baseline","metric_key":"loss","metric_value":0,"returncode":0},
            {"experiment":"later","metric_key":"loss","metric_value":1,"returncode":0},
            {"experiment":"unrelated","metric_key":"accuracy","metric_value":0.9,"returncode":0},
        ]
        for row in rows:
            append_jsonl(self.root / "experiments/trajectory.jsonl", row)
        runs = list(dashboard_data.annotated_runs(self.root, "minimize"))
        self.assertEqual(runs[1]["comparison"]["improvement"], 2)
        self.assertEqual(runs[1]["comparison"]["costs"]["params_m"]["ratio"], 1.2)
        self.assertEqual(runs[3]["comparison"]["improvement"], -1)
        self.assertIsNone(runs[3]["comparison"]["improvement_pct"])
        self.assertIsNone(runs[4]["comparison"]["baseline"])

    def test_evidence_chunks_preserve_vietnamese_and_reject_hidden_or_outside_files(self) -> None:
        folder = self.root / "method"
        folder.mkdir()
        text = "đề xuất tốt" * 30
        (folder / "proposal.md").write_text(text, encoding="utf-8")
        chunks, offset = [], 0
        while True:
            page = dashboard_data.read_evidence(self.root, "method/proposal.md", offset=offset, limit=5)
            chunks.append(page["text"])
            offset = page["next_offset"]
            if not page["has_more"]:
                break
        self.assertEqual("".join(chunks), text)
        for path in ("../findings.md", ".locks/live_fleet.json", "method/../../private.md", "method/.private/secret.md", "C:/private.md"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                dashboard_data.evidence_path(self.root, path)
        listing = dashboard_data.evidence_page(self.root)
        self.assertIn("method/proposal.md", listing["items"])

    def test_gpu_reports_real_values_and_unavailable_cli(self) -> None:
        with patch("shutil.which", return_value="nvidia-smi"), patch("subprocess.run", return_value=subprocess.CompletedProcess([], 0, '0, Test GPU, 37, 512, 8192, 49\n', "")):
            gpu = dashboard_data.gpu_snapshot(refresh=True)
        self.assertTrue(gpu["available"])
        self.assertEqual(gpu["devices"][0]["memory_used_mib"], 512)
        with patch("shutil.which", return_value=None):
            self.assertFalse(dashboard_data.gpu_snapshot(refresh=True)["available"])

    def test_history_evidence_and_diagnostics_http_endpoints(self) -> None:
        (self.root / "method").mkdir()
        (self.root / "method/proposal.md").write_text("Đề xuất thật", encoding="utf-8")
        (self.root / "to_human").mkdir()
        (self.root / "to_human/report.html").write_text("<h1>Report</h1><script>bad()</script>", encoding="utf-8")
        server = live_dashboard.start_server(self.root, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            self.assertEqual(json.loads(urllib.request.urlopen(base + "/api/history?kind=events").read())["total"], 0)
            doc = json.loads(urllib.request.urlopen(base + "/api/evidence?path=method/proposal.md").read())
            self.assertEqual(doc["text"], "Đề xuất thật")
            with urllib.request.urlopen(base + "/api/evidence/raw?path=to_human/report.html") as response:
                self.assertIn("sandbox", response.headers["Content-Security-Policy"])
            for url in ("/api/evidence?path=../private.md", "/api/history?offset=bad", "/api/history?kind=unknown"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(base + url)
                self.assertEqual(caught.exception.code, 400)
            self.assertIn(b"renderInstances", urllib.request.urlopen(base + "/dashboard-ops.js").read())
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_process_output_is_readable_before_exit_and_timeout_closes_instance(self) -> None:
        log = self.root / "experiments/live/run.log"
        stop = self.root / "release"
        result = []
        worker = "import time; from pathlib import Path; print('running now', flush=True)\nwhile not Path('release').exists(): time.sleep(.02)"
        thread = threading.Thread(target=lambda: result.append(live_runtime.run_tracked(
            [sys.executable, "-c", worker], self.root, agent="experiment-coder", source="harness", task="test worker", live_log=log, timeout=4)))
        thread.start()
        try:
            deadline = time.monotonic() + 3
            while time.monotonic() < deadline:
                if log.is_file() and "running now" in log.read_text(encoding="utf-8"):
                    break
                time.sleep(.02)
            self.assertIn("running now", dashboard_data.tail_text(log))
            self.assertTrue(thread.is_alive())
        finally:
            stop.write_text("stop")
            thread.join(timeout=5)
        self.assertEqual(result[0][0], 0)
        code, timed_out, _ = live_runtime.run_tracked([sys.executable, "-c", "import time; time.sleep(2)"], self.root,
                                                     agent="codex-reviewer", source="codex", task="timeout test", timeout=.1)
        self.assertEqual(code, 124)
        self.assertTrue(timed_out)
        member = next(v for v in live_events.load_fleet(self.root)["instances"].values() if v["source"] == "codex")
        self.assertEqual(member["status"], "ERROR")

    def test_repeated_experiment_keeps_immutable_evidence_for_each_run(self) -> None:
        import exp_runner
        script = "import json,os; from pathlib import Path; Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps({'score':1.0})); print('first evidence')"
        self.assertEqual(exp_runner.run_experiment(self.root, "baseline", [sys.executable, "-c", script], metric_key="score", is_baseline=True), 0)
        rows = list(dashboard_data.iter_records(self.root / "experiments/trajectory.jsonl"))
        first = self.root / rows[0]["log"]
        before = first.read_bytes()
        self.assertEqual(exp_runner.run_experiment(self.root, "baseline", [sys.executable, "-c", script.replace('first evidence', 'second evidence')], metric_key="score", is_baseline=True), 0)
        rows = list(dashboard_data.iter_records(self.root / "experiments/trajectory.jsonl"))
        self.assertNotEqual(rows[0]["log"], rows[1]["log"])
        self.assertEqual(first.read_bytes(), before)
        self.assertIn("second evidence", (self.root / rows[1]["log"]).read_text())

    def test_http_rejects_bad_actions_and_cross_origin_requests(self) -> None:
        server = live_dashboard.start_server(self.root, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            for payload, headers, code in (
                (b'{"action":"missing"}', {}, 400),
                (b'[]', {}, 400),
                (b'{"action":"report_html"}', {"Origin": "http://example.invalid"}, 403),
            ):
                req = urllib.request.Request(base + "/api/action", data=payload, headers={"Content-Type": "application/json", **headers})
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(caught.exception.code, code)
            with patch("live_dashboard._handle_action", side_effect=RuntimeError("export failed")):
                req = urllib.request.Request(base + "/api/action", data=b'{"action":"report_html"}')
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(req, timeout=5)
                self.assertEqual(caught.exception.code, 500)
            (self.root / "run.log").write_text("private root log", encoding="utf-8")
            data = json.loads(urllib.request.urlopen(base + "/api/log?exp=..", timeout=5).read())
            self.assertNotIn("private root log", data["text"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_agent_inspector_captures_reasoning_diffs_comms_and_guards_transcript_paths(self) -> None:
        transcript = self.root / "session_trace.jsonl"
        transcript.write_text(
            json.dumps({
                "type": "assistant",
                "timestamp": "2026-12-01T10:00:00Z",
                "message": {
                    "role": "assistant",
                    "content": [
                        {"type": "thinking", "thinking": "Derive gradient bound for adaptive IoU loss."},
                        {"type": "text", "text": "Updated loss clamp in src/loss.py."},
                    ],
                },
            }) + "\n",
            encoding="utf-8",
        )
        outside = Path(self.root.parent) / f"{self.root.name}_outside.jsonl"
        outside.write_text(json.dumps({"role": "assistant", "content": "SECRET_OUTSIDE_DATA"}) + "\n", encoding="utf-8")
        self.addCleanup(lambda: outside.unlink(missing_ok=True))

        live_events.process_claude_hook(self.root, {
            "hook_event_name": "PreToolUse", "session_id": "s1", "tool_name": "Agent",
            "tool_input": {"subagent_type": "method-theorist", "description": "Fix loss stability", "prompt": "Check zero division"},
        })
        live_events.process_claude_hook(self.root, {
            "hook_event_name": "SubagentStart", "session_id": "s1", "agent_id": "sub-1",
            "agent_type": "method-theorist", "description": "Fix loss stability", "prompt": "Check zero division",
        })
        live_events.process_claude_hook(self.root, {
            "hook_event_name": "PreToolUse", "session_id": "s1", "agent_id": "sub-1",
            "agent_type": "method-theorist", "transcript_path": str(transcript), "tool_name": "Edit",
            "tool_input": {"file_path": "src/loss.py", "old_string": "union + 1e-7", "new_string": "union.clamp(min=1e-6)"},
        })
        live_events.process_claude_hook(self.root, {
            "hook_event_name": "SubagentStop", "session_id": "s1", "agent_id": "sub-1",
            "agent_type": "method-theorist", "last_assistant_message": "Lemma 1 proven and src/loss.py patched.",
        })
        live_events.process_antigravity_hook(self.root, {
            "hookEventName": "PreInvocation", "conversationId": "agy-1", "modelName": "gemini-3-pro",
            "lastUserInput": "Extract baseline tables", "transcriptPath": str(outside),
        })
        live_events.process_antigravity_hook(self.root, {
            "hookEventName": "PreToolUse", "conversationId": "agy-1",
            "toolCall": {"name": "edit_file", "args": {"Path": "src/train.py", "Target": "lr=0.1", "Replacement": "lr=0.05"}},
        })
        live_events.process_antigravity_hook(self.root, {
            "hookEventName": "PreToolUse", "conversationId": "agy-1",
            "toolCall": {"name": "invoke_subagent", "args": {"TypeName": "research", "Role": "Paper Scout", "Prompt": "Find CIoU ablation"}},
        })

        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        m_view = dashboard_data.inspect_agent(self.root, fleet, agent="method-theorist")
        self.assertTrue(any("Derive gradient bound" in r["text"] for r in m_view["reasoning"]))
        self.assertTrue(any(h["new"] == "union.clamp(min=1e-6)" for d in m_view["diffs"] for h in d["hunks"]))
        self.assertTrue(any(c["from_agent"] == "coordinator" and c["to_agent"] == "method-theorist" for c in m_view["comms"]))
        self.assertTrue(any(c["from_agent"] == "method-theorist" and c["to_agent"] == "coordinator" for c in m_view["comms"]))

        c_view = dashboard_data.inspect_agent(self.root, fleet, agent="coordinator")
        self.assertTrue(any(c["to_agent"] == "method-theorist" and "Check zero division" in c["body"] for c in c_view["comms"]))

        a_view = dashboard_data.inspect_agent(self.root, fleet, agent="antigravity")
        self.assertFalse(any("SECRET_OUTSIDE_DATA" in r.get("text", "") for r in a_view["reasoning"]))
        self.assertEqual(a_view["transcripts"], [])
        self.assertTrue(any("Extract baseline tables" in r["text"] for r in a_view["reasoning"]))
        self.assertTrue(any(d["file"] == "src/train.py" for d in a_view["diffs"]))
        self.assertTrue(any(c["tool"] == "invoke_subagent" for c in a_view["comms"]))

        code, _, _ = live_runtime.run_tracked([sys.executable, "-c", "print('inspector-log-check')"],
                                              self.root, source="codex", agent="codex-reviewer", task="audit check")
        self.assertEqual(code, 0)
        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        x_view = dashboard_data.inspect_agent(self.root, fleet, agent="codex-reviewer")
        self.assertTrue(any("inspector-log-check" in lg["text"] for lg in x_view["logs"]))

        agy_tx = self.root / "transcript_full.jsonl"
        agy_tx.write_text(
            "\n".join([
                json.dumps({"type": "SYSTEM_MESSAGE", "created_at": "2026-12-01T17:00:00Z", "content": ["noise"]}),
                json.dumps({"type": "USER_INPUT", "created_at": "2026-12-01T17:00:01Z", "content": "Analyze gradient bound"}),
                json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-01T17:00:02Z", "model": "gemini-3", "thinking": "Clamp denominator to 1e-6.", "tool_calls": [{"name": "read_file", "args": {"Path": "src/loss.py"}}]}),
                json.dumps({"type": "GENERIC", "created_at": "2026-12-01T17:00:03Z", "content": ["Created At: 2026-12-01", "Completed At: 2026-12-01"]}),
                json.dumps({"type": "PLANNER_RESPONSE", "created_at": "2026-12-01T17:00:04Z", "model": "gemini-3", "thinking": "Checked bounds cleanly.", "content": "Done checking bounds."}),
            ]) + "\n",
            encoding="utf-8",
        )
        for empty_or_dup in ("", "Analyze gradient bound", "Analyze gradient bound", "Analyze gradient bound"):
            live_events.process_antigravity_hook(self.root, {
                "hookEventName": "PreInvocation", "conversationId": "agy-clean",
                "modelName": "gemini-3", "lastUserInput": empty_or_dup, "transcriptPath": str(agy_tx),
            })
        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        clean_view = dashboard_data.inspect_agent(self.root, fleet, agent="antigravity", session_id="agy-clean")
        prompts = [r for r in clean_view["reasoning"] if r["role"] == "user"]
        self.assertEqual(len(prompts), 1)
        self.assertFalse(any("Created At:" in r.get("text", "") for r in clean_view["reasoning"]))
        self.assertFalse(any(r.get("text") == "Antigravity reasoning" for r in clean_view["reasoning"]))
        self.assertTrue(any(r["role"] == "thinking" and r["ts"] == "2026-12-01T17:00:02Z" for r in clean_view["reasoning"]))
        self.assertTrue(any(r["role"] == "assistant" and "Done checking bounds." in r["text"] for r in clean_view["reasoning"]))
        self.assertTrue(any(t["tool"] == "read_file" for t in clean_view["tools"]))

        server = live_dashboard.start_server(self.root, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"
        try:
            live_resp = json.loads(urllib.request.urlopen(base + "/api/agent-inspector?agent=method-theorist").read())
            self.assertFalse(live_resp["demo"])
            self.assertTrue(live_resp["diffs"])
            before = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
            demo_resp = json.loads(urllib.request.urlopen(base + "/api/agent-inspector?demo=1&agent=antigravity").read())
            self.assertTrue(demo_resp["demo"])
            self.assertEqual(demo_resp["agent"], "antigravity")
            after = {p.relative_to(self.root): p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
            self.assertEqual(before, after)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_web_composer_projects_chatgpt_packing_and_verified_import(self) -> None:
        server = live_dashboard.start_server(self.root, port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_address[1]}"

        def post(url: str, payload: dict) -> tuple[int, dict]:
            req = urllib.request.Request(base + url, data=json.dumps(payload).encode("utf-8"), headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=5) as resp:
                    return resp.status, json.loads(resp.read())
            except urllib.error.HTTPError as err:
                return err.code, json.loads(err.read())

        try:
            code, created = post("/api/composer", {
                "op": "create_project", "slug": "alpha-iou", "audit_mode": "fast",
                "topic": "Scale-invariant IoU", "target_metric": "val_map", "direction": "maximize",
            })
            self.assertEqual(code, 200)
            self.assertEqual(created["active_slug"], "alpha-iou")

            snap = json.loads(urllib.request.urlopen(base + "/api/snapshot").read())
            self.assertEqual(snap["state"]["project_slug"], "alpha-iou")
            self.assertEqual(snap["state"]["stage"], "intake")

            code, adv = post("/api/composer", {"op": "advance_stage"})
            self.assertEqual(code, 200)
            self.assertEqual(adv["stage"], "lit_review")

            code, bad_tgt = post("/api/composer", {"op": "import_result", "target": "../secret.md", "content": "x"})
            self.assertEqual(code, 400)
            self.assertIn("không được phép", bad_tgt["message"])

            alpha_root = self.root / "projects" / "alpha-iou"
            (alpha_root / "literature" / "references.bib").write_text("@article{ciou2020, title={{CIoU Loss}}, year={2020}}\n", encoding="utf-8")

            code, packed = post("/api/composer", {
                "op": "pack_prompt", "target_brain": "chatgpt", "user_request": "Đề xuất loss mới tránh chia 0",
                "include_artifacts": True, "save_to_handoff": True,
            })
            self.assertEqual(code, 200)
            prompt = packed["packet"]["prompt"]
            self.assertIn("CHATGPT WEB", prompt)
            self.assertIn("ciou2020", prompt)
            self.assertIn("Đề xuất loss mới tránh chia 0", prompt)
            self.assertTrue((alpha_root / ".locks" / "next_prompt.md").is_file())

            code, imp = post("/api/composer", {
                "op": "import_result", "target": "method/proposal.md", "mode": "replace", "source_label": "chatgpt-web",
                "content": "## Proposal\nOur method achieves SOTA 99.9% mAP without proof.\n",
            })
            self.assertEqual(code, 200)
            self.assertFalse(imp["grounding"]["passed"])
            self.assertGreater(imp["grounding"]["flagged_count"], 0)
            self.assertTrue((alpha_root / "method" / "proposal.md").is_file())
            self.assertFalse((self.root / "method" / "proposal.md").is_file())

            inspector = json.loads(urllib.request.urlopen(base + "/api/agent-inspector?agent=lit-reviewer").read())
            self.assertTrue(any(c.get("from_agent") == "chatgpt-web" for c in inspector["comms"]))

            code, switched = post("/api/composer", {"op": "switch_project", "slug": "default"})
            self.assertEqual(code, 200)
            self.assertEqual(switched["active_slug"], "default")
            snap_root = json.loads(urllib.request.urlopen(base + "/api/snapshot").read())
            self.assertEqual(snap_root["state"]["project_slug"], "")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

    def test_hook_cli_decodes_utf8_vietnamese_stdin_without_mojibake(self) -> None:
        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        text_vn = "làm 4. Có nên làm thêm ô nhập yêu cầu & gửi việc"
        payload = json.dumps({
            "hookEventName": "PreInvocation",
            "conversationId": "conv-vn-1",
            "modelName": "gemini-4",
            "lastUserInput": text_vn,
        }, ensure_ascii=False).encode("utf-8")
        proc = subprocess.run(
            [sys.executable, str(Path(__file__).resolve().parents[1] / "bin" / "live_events.py"),
             "--root", str(self.root), "antigravity-hook", "--event", "PreInvocation"],
            input=payload,
            capture_output=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0)
        events = list(dashboard_data.iter_records(self.root / ".locks" / "live_events.jsonl"))
        self.assertEqual(events[-1]["task"], text_vn)
        self.assertNotIn("Ã", events[-1]["task"])

    def test_codex_and_claude_hook_configs_and_codex_cli_events(self) -> None:
        lab_root = Path(__file__).resolve().parents[1]
        codex_cfg = json.loads((lab_root / ".codex" / "hooks.json").read_text(encoding="utf-8"))
        claude_cfg = json.loads((lab_root / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertIn("hooks", codex_cfg)
        self.assertIn("hooks", claude_cfg)
        for ev_name in ("SessionStart", "UserPromptSubmit", "PreModelRequest", "PreToolUse", "PostToolUse", "Stop", "SessionEnd"):
            self.assertIn(ev_name, codex_cfg["hooks"])
        for ev_name in ("SessionStart", "UserPromptSubmit", "PreToolUse", "PostToolUse", "Stop", "SessionEnd"):
            self.assertIn(ev_name, claude_cfg["hooks"])
        for ev_name in ("PreToolUse", "PostToolUse"):
            matchers = [g.get("matcher") for g in codex_cfg["hooks"][ev_name]]
            self.assertIn(".*", matchers)
            self.assertNotIn("*", matchers)

        (self.root / ".codex").mkdir(parents=True, exist_ok=True)
        (self.root / ".codex" / "hooks.json").write_text((lab_root / ".codex" / "hooks.json").read_text(encoding="utf-8"), encoding="utf-8")
        (self.root / ".claude").mkdir(parents=True, exist_ok=True)
        (self.root / ".claude" / "settings.json").write_text((lab_root / ".claude" / "settings.json").read_text(encoding="utf-8"), encoding="utf-8")
        conns = {c["source"]: c for c in dashboard_data.connection_snapshot(self.root, {"instance_list": []})}
        self.assertTrue(conns["codex"]["hook_configured"])
        self.assertTrue(conns["claude"]["hook_configured"])

        env = {k: v for k, v in os.environ.items() if k not in ("PYTHONUTF8", "PYTHONIOENCODING")}
        script = str(lab_root / "bin" / "live_events.py")
        patch_txt = "*** Begin Patch\n*** Update File: src/loss.py\n@@\n-den = w * h\n+den = (w * h).clamp(min=1e-6)\n*** End Patch"
        codex_payloads = [
            {"hook_event_name": "SessionStart", "session_id": "codex-s1", "model": "gpt-5.3-codex"},
            {"hook_event_name": "UserPromptSubmit", "session_id": "codex-s1", "prompt": "Kiểm tra đạo hàm & zero division"},
            {"hook_event_name": "PreModelRequest", "session_id": "codex-s1", "model": "gpt-5.3-codex"},
            {"hook_event_name": "PreToolUse", "session_id": "codex-s1", "tool_name": "exec_command", "tool_input": {"cmd": "python bin/env_doctor.py"}},
            {"hook_event_name": "PostToolUse", "session_id": "codex-s1", "tool_name": "exec_command", "tool_input": {"cmd": "python bin/env_doctor.py"}, "tool_response": {"stdout": "Summary: 0 error(s)"}},
            {"hook_event_name": "PreToolUse", "session_id": "codex-s1", "tool_name": "apply_patch", "tool_input": {"input": patch_txt}},
            {"hook_event_name": "Stop", "session_id": "codex-s1", "last_assistant_message": "Đã kiểm tra xong gradient."},
        ]
        for pl in codex_payloads:
            proc = subprocess.run(
                [sys.executable, script, "--root", str(self.root), "codex-hook"],
                input=json.dumps(pl, ensure_ascii=False).encode("utf-8"),
                capture_output=True,
                env=env,
                timeout=10,
            )
            self.assertEqual(proc.returncode, 0)
            self.assertEqual(proc.stdout.decode("utf-8", "replace").strip(), "{}")

        fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        x_view = dashboard_data.inspect_agent(self.root, fleet, agent="codex-reviewer")
        self.assertTrue(any(i.get("source") == "codex" and i.get("session_id") == "codex-s1" for i in x_view["instances"]))
        self.assertTrue(any(r.get("role") == "user" and "Kiểm tra đạo hàm & zero division" in r.get("text", "") for r in x_view["reasoning"]))
        self.assertTrue(any(r.get("role") == "assistant" and "Đã kiểm tra xong gradient." in r.get("text", "") for r in x_view["reasoning"]))
        self.assertTrue(any(d.get("file") == "src/loss.py" and d.get("tool") == "apply_patch" and any(h.get("new") == "den = (w * h).clamp(min=1e-6)" for h in d.get("hunks", [])) for d in x_view["diffs"]))
        self.assertTrue(any(t.get("tool") == "exec_command" and "env_doctor.py" in t.get("args_preview", "") and "0 error(s)" in t.get("output_preview", "") for t in x_view["tools"]))

        end_proc = subprocess.run(
            [sys.executable, script, "--root", str(self.root), "codex-hook"],
            input=json.dumps({"hook_event_name": "SessionEnd", "session_id": "codex-s1"}).encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(end_proc.returncode, 0)
        ended_fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        ended_codex = [i for i in ended_fleet["instance_list"] if i.get("session_id") == "codex-s1"]
        self.assertEqual(len(ended_codex), 1)
        self.assertEqual(ended_codex[0]["status"], "DONE")

        claude_up = subprocess.run(
            [sys.executable, script, "--root", str(self.root), "hook"],
            input=json.dumps({"hook_event_name": "UserPromptSubmit", "session_id": "claude-s1", "prompt": "Thiết kế phương pháp mới"}, ensure_ascii=False).encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(claude_up.returncode, 0)
        claude_end = subprocess.run(
            [sys.executable, script, "--root", str(self.root), "hook"],
            input=json.dumps({"hook_event_name": "SessionEnd", "session_id": "claude-s1"}).encode("utf-8"),
            capture_output=True,
            env=env,
            timeout=10,
        )
        self.assertEqual(claude_end.returncode, 0)
        ended_claude_fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        c_inst = [i for i in ended_claude_fleet["instance_list"] if i.get("session_id") == "claude-s1"]
        self.assertEqual(len(c_inst), 1)
        self.assertEqual(c_inst[0]["status"], "DONE")

    def test_codex_and_claude_rollout_discovery_and_transcript_parsing(self) -> None:
        base_ext = self.root.parent / "ext_sessions_fixture"
        codex_day = base_ext / "codex_sessions" / "2026" / "12" / "02"
        codex_day.mkdir(parents=True, exist_ok=True)
        claude_proj = base_ext / "claude_projects" / "proj-match"
        claude_other = base_ext / "claude_projects" / "proj-other"
        claude_proj.mkdir(parents=True, exist_ok=True)
        claude_other.mkdir(parents=True, exist_ok=True)

        codex_match = codex_day / "rollout-match.jsonl"
        codex_match.write_text(
            "\n".join([
                json.dumps({"timestamp": "2026-12-02T01:00:00Z", "type": "session_meta", "payload": {"session_id": "cx-ext-1", "cwd": str(self.root)}}),
                json.dumps({"timestamp": "2026-12-02T01:00:01Z", "type": "turn_context", "payload": {"cwd": str(self.root), "model": "gpt-5.3-codex"}}),
                json.dumps({"timestamp": "2026-12-02T01:00:02Z", "type": "response_item", "payload": {"type": "message", "role": "developer", "content": [{"type": "input_text", "text": "SYSTEM_INSTRUCTIONS_NOISE"}]}}),
                json.dumps({"timestamp": "2026-12-02T01:00:03Z", "type": "response_item", "payload": {"type": "reasoning", "summary": [{"type": "summary_text", "text": "Checking Cauchy-Schwarz bound."}], "encrypted_content": "gAAAAAB_ENCRYPTED_BLOB"}}),
                json.dumps({"timestamp": "2026-12-02T01:00:04Z", "type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Audit loss stability"}]}}),
                json.dumps({"timestamp": "2026-12-02T01:00:05Z", "type": "response_item", "payload": {"type": "custom_tool_call", "name": "apply_patch", "input": "*** Begin Patch\n*** Update File: method/formula.py\n@@\n-x / d\n+x / d.clamp(min=1e-6)\n*** End Patch"}}),
                json.dumps({"timestamp": "2026-12-02T01:00:06Z", "type": "response_item", "payload": {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": "Patched denominator clamp."}]}}),
                json.dumps({"timestamp": "2026-12-02T01:00:07Z", "type": "event_msg", "payload": {"type": "token_count", "info": {"total_tokens": 999}}}),
                json.dumps({"timestamp": "2026-12-02T01:00:08Z", "type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "Patched denominator clamp."}}),
            ]) + "\n",
            encoding="utf-8",
        )
        codex_other = codex_day / "rollout-other.jsonl"
        codex_other.write_text(
            "\n".join([
                json.dumps({"timestamp": "2026-12-02T01:00:00Z", "type": "session_meta", "payload": {"session_id": "cx-other", "cwd": str(self.root.parent / "unrelated-repo")}}),
                json.dumps({"timestamp": "2026-12-02T01:00:01Z", "type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "UNRELATED_CODEX_PROMPT"}]}}),
            ]) + "\n",
            encoding="utf-8",
        )

        claude_match = claude_proj / "cl-ext-1.jsonl"
        claude_match.write_text(
            "\n".join([
                json.dumps({"type": "permission-mode", "permissionMode": "default"}),
                json.dumps({"type": "file-history-snapshot", "snapshot": {"trackedFileBackups": {}}}),
                json.dumps({"type": "attachment", "attachment": {"type": "hook_context"}}),
                json.dumps({"type": "user", "cwd": str(self.root), "sessionId": "cl-ext-1", "timestamp": "2026-12-02T01:00:01Z", "message": {"role": "user", "content": [{"type": "text", "text": "Design method proposal"}]}}),
                json.dumps({"type": "user", "cwd": str(self.root), "sessionId": "cl-ext-1", "timestamp": "2026-12-02T01:00:02Z", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "RAW_TOOL_DUMP"}]}}),
                json.dumps({"type": "assistant", "cwd": str(self.root), "sessionId": "cl-ext-1", "timestamp": "2026-12-02T01:00:03Z", "message": {"model": "claude-opus-4-5", "role": "assistant", "content": [{"type": "thinking", "thinking": "Verify convexity condition."}, {"type": "text", "text": "Drafted method section."}, {"type": "tool_use", "name": "Edit", "input": {"file_path": "method/proposal.md"}}]}}),
            ]) + "\n",
            encoding="utf-8",
        )
        claude_other_f = claude_other / "cl-other.jsonl"
        claude_other_f.write_text(
            json.dumps({"type": "user", "cwd": str(self.root.parent / "unrelated-claude"), "sessionId": "cl-other", "timestamp": "2026-12-02T01:00:01Z", "message": {"role": "user", "content": "UNRELATED_CLAUDE_PROMPT"}}) + "\n",
            encoding="utf-8",
        )

        empty_fleet = live_runtime.summarize_fleet(live_events.load_fleet(self.root))
        x_view = dashboard_data.inspect_agent(
            self.root,
            empty_fleet,
            agent="codex-reviewer",
            codex_dir=base_ext / "codex_sessions",
            claude_dir=base_ext / "claude_projects",
        )
        self.assertEqual(x_view["seat"].get("model"), "gpt-5.3-codex")
        self.assertTrue(any(i.get("session_id") == "cx-ext-1" for i in x_view["instances"]))
        self.assertFalse(any(i.get("session_id") == "cx-other" for i in x_view["instances"]))
        self.assertTrue(any(r.get("role") == "thinking" and "Checking Cauchy-Schwarz bound." in r.get("text", "") for r in x_view["reasoning"]))
        self.assertTrue(any(r.get("role") == "user" and "Audit loss stability" in r.get("text", "") for r in x_view["reasoning"]))
        patched_replies = [r for r in x_view["reasoning"] if r.get("role") == "assistant" and "Patched denominator clamp." in r.get("text", "")]
        self.assertEqual(len(patched_replies), 1)
        self.assertFalse(any("SYSTEM_INSTRUCTIONS_NOISE" in r.get("text", "") or "gAAAAAB_ENCRYPTED_BLOB" in r.get("text", "") or "UNRELATED_CODEX_PROMPT" in r.get("text", "") for r in x_view["reasoning"]))
        self.assertTrue(any(t.get("tool") == "apply_patch" for t in x_view["tools"]))
        self.assertTrue(any(d.get("file") == "method/formula.py" and any(h.get("new") == "x / d.clamp(min=1e-6)" for h in d.get("hunks", [])) for d in x_view["diffs"]))

        c_view = dashboard_data.inspect_agent(
            self.root,
            empty_fleet,
            agent="coordinator",
            codex_dir=base_ext / "codex_sessions",
            claude_dir=base_ext / "claude_projects",
        )
        self.assertEqual(c_view["seat"].get("model"), "claude-opus-4-5")
        self.assertTrue(any(i.get("session_id") == "cl-ext-1" for i in c_view["instances"]))
        self.assertFalse(any(i.get("session_id") == "cl-other" for i in c_view["instances"]))
        self.assertTrue(any(r.get("role") == "user" and "Design method proposal" in r.get("text", "") for r in c_view["reasoning"]))
        self.assertTrue(any(r.get("role") == "thinking" and "Verify convexity condition." in r.get("text", "") for r in c_view["reasoning"]))
        self.assertTrue(any(r.get("role") == "assistant" and "Drafted method section." in r.get("text", "") for r in c_view["reasoning"]))
        self.assertFalse(any("RAW_TOOL_DUMP" in r.get("text", "") or "UNRELATED_CLAUDE_PROMPT" in r.get("text", "") for r in c_view["reasoning"]))
        self.assertTrue(any(t.get("tool") == "Edit" for t in c_view["tools"]))


if __name__ == "__main__":
    unittest.main()
