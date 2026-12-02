#!/usr/bin/env python3
"""End-to-end offline benchmark suite for the cv-opt-research-lab harness (ARC-Bench style).

Exercises all 10 research-engineering safeguards in an isolated temporary workspace:
  1. Git initialization & clean repo baseline
  2. Strict orchestrator gate blocking & stage advancement
  3. Critic NO-GO -> method return routing -> GO advancement
  4. Eval Guard SHA-256 anti-tampering detection
  5. Strict exp_runner validation (missing metrics.json, NaN JSON, bool metric, unfair budget)
  6. Git worktree spawn / auto-rollback / prune / land
  7. Multi-seed evaluation + sealed --eval-cmd execution
  8. Outer-loop stagnation PIVOT & CONCLUDE logic
  9. Plot generation & strict paper audit (GO gate + LaTeX table number grounding)
 10. Cross-run meta-learning extraction & Codex skill synthesis
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any

BIN_DIR = Path(__file__).resolve().parent
if str(BIN_DIR) not in sys.path:
    sys.path.insert(0, str(BIN_DIR))

import eval_guard  # noqa: E402
import exp_runner  # noqa: E402
import git_lab     # noqa: E402
import lit_fetch   # noqa: E402
import meta_learn  # noqa: E402
import orchestrator  # noqa: E402
import paper_audit   # noqa: E402
import plot_results  # noqa: E402
import state         # noqa: E402
import sync_agents   # noqa: E402
import _bench_fixtures as fixtures


def _make_temp_lab() -> Path:
    ws = Path(tempfile.mkdtemp(prefix="cv_lab_bench_"))
    for d in (
        "literature/papers",
        "method",
        "experiments",
        "paper/figures",
        "src",
        ".claude/skills/demo",
        ".claude/agents",
    ):
        (ws / d).mkdir(parents=True, exist_ok=True)
    (ws / "experiments" / "trajectory.jsonl").write_text("", encoding="utf-8")
    (ws / "literature" / "references.bib").write_text("", encoding="utf-8")
    (ws / "findings.md").write_text(
        "# Findings\n\n## Lessons & Constraints\n- Always clamp eps=1e-6 in log loss.\n",
        encoding="utf-8",
    )
    (ws / ".gitignore").write_text(".locks/\n.worktrees/\n", encoding="utf-8")
    (ws / ".claude" / "skills" / "demo" / "SKILL.md").write_text("# Demo\n", encoding="utf-8")
    (ws / ".claude" / "agents" / "critic-gate.md").write_text(
        "---\nname: critic-gate\ndescription: Critic\nmodel: sonnet\n---\nCheck math.\n",
        encoding="utf-8",
    )
    state.main(["--root", str(ws), "init"])
    return ws


def run_benchmark() -> dict[str, Any]:
    ws = _make_temp_lab()
    results: list[dict[str, Any]] = []

    def check(name: str, cond: bool, detail: str = "") -> None:
        results.append({"check": name, "passed": bool(cond), "detail": detail})

    try:
        # 1. Git init & Codex sync
        ginfo = git_lab.init_git_repo(ws)
        skills, roles = sync_agents.sync_all(ws)
        check("git_and_sync", bool(ginfo["is_repo"] and ginfo["head"] and skills and roles))

        # 2. Orchestrator gate blocking & advancement
        ok_early, st_early, _ = orchestrator.advance_stage(ws)
        check("orchestrator_blocks_empty_intake", (not ok_early) and st_early == "intake")

        state.update_state(ws, {"topic": "Robust IoU Loss", "target_metric": "val_map", "direction": "maximize"})
        _, st_lit, _ = orchestrator.advance_stage(ws)
        (ws / "literature" / "references.bib").write_text(
            "@article{he2016deep,\n  title={{Deep Residual Learning}},\n  author={Kaiming He},\n  journal={CVPR},\n  year={2016},\n  doi={10.1109/CVPR.2016.90},\n  url={https://doi.org/10.1109/CVPR.2016.90}\n}\n",
            encoding="utf-8",
        )
        (ws / "literature" / "survey.md").write_text("| He 2016 | ResNet | CE | ImageNet | Margin | he2016deep |\n", encoding="utf-8")
        _, st_gap, _ = orchestrator.advance_stage(ws)
        (ws / "literature" / "gap_analysis.md").write_text(
            "## Gap G1\nUnbounded gradient on degenerate small bounding boxes.\n",
            encoding="utf-8",
        )
        _, st_method, _ = orchestrator.advance_stage(ws)
        check("orchestrator_lit_gap_flow", (st_lit, st_gap, st_method) == ("lit_review", "gap_analysis", "method"))

        # 3. Critic NO-GO -> method routing -> GO
        (ws / "method" / "proposal.md").write_text("## Hypothesis\n[HYPOTHESIS] [CLAIM:C1] Changing the toy loss may improve validation score.\n", encoding="utf-8")
        (ws / "method" / "math_proofs.md").write_text("Gradient bounded by 1.0 under eps=1e-6.\n", encoding="utf-8")
        fixtures.claims(ws)
        _, st_cg, _ = orchestrator.advance_stage(ws)
        (ws / "method" / "critic_review.md").write_text("- Bug: Missing zero-area check.\nVERDICT: NO-GO\n", encoding="utf-8")
        state.main(["--root", str(ws), "gate", "NO-GO"])
        _, st_back, _ = orchestrator.advance_stage(ws)
        _, st_cg2, _ = orchestrator.advance_stage(ws)
        (ws / "method" / "critic_review.md").write_text("All corner cases bounded.\nVERDICT: GO\n", encoding="utf-8")
        state.main(["--root", str(ws), "gate", "GO"])
        fixtures.review(ws)
        _, st_base, _ = orchestrator.advance_stage(ws)
        check("critic_nogo_and_go_routing", (st_cg, st_back, st_cg2, st_base) == ("critic_gate", "method", "critic_gate", "baseline"))

        # 4. Eval Guard anti-tampering
        eval_script = ws / "src" / "eval_metric.py"
        eval_script.write_text(
            "import json, os, pathlib\n"
            "val = float(os.environ.get('FAKE_VAL', '42.0'))\n"
            "p = pathlib.Path(os.environ['CV_LAB_METRICS_PATH'])\n"
            "p.write_text(json.dumps({'val_map': val, 'params_m': 10.0, 'flops_g': 20.0, 'epochs': 10}))\n",
            encoding="utf-8",
        )
        git_lab.run_git(ws, ["add", "-A"], check=True)
        git_lab.run_git(ws, ["commit", "-m", "add locked eval"], check=True)
        eval_guard.lock_eval(ws, ["src/eval_metric.py"])
        eval_script.write_text("# tampered\n", encoding="utf-8")
        rc_tamper = exp_runner.run_experiment(ws, "baseline", [sys.executable, "-c", "print('ok')"], is_baseline=True)
        git_lab.run_git(ws, ["checkout", "--", "src/eval_metric.py"], check=True)
        check("eval_guard_blocks_tamper", rc_tamper == 4)

        # 5. Strict exp_runner checks + baseline + budget cheat
        rc_missing_json = exp_runner.run_experiment(
            ws, "bad_empty", [sys.executable, "-c", "print('exited 0 without metrics')"], is_baseline=True
        )
        nan_json = ws / "experiments" / "bad_nan_json"
        nan_json.mkdir(parents=True, exist_ok=True)
        rc_nan_json = exp_runner.run_experiment(
            ws,
            "bad_nan_json",
            [sys.executable, "-c", "import pathlib; pathlib.Path('experiments/bad_nan_json/metrics.json').write_text('{\"val_map\": NaN}')"],
            is_baseline=True,
        )
        rc_base = exp_runner.run_experiment(
            ws,
            "baseline",
            [sys.executable, "-c", "print('train baseline')"],
            eval_cmd=[sys.executable, "src/eval_metric.py"],
            is_baseline=True,
            seeds=[0, 1, 2], fair_budget=True, protocol_file=fixtures.protocol(ws, 'baseline'),
            metric_key="val_map",
        )
        rc_cheat = exp_runner.run_experiment(
            ws,
            "cheat_budget",
            [
                sys.executable,
                "-c",
                "import json, pathlib; pathlib.Path('experiments/cheat_budget/metrics.json').write_text(json.dumps({'val_map': 55.0, 'params_m': 30.0}))",
            ],
            require_baseline=True,
            fair_budget=True,
            metric_key="val_map",
        )
        check(
            "exp_runner_strict_validation",
            rc_missing_json != 0 and rc_nan_json != 0 and rc_base == 0 and rc_cheat != 0,
        )

        # 6. Git worktree spawn, rollback, prune, and land
        wt_bad = git_lab.spawn_worktree(ws, "h_bad", parent_exp="baseline")
        model_file = wt_bad / "src" / "model.py"
        model_file.write_text("X = 1\n", encoding="utf-8")
        git_lab.run_git(wt_bad, ["add", "src/model.py"], check=True)
        git_lab.run_git(wt_bad, ["commit", "-m", "track model"], check=True)
        model_file.write_text("X = 999  # broken\n", encoding="utf-8")
        exp_runner.run_experiment(
            wt_bad,
            "h_bad",
            [sys.executable, "-c", "print('RuntimeError: exploded')"],
            auto_rollback=True,
            metric_key="val_map",
        )
        rolled_back = model_file.read_text(encoding="utf-8") == "X = 1\n"
        git_lab.prune_worktree(ws, "h_bad")

        wt_good = git_lab.spawn_worktree(ws, "h_good", parent_exp="baseline")
        (wt_good / "src" / "good_loss.py").write_text("ALPHA = 0.5\n", encoding="utf-8")
        git_lab.land_worktree(ws, "h_good")
        check("worktree_rollback_and_land", rolled_back and (ws / "src" / "good_loss.py").is_file() and not wt_bad.exists())

        # 7. Multi-seed rigor (check DEEPEN before multi-seed, then CONCLUDE after multi-seed)
        rc_single = exp_runner.run_experiment(
            ws,
            "h_good_single",
            [
                sys.executable,
                "-c",
                "import json, pathlib; pathlib.Path(r'"
                + str((ws / "experiments" / "h_good_single" / "metrics.json").as_posix())
                + "').write_text(json.dumps({'val_map': 44.0, 'params_m': 10.2, 'flops_g': 20.5, 'epochs': 10}))",
            ],
            require_baseline=True,
            fair_budget=True,
            metric_key="val_map",
        )
        outer_deepen = orchestrator.evaluate_outer_loop(ws)

        seed_script = (
            "import json, os, pathlib; s=int(os.environ['CV_LAB_SEED']); "
            "pathlib.Path(os.environ['CV_LAB_METRICS_PATH']).write_text(json.dumps({'val_map': 45.0 + 0.1*s, 'params_m': 10.2, 'flops_g': 20.5, 'epochs': 10}))"
        )
        seed_path = ws / 'src/fixture_candidate.py'
        seed_path.write_text(seed_script, encoding='utf-8')
        baseline_id = next(r['run_id'] for r in reversed(orchestrator.read_jsonl(ws / 'experiments/trajectory.jsonl')) if r.get('experiment') == 'baseline' and r.get('returncode') == 0)
        rc_ms = exp_runner.run_experiment(
            ws,
            "h_good",
            [sys.executable, str(seed_path)],
            require_baseline=True,
            fair_budget=True,
            seeds=[0, 1, 2],
            metric_key="val_map",
            protocol_file=fixtures.protocol(ws, 'candidate', baseline_id),
        )
        ms_state = state.load_state(ws)
        check("multi_seed_aggregation", rc_single == 0 and rc_ms == 0 and bool(ms_state.get("multi_seed_verified")))

        # 8. Outer-loop DEEPEN, CONCLUDE & PIVOT check
        outer_conclude = orchestrator.evaluate_outer_loop(ws)
        state.update_state(ws, {"stagnant_iters": 5, "max_inner_iters": 5})
        outer_pivot = orchestrator.evaluate_outer_loop(ws)
        state.update_state(ws, {"stagnant_iters": 0})
        check(
            "outer_loop_decisions",
            outer_deepen["decision"] == "DEEPEN"
            and outer_conclude["decision"] == "CONCLUDE"
            and outer_pivot["decision"] == "PIVOT",
            detail=f"deepen={outer_deepen['decision']}, conclude={outer_conclude['decision']}, pivot={outer_pivot['decision']}",
        )

        # 9. Plotting & Strict Paper Audit (table number grounding + GO gate)
        has_mpl = importlib.util.find_spec("matplotlib") is not None
        if has_mpl:
            manifest = plot_results.generate_figures(ws)
            fig_ok = "trajectory" in manifest["figures"]
        else:
            (ws / "paper" / "figures" / "trajectory.png").write_bytes(b"\x89PNG\r\n\x1a\nfakepng")
            fig_ok = True

        tex_path = ws / "paper" / "main.tex"
        tex_path.write_text(
            "\\documentclass{article}\\begin{document}\n"
            "Prior work \\cite{he2016deep}.\n"
            "\\includegraphics{figures/trajectory.png}\n"
            "\\begin{tabular}{lc}\n"
            "Baseline & 42.0 \\\\\n"
            "Ours & 99.9 \\\\\n"
            "\\end{tabular}\n"
            "\\end{document}\n",
            encoding="utf-8",
        )
        fixtures.paper_sources(ws, baseline_id, ms_state['best_run_id'])
        p_fake, errs_fake, _ = paper_audit.audit_paper(ws)
        tex_path.write_text(
            tex_path.read_text(encoding="utf-8").replace("99.9", "45.1"),
            encoding="utf-8",
        )
        fixtures.review(ws, 'paper')
        p_real, errs_real, _ = paper_audit.audit_paper(ws, strict_rigor=True)
        bib_ok, _, _ = lit_fetch.verify_bibtex(ws / "literature" / "references.bib", tex_path=tex_path)
        check(
            "plotting_and_strict_paper_audit",
            fig_ok and (not p_fake) and any("99.9" in e for e in errs_fake) and p_real and bib_ok,
            detail=f"errs_real={errs_real}",
        )

        # 10. Meta-learning extraction & skill synthesis
        added = meta_learn.extract_project_lessons(ws)
        sk_path = meta_learn.synthesize_skill(ws, "cv-safety")
        codex_learned = ws / ".agents" / "skills" / "learned-cv-safety" / "SKILL.md"
        check("meta_learning_and_codex_sync", added >= 2 and sk_path.is_file() and codex_learned.is_file())

        # 11. Multi-round cross-agent adversarial debate (NO-GO -> Rebuttal -> GO)
        critic_script = (
            "import json, pathlib; "
            "r={round}; out=pathlib.Path(r'{out_file}'); "
            "out.write_text('VERDICT: NO-GO' if r==1 else json.dumps(dict(scores=dict(D1=4,D2=4,D3=4,D4=4,D5=4,D6=4),issues=[],recommendation='GO')))"
        )
        proposer_script = (
            "import pathlib; "
            "out=pathlib.Path(r'{out_file}'); "
            "out.write_text('Added eps=1e-6 to denominator in proposal.md.\\n')"
        )
        deb_res = orchestrator.run_debate(
            ws,
            target="method",
            rounds=3,
            proposer_cmd=f'"{sys.executable}" -c "{proposer_script}"',
            critic_cmd=f'"{sys.executable}" -c "{critic_script}"',
        )
        check(
            "multi_round_adversarial_debate",
            deb_res["verdict"] == "GO"
            and deb_res["rounds_executed"] == 2
            and (ws / "method" / "critic_review.md").is_file()
            and state.load_state(ws)["gate_decision"] == "GO",
            detail=f"rounds={deb_res.get('rounds_executed')}, verdict={deb_res.get('verdict')}",
        )

    finally:
        shutil.rmtree(ws, ignore_errors=True)

    passed_n = sum(1 for r in results if r["passed"])
    return {
        "score": f"{passed_n}/{len(results)}",
        "passed": passed_n == len(results),
        "checks": results,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Run end-to-end offline harness benchmark.")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    report = run_benchmark()
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"bench_harness: score={report['score']} passed={report['passed']}")
        for item in report["checks"]:
            tag = "PASS" if item["passed"] else "FAIL"
            extra = f" ({item['detail']})" if item["detail"] else ""
            print(f"  [{tag}] {item['check']}{extra}")
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
