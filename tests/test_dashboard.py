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


if __name__ == "__main__":
    unittest.main()
