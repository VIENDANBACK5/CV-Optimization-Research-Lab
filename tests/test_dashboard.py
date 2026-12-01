"""Regression checks for dashboard isolation, live evidence, and HTTP failures."""

from __future__ import annotations

import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "bin"))
import live_dashboard
import live_events
import state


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
