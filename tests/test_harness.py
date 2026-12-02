"""Cross-platform unit & integration tests for cv-opt-research-lab harness tools."""

from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bin"))
sys.path.insert(0, str(ROOT))

import _common        # noqa: E402
import bench_harness  # noqa: E402
import eval_guard     # noqa: E402
import exp_runner     # noqa: E402
import git_lab        # noqa: E402
import knowledge      # noqa: E402
import lit_fetch      # noqa: E402
import live_dashboard # noqa: E402
import live_events    # noqa: E402
import meta_learn     # noqa: E402
import orchestrator   # noqa: E402
import paper_audit    # noqa: E402
import pdf_extract    # noqa: E402
import plot_results   # noqa: E402
import project        # noqa: E402
import skill_bridge   # noqa: E402
import state          # noqa: E402
import sync_agents    # noqa: E402
import _bench_fixtures as fixtures
from src import sanity as cv_sanity  # noqa: E402


class TempWorkspaceMixin:
    def make_workspace(self) -> Path:
        tmp = Path(tempfile.mkdtemp(prefix="cv_lab_test_"))
        self.addCleanup(lambda: shutil.rmtree(tmp, ignore_errors=True))
        for d in [
            "literature/papers",
            "method",
            "experiments",
            "paper/figures",
            "src",
            ".claude/skills/demo",
            ".claude/agents",
        ]:
            (tmp / d).mkdir(parents=True, exist_ok=True)
        (tmp / "experiments" / "trajectory.jsonl").write_text("", encoding="utf-8")
        (tmp / "literature" / "references.bib").write_text("", encoding="utf-8")
        (tmp / "findings.md").write_text("# Findings\n\n## Lessons & Constraints\n", encoding="utf-8")
        (tmp / ".gitignore").write_text(".locks/\n.worktrees/\n", encoding="utf-8")
        (tmp / ".claude" / "skills" / "demo" / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
        (tmp / ".claude" / "agents" / "critic-gate.md").write_text(
            "---\nname: critic-gate\ndescription: Adversarial Reviewer\nmodel: sonnet\n---\nReview math.\n",
            encoding="utf-8",
        )
        state.main(["--root", str(tmp), "init"])
        return tmp


class TestStateAndLock(TempWorkspaceMixin, unittest.TestCase):
    def test_state_set_get_and_gate(self) -> None:
        ws = self.make_workspace()
        rc = state.main(["--root", str(ws), "set", "topic=ViT", "iteration=2", "baseline_reproduced=true"])
        self.assertEqual(rc, 0)
        doc = state.load_state(ws)
        self.assertEqual(doc["topic"], "ViT")
        self.assertEqual(doc["iteration"], 2)
        self.assertIs(doc["baseline_reproduced"], True)

        state.main(["--root", str(ws), "gate", "GO", "--note", "math checked"])
        doc = state.load_state(ws)
        self.assertEqual(doc["gate_decision"], "GO")
        self.assertEqual(doc["notes"], "math checked")

        # Invalid stage rejected
        rc_bad = state.main(["--root", str(ws), "set", "stage=invalid_phase"])
        self.assertEqual(rc_bad, 2)

    def test_concurrent_state_updates_preserve_keys(self) -> None:
        ws = self.make_workspace()
        errors: list[Exception] = []

        def worker(idx: int) -> None:
            try:
                state.update_state(ws, {f"k_{idx}": idx})
            except Exception as exc:
                errors.append(exc)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        self.assertEqual(errors, [])
        doc = state.load_state(ws)
        for i in range(10):
            self.assertEqual(doc[f"k_{i}"], i)


class TestLitFetchAndPdfExtract(TempWorkspaceMixin, unittest.TestCase):
    def test_parse_arxiv_atom_and_dedup_append(self) -> None:
        ws = self.make_workspace()
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <entry>
            <id>http://arxiv.org/abs/2010.11929v2</id>
            <published>2020-10-22T00:00:00Z</published>
            <title>An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale</title>
            <summary>Vision Transformer summary.</summary>
            <author><name>Alexey Dosovitskiy</name></author>
            <author><name>Lucas Beyer</name></author>
          </entry>
        </feed>"""
        recs = lit_fetch.parse_arxiv_atom(xml)
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0].arxiv_id, "2010.11929")
        self.assertEqual(recs[0].year, "2020")
        self.assertEqual(recs[0].key, "dosovitskiy2020image")

        bib = ws / "literature" / "references.bib"
        self.assertEqual(lit_fetch.append_bibtex(bib, recs), 1)
        self.assertEqual(lit_fetch.append_bibtex(bib, recs), 0)
        self.assertIn("dosovitskiy2020image", lit_fetch.existing_bib_keys(bib))

    def test_parse_crossref_conference_and_openalex(self) -> None:
        rec = lit_fetch.parse_crossref_item({
            "title": ["Deep Residual Learning for Image Recognition"],
            "DOI": "10.1109/CVPR.2016.90",
            "author": [{"given": "Kaiming", "family": "He"}],
            "issued": {"date-parts": [[2016, 6]]},
            "container-title": ["CVPR"],
        })
        self.assertIsNotNone(rec)
        assert rec is not None
        self.assertEqual(rec.key, "he2016deep")
        self.assertIn("@inproceedings{he2016deep,", rec.to_bibtex())

        oa = lit_fetch.parse_openalex_item({
            "title": "AdamW Weight Decay Regularization",
            "publication_year": 2019,
            "doi": "https://doi.org/10.1000/adamw",
            "authorships": [{"author": {"display_name": "Ilya Loshchilov"}}],
            "primary_location": {"source": {"display_name": "ICLR"}},
            "abstract_inverted_index": {"Decoupled": [0], "weight": [1], "decay": [2]},
        })
        self.assertIsNotNone(oa)
        assert oa is not None
        self.assertEqual(oa.abstract, "Decoupled weight decay")
        self.assertIn("@inproceedings{", oa.to_bibtex())

    def test_verify_bib_and_context_check(self) -> None:
        ws = self.make_workspace()
        bib = ws / "literature" / "references.bib"
        bib.write_text(
            "@inproceedings{he2016deep,\n"
            "  title={{Deep Residual Learning for Image Recognition}},\n"
            "  author={Kaiming He},\n"
            "  booktitle={CVPR},\n"
            "  year={2016},\n"
            "  doi={10.1109/CVPR.2016.90}\n"
            "}\n",
            encoding="utf-8",
        )
        tex = ws / "paper" / "main.tex"
        tex.write_text("Deep residual learning improves image recognition \\cite{he2016deep}.\n", encoding="utf-8")
        ok, errs, warns = lit_fetch.verify_bibtex(bib, online=False, tex_path=tex)
        self.assertTrue(ok, msg=f"errs={errs}")
        self.assertEqual(warns, [])

    @unittest.skipUnless(importlib.util.find_spec("pymupdf") is not None, "pymupdf not installed")
    def test_pdf_extract_real_pdf(self) -> None:
        import pymupdf  # type: ignore

        ws = self.make_workspace()
        pdf_p = ws / "literature" / "mini.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Abstract\nWe optimize bounding box IoU.\nTable 1: Main results.")
        doc.save(str(pdf_p))
        doc.close()

        summary = pdf_extract.extract_pdf(pdf_p, ws / "literature" / "extracted" / "mini", render_pages=True)
        self.assertEqual(summary["pages"], 1)
        self.assertEqual(summary["rendered_pages"], 1)
        self.assertTrue((ws / "literature" / "extracted" / "mini" / "full_text.md").is_file())
        self.assertTrue((ws / "literature" / "extracted" / "mini" / "clues.md").is_file())


class TestExpRunnerEvalGuardAndAudit(TempWorkspaceMixin, unittest.TestCase):
    def test_exp_runner_strict_bugs_and_eval_guard(self) -> None:
        ws = self.make_workspace()

        # 1. Blocked before baseline
        rc_blocked = exp_runner.run_experiment(
            ws, "h1", [sys.executable, "-c", "print('ok')"], require_baseline=True
        )
        self.assertEqual(rc_blocked, 3)

        # 2. Missing metrics.json or NaN/bool metrics must DISCARD even when rc == 0
        rc_no_json = exp_runner.run_experiment(
            ws, "no_json", [sys.executable, "-c", "print('ok')"], is_baseline=True
        )
        self.assertNotEqual(rc_no_json, 0)
        self.assertFalse(state.load_state(ws)["baseline_reproduced"])

        (ws / "experiments" / "bool_metric").mkdir(parents=True, exist_ok=True)
        rc_bool = exp_runner.run_experiment(
            ws,
            "bool_metric",
            [sys.executable, "-c", "import pathlib; pathlib.Path('experiments/bool_metric/metrics.json').write_text('{\"val_map\": true}')"],
            is_baseline=True,
            metric_key="val_map",
        )
        self.assertNotEqual(rc_bool, 0)

        (ws / "experiments" / "nan_json").mkdir(parents=True, exist_ok=True)
        rc_nan_json = exp_runner.run_experiment(
            ws,
            "nan_json",
            [sys.executable, "-c", "import pathlib; pathlib.Path('experiments/nan_json/metrics.json').write_text('{\"val_map\": NaN}')"],
            is_baseline=True,
            metric_key="val_map",
        )
        self.assertNotEqual(rc_nan_json, 0)

        # 3. Eval lock anti-tamper check
        eval_file = ws / "src" / "eval_fn.py"
        eval_file.write_text(
            "import json, os, pathlib\n"
            "pathlib.Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps({'val_map': 42.5, 'params_m': 10.0, 'flops_g': 20, 'epochs': 10}))\n",
            encoding="utf-8",
        )
        eval_guard.lock_eval(ws, ["src/eval_fn.py"])
        eval_file.write_text("# hacked\n", encoding="utf-8")
        rc_tamper = exp_runner.run_experiment(
            ws, "baseline", [sys.executable, "-c", "print('x')"], is_baseline=True, metric_key="val_map"
        )
        self.assertEqual(rc_tamper, 4)

        # Restore & re-verify
        eval_file.write_text(
            "import json, os, pathlib\n"
            "pathlib.Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps({'val_map': 42.5, 'params_m': 10.0, 'flops_g': 20, 'epochs': 10}))\n",
            encoding="utf-8",
        )
        rc_base = exp_runner.run_experiment(
            ws,
            "baseline",
            [sys.executable, "-c", "print('train done')"],
            eval_cmd=[sys.executable, "src/eval_fn.py"],
            is_baseline=True,
            require_eval_lock=True,
            fair_budget=True, seeds=[0, 1, 2], protocol_file=fixtures.protocol(ws, 'baseline'),
            metric_key="val_map",
        )
        self.assertEqual(rc_base, 0)
        self.assertTrue(state.load_state(ws)["baseline_reproduced"])
        baseline_id = _common.read_jsonl(ws / 'experiments/trajectory.jsonl')[-1]['run_id']

        # 4. Unfair budget cheat rejected
        rc_cheat = exp_runner.run_experiment(
            ws,
            "h_cheat",
            [sys.executable, "-c", "import json, pathlib; pathlib.Path('experiments/h_cheat/metrics.json').write_text(json.dumps({'val_map': 60.0, 'params_m': 50.0}))"],
            require_baseline=True,
            fair_budget=True,
            metric_key="val_map",
        )
        self.assertNotEqual(rc_cheat, 0)

        # 5. Multi-seed run passes and updates state
        seed_script = ws / 'src/fixture_candidate.py'
        seed_script.write_text("import json, os, pathlib; s=int(os.environ['CV_LAB_SEED']); pathlib.Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps({'val_map': 45.0 + 0.2*s, 'params_m': 10.2, 'flops_g': 20, 'epochs': 10}))", encoding='utf-8')
        rc_ms = exp_runner.run_experiment(
            ws,
            "h1",
            [sys.executable, str(seed_script)],
            require_baseline=True,
            fair_budget=True,
            seeds=[0, 1, 2],
            metric_key="val_map",
            protocol_file=fixtures.protocol(ws, 'candidate', baseline_id),
        )
        self.assertEqual(rc_ms, 0)
        doc = state.load_state(ws)
        self.assertTrue(doc["multi_seed_verified"])
        self.assertAlmostEqual(doc["best_value"], 45.2, places=3)

        # 6. Paper audit strict GO gate + table number grounding
        (ws / "literature" / "references.bib").write_text(
            "@misc{he2016deep, title={ResNet}, author={K. He}, year={2016}, url={https://arxiv.org/abs/1512.03385}}\n",
            encoding="utf-8",
        )
        (ws / "paper" / "figures" / "acc.png").write_bytes(b"\x89PNG\r\n\x1a\npng")
        tex = ws / "paper" / "main.tex"
        tex.write_text(
            "\\documentclass{article}\\begin{document}\n"
            "Test \\cite{he2016deep} and \\includegraphics{figures/acc.png}.\n"
            "\\begin{tabular}{lc}\n"
            "Baseline & 42.5 \\\\\n"
            "Ours & 45.2 \\\\\n"
            "\\end{tabular}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        # Should FAIL while gate_decision is pending
        passed_pending, errs_pending, _ = paper_audit.audit_paper(ws)
        self.assertFalse(passed_pending)
        self.assertTrue(any("gate_decision" in e for e in errs_pending))

        state.main(["--root", str(ws), "gate", "GO"])
        fixtures.paper_sources(ws, baseline_id, doc['best_run_id'])
        passed_ok, errs_ok, _ = paper_audit.audit_paper(ws, strict_rigor=True)
        self.assertTrue(passed_ok, msg=f"errs={errs_ok}")

        # Fabricated table number must FAIL
        tex.write_text(tex.read_text(encoding="utf-8").replace("45.2", "88.8"), encoding="utf-8")
        passed_fake, errs_fake, _ = paper_audit.audit_paper(ws)
        self.assertFalse(passed_fake)
        self.assertTrue(any("88.8" in e for e in errs_fake))

    @unittest.skipUnless(importlib.util.find_spec("matplotlib") is not None, "matplotlib not installed")
    def test_plot_results_generates_charts_and_manifest(self) -> None:
        ws = self.make_workspace()
        (ws / "experiments" / "baseline").mkdir(parents=True, exist_ok=True)
        exp_runner.run_experiment(
            ws,
            "baseline",
            [sys.executable, "-c", "import json, pathlib; pathlib.Path('experiments/baseline/metrics.json').write_text(json.dumps({'val_map': 40.0, 'flops_g': 15.0}))"],
            is_baseline=True,
            metric_key="val_map",
        )
        (ws / "experiments" / "h1").mkdir(parents=True, exist_ok=True)
        exp_runner.run_experiment(
            ws,
            "h1",
            [sys.executable, "-c", "import json, pathlib; pathlib.Path('experiments/h1/metrics.json').write_text(json.dumps({'val_map': 43.5, 'flops_g': 14.5}))"],
            require_baseline=True,
            metric_key="val_map",
        )
        manifest = plot_results.generate_figures(ws)
        self.assertIn("trajectory", manifest["figures"])
        self.assertIn("pareto", manifest["figures"])
        self.assertTrue((ws / "paper" / "figures" / "manifest.json").is_file())


class TestSyncSanityAndBenchmark(TempWorkspaceMixin, unittest.TestCase):
    def test_sync_skills_and_codex_roles(self) -> None:
        ws = self.make_workspace()
        skills, roles = sync_agents.sync_all(ws)
        self.assertEqual(skills, ["demo"])
        self.assertEqual(roles, ["critic-gate"])
        self.assertTrue((ws / ".agents" / "skills" / "demo" / "SKILL.md").is_file())
        self.assertTrue((ws / ".agents" / "roles" / "critic-gate.md").is_file())
        self.assertTrue((ws / ".agents" / "roles" / "README.md").is_file())

    def test_cv_sanity_bbox_and_seed(self) -> None:
        cv_sanity.set_deterministic_seed(123)
        self.assertEqual(cv_sanity.check_bbox_coordinates([[0.1, 0.2, 0.8, 0.9]], normalized=True), [])
        issues = cv_sanity.check_bbox_coordinates([[0.8, 0.2, 0.3, 0.9]], normalized=True)
        self.assertTrue(any("degenerate" in i for i in issues))

    def test_end_to_end_harness_benchmark(self) -> None:
        report = bench_harness.run_benchmark()
        self.assertTrue(report["passed"], msg=json.dumps(report, indent=2))

    def test_skill_bridge_routing_template_and_diagram_report(self) -> None:
        ws = self.make_workspace()
        fake_global = ws / "mock_global_skills"
        mpw = fake_global / "ml-paper-writing"
        (mpw / "references").mkdir(parents=True, exist_ok=True)
        (mpw / "templates" / "neurips2025").mkdir(parents=True, exist_ok=True)
        (mpw / "SKILL.md").write_text("---\nname: ml-paper-writing\ndescription: Write ML papers\n---\nBody\n", encoding="utf-8")
        (mpw / "references" / "writing-guide.md").write_text("# Writing Guide\n", encoding="utf-8")
        (mpw / "templates" / "neurips2025" / "neurips.sty").write_text("% sty\n", encoding="utf-8")
        (mpw / "templates" / "neurips2025" / "main.tex").write_text("\\documentclass{article}\n", encoding="utf-8")

        routed = skill_bridge.route_for_stage(ws, "paper_writing", extra_dirs=[fake_global])
        self.assertTrue(any(r["id"] == "ml-paper-writing" for r in routed))
        res = skill_bridge.install_conference_template(ws, "neurips2025", extra_dirs=[fake_global])
        self.assertEqual(res["venue"], "neurips2025")
        self.assertTrue((ws / "paper" / "neurips.sty").is_file())

        cat_file = skill_bridge.write_catalog_index(ws, extra_dirs=[fake_global])
        self.assertTrue(cat_file.is_file())

        (ws / "method" / "proposal.md").write_text("## Method\n- Encoder block\n- Bounded IoU Loss\n", encoding="utf-8")
        diag_p = plot_results.build_diagram_prompt(ws, ws / "method" / "proposal.md", style="B")
        self.assertTrue(diag_p.is_file())
        self.assertIn("MODERN MINIMAL", diag_p.read_text(encoding="utf-8"))

        html_p = orchestrator.generate_progress_html(ws)
        self.assertTrue(html_p.is_file())
        self.assertIn("cv-opt-research-lab", html_p.read_text(encoding="utf-8"))

    def test_multi_round_debate_nogo_rebuttal_go_and_max_rounds_fail(self) -> None:
        ws = self.make_workspace()
        (ws / "literature" / "gap_analysis.md").write_text("## Gap G1\nUnbounded gradient.\n", encoding="utf-8")
        (ws / "method" / "proposal.md").write_text("## Hypothesis\nSmooth loss.\n", encoding="utf-8")
        (ws / "method" / "math_proofs.md").write_text("Proof sketch.\n", encoding="utf-8")

        # Prompt-only mode should emit round_1_critic_prompt.md and pause cleanly
        paused = orchestrator.run_debate(
            ws, target="method", rounds=2, proposer_backend="prompt", critic_backend="prompt"
        )
        self.assertEqual(paused["status"], "paused_for_human_or_cli")
        self.assertTrue((ws / paused["prompt_file"]).is_file())

        # Persistent NO-GO hits max rounds and routes critic_gate -> method
        always_nogo = "import pathlib; pathlib.Path(r'{out_file}').write_text('D1:2 D2:2\\nVERDICT: NO-GO\\n')"
        rebut = "import pathlib; pathlib.Path(r'{out_file}').write_text('Tried to fix.\\n')"
        res_fail = orchestrator.run_debate(
            ws,
            target="method",
            rounds=2,
            proposer_cmd=f'"{sys.executable}" -c "{rebut}"',
            critic_cmd=f'"{sys.executable}" -c "{always_nogo}"',
        )
        self.assertEqual(res_fail["verdict"], "NO-GO")
        self.assertEqual(res_fail["rounds_executed"], 2)
        self.assertEqual(state.load_state(ws)["gate_decision"], "NO-GO")

        state.update_state(ws, {"stage": "critic_gate"})
        ok, new_st, _ = orchestrator.advance_stage(ws)
        self.assertTrue(ok)
        self.assertEqual(new_st, "method")

        # Round 1 NO-GO -> Rebuttal -> Round 2 GO stops early (2/3 rounds)
        (ws / 'paper/main.tex').write_text('Synthetic paper input.', encoding='utf-8')
        converge_critic = (
            "import json, pathlib; r={round}; "
            "pathlib.Path(r'{out_file}').write_text('VERDICT: NO-GO' if r==1 else json.dumps(dict(scores=dict(D1=4,D2=4,D3=4,D4=4,D5=4,D6=4),issues=[],recommendation='GO')))"
        )
        res_go = orchestrator.run_debate(
            ws,
            target="paper",
            rounds=3,
            proposer_cmd=f'"{sys.executable}" -c "{rebut}"',
            critic_cmd=f'"{sys.executable}" -c "{converge_critic}"',
        )
        self.assertEqual(res_go["verdict"], "GO")
        self.assertEqual(res_go["rounds_executed"], 2)
        self.assertTrue((ws / "paper" / "critic_review.md").is_file())
        self.assertEqual(state.load_state(ws)["gate_decision"], "GO")

    def test_live_events_hooks_and_web_dashboard_sse(self) -> None:
        import io
        import urllib.request

        ws = self.make_workspace()
        # 1. Process Claude Code hook payloads
        live_events.process_claude_hook(ws, {"hook_event_name": "SessionStart", "session_id": "s1"})
        live_events.process_claude_hook(
            ws,
            {
                "hook_event_name": "SubagentStart",
                "agent_id": "sub_1",
                "agent_type": "method-theorist",
                "description": "Design bounded loss",
            },
        )
        live_events.process_claude_hook(
            ws,
            {
                "hook_event_name": "PreToolUse",
                "agent_id": "sub_1",
                "tool_name": "Edit",
                "tool_input": {"file_path": "method/proposal.md"},
            },
        )
        fleet = live_events.load_fleet(ws)
        self.assertEqual(fleet["seats"]["method-theorist"]["status"], "RUNNING")
        self.assertEqual(fleet["seats"]["method-theorist"]["tool"], "Edit")

        live_events.process_claude_hook(ws, {"hook_event_name": "SubagentStop", "agent_id": "sub_1"})
        fleet2 = live_events.load_fleet(ws)
        self.assertEqual(fleet2["seats"]["method-theorist"]["status"], "IDLE")

        # Hook CLI must always exit 0 even on bad stdin
        old_stdin = sys.stdin
        try:
            sys.stdin = io.StringIO("{not-valid-json")
            rc_hook = live_events.main(["--root", str(ws), "hook"])
            self.assertEqual(rc_hook, 0)
        finally:
            sys.stdin = old_stdin

        # 2. Spin up real HTTP+SSE dashboard on ephemeral port
        (ws / "experiments" / "h1").mkdir(parents=True, exist_ok=True)
        (ws / "experiments" / "h1" / "run.log").write_text("epoch 1 loss=0.42\n", encoding="utf-8")
        srv = live_dashboard.start_server(ws, host="127.0.0.1", port=0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            port = srv.server_address[1]
            base = f"http://127.0.0.1:{port}"

            html_body = urllib.request.urlopen(f"{base}/", timeout=5).read().decode("utf-8")
            self.assertIn('<html lang="vi">', html_body)
            self.assertIn("Đội agent trực tiếp", html_body)

            snap = json.loads(urllib.request.urlopen(f"{base}/api/snapshot", timeout=5).read().decode("utf-8"))
            self.assertIn("fleet", snap)
            self.assertIn("seats", snap["fleet"])

            log_res = json.loads(urllib.request.urlopen(f"{base}/api/log?exp=h1", timeout=5).read().decode("utf-8"))
            self.assertIn("epoch 1 loss=0.42", log_res["text"])

            # POST demo_burst action
            req = urllib.request.Request(
                f"{base}/api/action",
                data=json.dumps({"action": "demo_burst"}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            act_res = json.loads(urllib.request.urlopen(req, timeout=5).read().decode("utf-8"))
            self.assertTrue(act_res["ok"])
            self.assertTrue(act_res["snapshot"]["demo"])
            self.assertEqual(act_res["snapshot"]["fleet"]["seats"]["antigravity"]["status"], "RUNNING")
            self.assertEqual(act_res["snapshot"]["fleet"]["seats"]["codex-reviewer"]["status"], "RUNNING")
            self.assertEqual(live_events.load_fleet(ws)["seats"]["codex-reviewer"]["status"], "IDLE")

            # Read first SSE frame from /api/stream
            with urllib.request.urlopen(f"{base}/api/stream", timeout=5) as sse:
                line = sse.readline().decode("utf-8")
                self.assertTrue(line.startswith("data: "), msg=f"Unexpected SSE line: {line!r}")
                sse_snap = json.loads(line[6:])
                self.assertEqual(sse_snap["fleet"]["seats"]["codex-reviewer"]["status"], "IDLE")
        finally:
            srv.shutdown()
            srv.server_close()
            t.join(timeout=2)

    def test_tri_brain_auto_routing_and_antigravity_hooks(self) -> None:
        ws = self.make_workspace()
        (ws / ".claude" / "agents" / "antigravity-scout.md").write_text(
            "---\nname: antigravity-scout\ndescription: scout\nmodel: flash\n---\n\nCompress outputs.\n",
            encoding="utf-8",
        )
        sync_agents.sync_all(ws)

        self.assertEqual(orchestrator.resolve_backend_for_stage("lit_review", "auto"), "antigravity")
        self.assertEqual(orchestrator.resolve_backend_for_stage("method", "auto"), "claude")
        self.assertEqual(orchestrator.resolve_backend_for_stage("critic_gate", "auto"), "codex")
        self.assertEqual(orchestrator.resolve_backend_for_stage("baseline", "auto"), "antigravity")

        prompt = orchestrator.build_stage_prompt(ws, "lit_review", backend="auto")
        self.assertIn("brain=antigravity", prompt)
        self.assertIn("antigravity-scout.md", prompt)

        # Unattended `--backend auto` pauses gracefully on Antigravity stage when `agy` CLI is not invoked via runner_cmd
        with mock.patch("shutil.which", return_value=None):
            rc_handoff = orchestrator.run_loop(ws, backend="auto", hitl_mode="checkpoints", max_steps=1)
        self.assertEqual(rc_handoff, 0)
        self.assertTrue((ws / ".locks" / "next_prompt.md").is_file())
        self.assertEqual(live_events.load_fleet(ws)["seats"]["antigravity"]["event_count"], 1)

        # Full Tri-Brain stage switching via `--runner-cmd` with `{stage}` and `{backend}`
        trace_path = ws / ".locks" / "tri_trace.jsonl"
        runner_py = ws / "tri_worker.py"
        runner_py.write_text(
            "import json, sys\n"
            "from pathlib import Path\n"
            "root = Path.cwd()\n"
            "stage, brain = sys.argv[1], sys.argv[2]\n"
            "with open(root / '.locks' / 'tri_trace.jsonl', 'a', encoding='utf-8') as f:\n"
            "    f.write(json.dumps({'stage': stage, 'backend': brain}) + '\\n')\n"
            "st_p = root / 'research_state.json'\n"
            "st = json.loads(st_p.read_text(encoding='utf-8'))\n"
            "if stage == 'intake':\n"
            "    st.update({'topic': 'Tri-Brain CV', 'target_metric': 'val_map'})\n"
            "elif stage == 'lit_review':\n"
            "    (root / 'literature' / 'references.bib').write_text('@article{a, title={A}, year={2025}}\\n')\n"
            "    (root / 'literature' / 'survey.md').write_text('# Survey\\n\\n| Method | Metric |\\n|---|---|\\n| A | 40 |\\n')\n"
            "elif stage == 'gap_analysis':\n"
            "    (root / 'literature' / 'gap_analysis.md').write_text('# Gaps\\n\\nBounded IoU gap clearly isolated.\\n')\n"
            "elif stage == 'method':\n"
            "    (root / 'method' / 'proposal.md').write_text('# Proposal\\n\\n[HYPOTHESIS] [CLAIM:C1] Toy hypothesis.\\n')\n"
            "    (root / 'method' / 'math_proofs.md').write_text('# Proofs\\n\\nGradient bounded by 1 for all bbox inputs.\\n')\n"
            "    (root / 'method' / 'claims.json').write_text(json.dumps(dict(claims=[dict(id='C1',kind='hypothesis',status='unverified',statement='Toy hypothesis.',falsification=dict(metric='val_map',comparison='baseline',failure_rule='gain <= 0'))])))\n"
            "elif stage == 'critic_gate':\n"
            "    (root / 'method' / 'critic_review.md').write_text(json.dumps(dict(scores=dict(D1=4,D2=4,D3=4,D4=4,D5=4,D6=4),issues=[],recommendation='GO')), encoding='utf-8')\n"
            "st_p.write_text(json.dumps(st, indent=2), encoding='utf-8')\n",
            encoding="utf-8",
        )
        rc_auto = orchestrator.run_loop(
            ws,
            backend="auto",
            runner_cmd=f'"{sys.executable}" "{runner_py}" {{stage}} {{backend}}',
            hitl_mode="auto",
            max_steps=5,
        )
        self.assertEqual(rc_auto, 0)
        trace = [json.loads(line) for line in trace_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(
            [(r["stage"], r["backend"]) for r in trace],
            [
                ("intake", "antigravity"),
                ("lit_review", "antigravity"),
                ("gap_analysis", "claude"),
                ("method", "claude"),
                ("critic_gate", "codex"),
            ],
        )

        # Antigravity hook contract & cwd=.agents execution matching .agents/hooks.json
        agents_dir = ws / ".agents"
        agents_dir.mkdir(parents=True, exist_ok=True)
        hook_script = Path(live_events.__file__).resolve()
        pre_res = subprocess.run(
            [sys.executable, str(hook_script), "--root", str(ws), "antigravity-hook", "--event", "PreToolUse"],
            cwd=str(agents_dir),
            input=json.dumps(
                {
                    "hookEventName": "PreToolUse",
                    "conversationId": "conv_1234",
                    "modelName": "gemini-flash",
                    "toolCall": {"id": "tc1", "name": "run_command", "args": {"CommandLine": "python bin/lit_fetch.py"}},
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(pre_res.stdout.strip()), {"decision": "allow"})
        self.assertEqual(live_events.load_fleet(ws)["seats"]["antigravity"]["status"], "RUNNING")
        self.assertEqual(live_events.load_fleet(ws)["seats"]["antigravity"]["tool"], "run_command")

        post_err = subprocess.run(
            [sys.executable, str(hook_script), "--root", str(ws), "antigravity-hook", "--event", "PostToolUse"],
            cwd=str(agents_dir),
            input=json.dumps(
                {
                    "hookEventName": "PostToolUse",
                    "conversationId": "conv_1234",
                    "toolCall": {"id": "tc1", "name": "run_command", "args": {}},
                    "error": "exit status 1",
                }
            ),
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(post_err.stdout.strip()), {})
        self.assertEqual(live_events.load_fleet(ws)["seats"]["antigravity"]["status"], "ERROR")

        bad_pre = subprocess.run(
            [sys.executable, str(hook_script), "--root", str(ws), "antigravity-hook", "--event", "PreToolUse"],
            cwd=str(agents_dir),
            input="{broken-json",
            capture_output=True,
            text=True,
            check=True,
        )
        self.assertEqual(json.loads(bad_pre.stdout.strip()), {"decision": "allow"})

    def test_multi_project_shared_cache_grounding_and_fast_audit(self) -> None:
        import pymupdf

        ws = self.make_workspace()
        (ws / "bin").mkdir(exist_ok=True)
        (ws / "bin" / "_common.py").write_text("# marker for lab root\n", encoding="utf-8")

        # 1. Multi-project isolation + switcher
        proj_a = project.init_project(ws, "alpha-iou", topic="Bounded IoU", target_metric="val_map", audit_mode="fast")
        proj_b = project.init_project(ws, "beta-pruning", topic="Gradual Pruning", target_metric="top1", switch=False)
        self.assertEqual(_common.resolve_active_project(ws), proj_a)
        project.switch_project(ws, "beta-pruning")
        self.assertEqual(_common.resolve_active_project(ws), proj_b)
        project.switch_project(ws, "default")
        self.assertEqual(_common.resolve_active_project(ws), ws)
        self.assertNotEqual(state.load_state(proj_a)["topic"], state.load_state(proj_b)["topic"])

        # 2. Shared paper PDF ingest + SHA-256 / arXiv dedup cache across projects
        pdf_path = ws / "seed.pdf"
        doc = pymupdf.open()
        page = doc.new_page()
        page.insert_text((72, 72), "Abstract\nBounded IoU optimization achieves 52.3 mAP on COCO.\nTable 1: Main results.\n")
        doc.save(str(pdf_path))
        doc.close()

        ing1 = knowledge.ingest_paper_pdf(
            proj_a,
            pdf_path,
            arxiv_id="2501.09999",
            title="Bounded IoU Optimization for Object Detection",
            year="2025",
            tags=["iou", "detection"],
        )
        self.assertFalse(ing1["cached"])
        self.assertTrue((ws / ing1["record"]["digest_path"]).is_file())

        # Second project ingests same paper -> hits shared cache without re-extracting
        ing2 = knowledge.ingest_paper_pdf(proj_b, pdf_path, arxiv_id="2501.09999", title="Bounded IoU Optimization for Object Detection")
        self.assertTrue(ing2["cached"])

        # 3. Grounded facts & freshness + check-doc + verify-claim
        with self.assertRaises(ValueError):
            knowledge.add_verified_fact(proj_a, claim="Random method works great", source="memory")
        fact = knowledge.add_verified_fact(
            proj_a,
            claim="Bounded IoU prevents gradient explosion at zero aspect ratio",
            source="arXiv:2501.09999",
            tags=["iou"],
        )
        self.assertEqual(fact["status"], "unverified")

        look_fresh = knowledge.lookup_knowledge(proj_b, "Bounded IoU", max_age_days=30)
        self.assertTrue(look_fresh["papers"] and look_fresh["facts"])
        self.assertTrue(look_fresh["papers"][0]["fresh"])
        look_stale = knowledge.lookup_knowledge(proj_b, "Bounded IoU", max_age_days=-1)
        self.assertFalse(look_stale["facts"][0]["fresh"])

        fake_fetcher = lambda q, lim: [
            lit_fetch.PaperRecord(
                key="prior2024",
                title="Bounded IoU Optimization for Object Detection",
                authors=["A. Author"],
                year="2024",
                venue="CVPR",
                url="https://arxiv.org/abs/2401.00001",
                abstract="Bounded IoU loss improves COCO val_map.",
            )
        ]
        ver_dup = knowledge.verify_claim(proj_a, "Bounded IoU optimization for object detection", online=True, fetchers=[fake_fetcher])
        self.assertEqual(ver_dup["status"], "RELATED_WORK_FOUND")
        self.assertFalse(ver_dup['verified'])
        self.assertTrue((proj_a / ver_dup["report_path"]).is_file())

        prop_doc = proj_a / "method" / "proposal.md"
        prop_doc.write_text(
            "# Proposal\n\n"
            "[SELF-GENERATED] Scaling loss by 2x gives +3.5% mAP without extra params.\n"
            "SOTA achieves 55.1 mAP.\n",
            encoding="utf-8",
        )
        chk_bad = knowledge.check_doc_grounding(prop_doc)
        self.assertFalse(chk_bad["passed"])
        self.assertEqual(chk_bad["flagged_count"], 2)

        prop_doc.write_text(
            "# Proposal\n\n"
            "Baseline gets 52.3 mAP [SOURCE: arXiv:2501.09999].\n"
            "[SELF-GENERATED] Test bounded IoU scaling hypothesis [VERIFIED-RUN: exp:h1].\n",
            encoding="utf-8",
        )
        self.assertFalse(knowledge.check_doc_grounding(prop_doc)["passed"])
        fixtures.claims(proj_a)
        prop_doc.write_text('# Proposal\n\n[SELF-GENERATED] [CLAIM:C1] Changing the toy loss may improve validation score.\n', encoding='utf-8')
        self.assertTrue(knowledge.check_doc_grounding(prop_doc)["passed"])

        # 4. Fast vs Strict audit mode in orchestrator
        ok_a, _, errs_a = orchestrator.advance_stage(proj_a)  # intake -> lit_review (both need topic/metric)
        self.assertTrue(ok_a, msg=str(errs_a))
        self.assertEqual(state.load_state(proj_a)["stage"], "lit_review")

        # Strict mode blocks lit_review because survey.md is empty; fast mode advances via cached shared paper!
        ok_strict, _, _ = orchestrator.advance_stage(proj_a, audit_mode="strict")
        self.assertFalse(ok_strict)
        ok_fast1, _, errs_fast1 = orchestrator.advance_stage(proj_a, audit_mode="fast")
        self.assertTrue(ok_fast1, msg=str(errs_fast1))
        self.assertEqual(state.load_state(proj_a)["stage"], "gap_analysis")

        # gap_analysis -> method -> critic_gate -> baseline smoothly in fast mode without formal D1-D6 ceremony
        ok_fast2, _, errs_fast2 = orchestrator.advance_stage(proj_a, audit_mode="fast")
        self.assertTrue(ok_fast2, msg=str(errs_fast2))
        ok_fast3, _, errs_fast3 = orchestrator.advance_stage(proj_a, audit_mode="fast")
        self.assertTrue(ok_fast3, msg=str(errs_fast3))
        ok_fast4, _, errs_fast4 = orchestrator.advance_stage(proj_a, audit_mode="fast")
        self.assertFalse(ok_fast4, msg='Fast still needs structured D4 review')
        self.assertEqual(state.load_state(proj_a)["stage"], "critic_gate")
        for rel in ('literature/gap_analysis.md', 'method/math_proofs.md'):
            (proj_a / rel).write_text('Synthetic review input, not a scientific assertion.', encoding='utf-8')
        fixtures.review(proj_a)
        state.update_state(proj_a, {'gate_decision': 'GO'})
        self.assertTrue(orchestrator.advance_stage(proj_a, audit_mode='fast')[0])

        # Explicit NO-GO still routes critic_gate back to method even in fast mode!
        state.update_state(proj_a, {"stage": "critic_gate", "gate_decision": "NO-GO"})
        ok_nogo, nxt_stage, _ = orchestrator.advance_stage(proj_a, audit_mode="fast")
        self.assertTrue(ok_nogo)
        self.assertEqual(nxt_stage, "method")


if __name__ == "__main__":
    unittest.main()
