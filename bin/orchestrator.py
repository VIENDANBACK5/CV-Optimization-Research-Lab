#!/usr/bin/env python3
"""External deterministic state-machine orchestrator for cv-opt-research-lab.

Enforces evidence gates between research stages, evaluates Inner/Outer loops,
routes automatic retries/pivots on failure or stagnation, and dispatches tasks
via prompt export, Claude Code CLI, Codex CLI, or custom runner commands.
"""

from __future__ import annotations

import argparse
import json
import shlex
import subprocess
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_text, find_repo_root, read_jsonl, utc_now_iso
from eval_guard import verify_eval
from lit_fetch import existing_bib_keys
from paper_audit import audit_paper
from state import STAGE_ORDER, load_state, update_state

STAGE_ROLE_MAP: dict[str, str] = {
    "intake": "coordinator",
    "lit_review": "lit-reviewer",
    "gap_analysis": "paper-analyst",
    "method": "method-theorist",
    "critic_gate": "critic-gate",
    "baseline": "experiment-coder",
    "experimenting": "experiment-coder",
    "paper_writing": "paper-writer",
    "done": "coordinator",
}

HITL_CHECKPOINT_TRANSITIONS: set[tuple[str, str]] = {
    ("gap_analysis", "method"),
    ("critic_gate", "baseline"),
    ("experimenting", "paper_writing"),
}


def _file_has_substance(path: Path, template_markers: tuple[str, ...]) -> bool:
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if len(text) < 40:
        return False
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or s.startswith(">"):
            continue
        if any(m in s for m in template_markers):
            continue
        # Ignore bare empty bullet/label templates like "- **Key:**"
        if s.startswith("-") and s.endswith(":**"):
            continue
        if s.startswith("|") and "---" in s:
            continue
        if s.startswith("| *(chưa có)*"):
            continue
        if s.startswith("- **Gap G1:**") and len(s) <= len("- **Gap G1:**"):
            continue
        if s.startswith("- **") and s.endswith(":"):
            continue
        return True
    return False


def check_stage_exit_gate(
    root: Path,
    stage: str,
    *,
    require_multiseed: bool = False,
) -> tuple[bool, list[str]]:
    """Return (ready_to_advance, missing_requirements) for leaving `stage`."""
    state = load_state(root)
    missing: list[str] = []

    if stage == "intake":
        if not (str(state.get("topic") or "").strip() or str(state.get("seed_paper") or "").strip()):
            missing.append("research_state.json: set topic or seed_paper")
        if not str(state.get("target_metric") or "").strip():
            missing.append("research_state.json: set target_metric")

    elif stage == "lit_review":
        bib_keys = existing_bib_keys(root / "literature" / "references.bib")
        if not bib_keys:
            missing.append("literature/references.bib has 0 verified entries (run bin/lit_fetch.py)")
        if not _file_has_substance(root / "literature" / "survey.md", ("*(chưa có)*",)):
            missing.append("literature/survey.md lacks SOTA comparison entries")

    elif stage == "gap_analysis":
        gap_file = root / "literature" / "gap_analysis.md"
        if not _file_has_substance(gap_file, ("- **Gap G1:**",)):
            missing.append("literature/gap_analysis.md lacks detailed analysis / candidate gaps")

    elif stage == "method":
        prop_file = root / "method" / "proposal.md"
        proof_file = root / "method" / "math_proofs.md"
        if not _file_has_substance(prop_file, ('> Format: "Changing',)):
            missing.append("method/proposal.md lacks hypothesis & mathematical formulation")
        if not proof_file.is_file() or len(proof_file.read_text(encoding="utf-8", errors="replace").strip()) < 30:
            missing.append("method/math_proofs.md is missing or empty")

    elif stage == "critic_gate":
        rev_file = root / "method" / "critic_review.md"
        if not rev_file.is_file() or len(rev_file.read_text(encoding="utf-8", errors="replace").strip()) < 20:
            missing.append("method/critic_review.md is missing")
        if str(state.get("gate_decision") or "").upper() != "GO":
            missing.append(f"gate_decision is {state.get('gate_decision')!r} (must be 'GO')")

    elif stage == "baseline":
        if not state.get("baseline_reproduced"):
            missing.append("baseline_reproduced is false (run exp_runner.py --baseline)")
        traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
        has_pass_base = any(
            r.get("returncode") == 0 and isinstance(r.get("metric_value"), (int, float))
            for r in traj
        )
        if not has_pass_base:
            missing.append("experiments/trajectory.jsonl has no passing baseline run")

    elif stage == "experimenting":
        if not state.get("baseline_reproduced"):
            missing.append("baseline_reproduced is false")
        eval_ok, eval_errs = verify_eval(root)
        if not eval_ok:
            missing.extend(eval_errs)
        traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
        passing_exps = [
            r for r in traj
            if r.get("experiment") != "baseline"
            and r.get("returncode") == 0
            and isinstance(r.get("metric_value"), (int, float))
        ]
        if not passing_exps:
            missing.append("Need at least 1 passing non-baseline experiment in experiments/trajectory.jsonl")
        if require_multiseed and not state.get("multi_seed_verified"):
            missing.append("multi_seed_verified is false (re-run best experiment with --seeds)")

    elif stage == "paper_writing":
        passed, errors, _ = audit_paper(root)
        if not passed:
            missing.extend(errors)

    return len(missing) == 0, missing


def evaluate_outer_loop(root: Path) -> dict[str, Any]:
    """Analyze trajectory history and recommend DEEPEN / BROADEN / PIVOT / CONCLUDE."""
    state = load_state(root)
    traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
    direction = str(state.get("direction") or "maximize")
    base_val = state.get("baseline_value")
    best_val = state.get("best_value")
    stagnant = int(state.get("stagnant_iters") or 0)
    max_inner = int(state.get("max_inner_iters") or 5)

    non_base = [r for r in traj if r.get("experiment") != "baseline"]
    recent = non_base[-3:]
    recent_all_failed = len(recent) >= 3 and all(r.get("decision") != "KEEP" for r in recent)

    improved_over_base = False
    if isinstance(base_val, (int, float)) and isinstance(best_val, (int, float)):
        improved_over_base = (best_val > base_val) if direction == "maximize" else (best_val < base_val)

    last_kept = bool(non_base) and non_base[-1].get("decision") == "KEEP"

    if stagnant >= max_inner or (recent_all_failed and not improved_over_base):
        decision = "PIVOT"
        reason = (
            f"Stagnant for {stagnant} run(s) (cap={max_inner}) or 3 consecutive failures without beating baseline."
        )
    elif improved_over_base and state.get("multi_seed_verified"):
        decision = "CONCLUDE"
        reason = f"Improved over baseline ({base_val} -> {best_val}) with multi-seed verification."
    elif improved_over_base and len(non_base) >= max_inner and not last_kept:
        decision = "CONCLUDE"
        reason = f"Reached inner-loop horizon ({len(non_base)} runs) with gain over baseline ({base_val} -> {best_val})."
    elif last_kept:
        decision = "DEEPEN"
        reason = "Latest run achieved single-seed KEEP; refine or run multi-seed ablation on current branch."
    else:
        decision = "BROADEN"
        reason = "Latest run did not set a new best; explore an alternative hypothesis branch via git_lab spawn."

    return {
        "decision": decision,
        "reason": reason,
        "baseline_value": base_val,
        "best_experiment": state.get("best_experiment"),
        "best_value": best_val,
        "stagnant_iters": stagnant,
        "total_non_baseline_runs": len(non_base),
        "multi_seed_verified": bool(state.get("multi_seed_verified")),
    }


def _append_research_log(root: Path, stage: str, action: str, hypothesis: str, outcome: str) -> None:
    log_path = root / "research_log.md"
    if not log_path.is_file():
        log_path.write_text(
            "# Research Log (Timeline & Pivots)\n\n"
            "| Timestamp (UTC) | Stage / Loop | Action / Decision | Hypothesis | Outcome / Note |\n"
            "|---|---|---|---|---|\n",
            encoding="utf-8",
        )
    row = f"| {utc_now_iso()} | {stage} | {action} | {hypothesis or '—'} | {outcome} |\n"
    with open(log_path, "a", encoding="utf-8", newline="\n") as fh:
        fh.write(row)


def advance_stage(root: Path, *, require_multiseed: bool = False) -> tuple[bool, str, list[str]]:
    """Advance research_state.json to the next stage if all exit gates pass."""
    state = load_state(root)
    cur = str(state.get("stage") or "intake")
    if cur == "done":
        return True, "done", []

    if cur == "critic_gate" and str(state.get("gate_decision") or "").upper() == "NO-GO":
        update_state(root, {"stage": "method", "status": "idle", "notes": "Critic Gate NO-GO -> returned to method"})
        _append_research_log(root, "critic_gate->method", "NO-GO_ROUTING", str(state.get("active_hypothesis") or ""), "Returned to method-theorist")
        return True, "method", []

    ok, missing = check_stage_exit_gate(root, cur, require_multiseed=require_multiseed)
    if not ok:
        return False, cur, missing

    idx = STAGE_ORDER.index(cur)
    nxt = STAGE_ORDER[min(idx + 1, len(STAGE_ORDER) - 1)]
    new_status = "passed" if nxt == "done" else "idle"
    update_state(root, {"stage": nxt, "status": new_status, "notes": f"Orchestrator advanced {cur} -> {nxt}"})
    _append_research_log(root, f"{cur}->{nxt}", "ADVANCE", str(state.get("active_hypothesis") or ""), "Gate passed")
    return True, nxt, []


def pivot_stage(root: Path, *, target: str = "method", reason: str = "Outer loop PIVOT") -> str:
    """Pivot back to an earlier stage (method or gap_analysis) and reset stagnation counter."""
    if target not in ("method", "gap_analysis", "lit_review"):
        raise ValueError(f"Invalid pivot target: {target}")
    state = load_state(root)
    update_state(
        root,
        {
            "stage": target,
            "status": "idle",
            "gate_decision": "pending",
            "outer_decision": "PIVOT",
            "stagnant_iters": 0,
            "notes": f"PIVOT to {target}: {reason}",
        },
    )
    _append_research_log(root, f"{state.get('stage')}->{target}", "PIVOT", str(state.get("active_hypothesis") or ""), reason)
    return target


def build_stage_prompt(root: Path, stage: str, *, backend: str = "prompt") -> str:
    """Construct a concise, role-grounded prompt for Claude Code or Codex CLI."""
    state = load_state(root)
    role = STAGE_ROLE_MAP.get(stage, "coordinator")
    role_file = (
        root / ".claude" / "agents" / f"{role}.md"
        if backend == "claude"
        else root / ".agents" / "roles" / f"{role}.md"
    )
    role_hint = (
        f"Follow role spec `{role_file.relative_to(root).as_posix()}`."
        if role_file.is_file()
        else f"Act as role `{role}`."
    )
    ok, missing = check_stage_exit_gate(root, stage)
    missing_txt = "; ".join(missing) if missing else "Ready to advance."
    return (
        f"[cv-opt-research-lab | stage={stage} | role={role}]\n"
        f"{role_hint}\n"
        f"Read `research_state.json` and `findings.md` first.\n"
        f"Topic: {state.get('topic') or '(unset)'} | Metric: {state.get('target_metric') or '(unset)'} "
        f"({state.get('direction')}) | Baseline: {state.get('baseline_value')} | Best: {state.get('best_value')}.\n"
        f"Current exit-gate status: {missing_txt}\n"
        f"Complete the artifacts for stage `{stage}` and verify with `python bin/orchestrator.py status`."
    )


def _dispatch_backend(
    root: Path,
    stage: str,
    prompt: str,
    *,
    backend: str,
    runner_cmd: str | None,
) -> int:
    prompt_file = root / ".locks" / "next_prompt.md"
    atomic_write_text(prompt_file, prompt + "\n")

    if runner_cmd:
        cmd = [part.replace("{stage}", stage).replace("{prompt_file}", str(prompt_file)) for part in shlex.split(runner_cmd)]
        proc = subprocess.run(cmd, cwd=str(root), text=True)
        return proc.returncode

    if backend == "prompt":
        print(f"orchestrator: wrote prompt to {prompt_file.relative_to(root)}")
        print(prompt)
        return 0
    if backend == "claude":
        proc = subprocess.run(["claude", "-p", prompt], cwd=str(root), text=True)
        return proc.returncode
    if backend == "codex":
        proc = subprocess.run(["codex", "exec", prompt], cwd=str(root), text=True)
        return proc.returncode

    raise ValueError(f"Unsupported backend: {backend}")


def run_loop(
    root: Path,
    *,
    backend: str = "prompt",
    runner_cmd: str | None = None,
    hitl_mode: str = "checkpoints",
    max_steps: int = 12,
    max_retries: int = 2,
    require_multiseed: bool = False,
) -> int:
    """Run controlled state-machine transitions with retries, outer-loop pivots, and HITL stops."""
    for step_idx in range(1, max_steps + 1):
        state = load_state(root)
        stage = str(state.get("stage") or "intake")
        if stage == "done":
            print("orchestrator: pipeline already at stage=done.")
            return 0

        # Handle outer-loop evaluation during experimenting
        if stage == "experimenting":
            outer = evaluate_outer_loop(root)
            update_state(root, {"outer_decision": outer["decision"]})
            if outer["decision"] == "PIVOT":
                pivot_stage(root, target="method", reason=outer["reason"])
                print(f"orchestrator [step {step_idx}]: Outer loop triggered PIVOT -> method ({outer['reason']})")
                if hitl_mode in ("checkpoints", "step"):
                    return 0
                continue

        # Check if current stage already satisfies its exit gate
        ready, missing = check_stage_exit_gate(root, stage, require_multiseed=require_multiseed)
        if not ready:
            prompt = build_stage_prompt(root, stage, backend=backend)
            if backend == "prompt" and not runner_cmd:
                _dispatch_backend(root, stage, prompt, backend="prompt", runner_cmd=None)
                return 0

            dispatched_ok = False
            for attempt in range(1, max_retries + 1):
                rc = _dispatch_backend(root, stage, prompt, backend=backend, runner_cmd=runner_cmd)
                ready_after, missing_after = check_stage_exit_gate(
                    root, stage, require_multiseed=require_multiseed
                )
                if rc == 0 and ready_after:
                    dispatched_ok = True
                    break
                print(
                    f"orchestrator: stage={stage} attempt {attempt}/{max_retries} incomplete: {missing_after}",
                    file=sys.stderr,
                )
            if not dispatched_ok:
                if stage == "critic_gate" and str(load_state(root).get("gate_decision") or "").upper() == "NO-GO":
                    advance_stage(root, require_multiseed=require_multiseed)
                    continue
                print(f"orchestrator: halted at stage={stage} after {max_retries} attempt(s).", file=sys.stderr)
                return 1

        idx = STAGE_ORDER.index(stage)
        nxt = STAGE_ORDER[min(idx + 1, len(STAGE_ORDER) - 1)]
        if hitl_mode == "checkpoints" and (stage, nxt) in HITL_CHECKPOINT_TRANSITIONS:
            prompt = build_stage_prompt(root, nxt, backend=backend)
            atomic_write_text(root / ".locks" / "next_prompt.md", prompt + "\n")
            print(f"orchestrator: HITL checkpoint reached before {stage} -> {nxt}. Review & run `orchestrator.py advance`.")
            return 0

        ok, new_stage, err_list = advance_stage(root, require_multiseed=require_multiseed)
        if not ok:
            print(f"orchestrator: blocked at {stage}: {err_list}", file=sys.stderr)
            return 1
        print(f"orchestrator [step {step_idx}]: {stage} -> {new_stage}")
        if hitl_mode == "step" or new_stage == "done":
            return 0

    print(f"orchestrator: reached max_steps={max_steps}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic research pipeline orchestrator.")
    parser.add_argument("--root", type=Path, default=None)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_st = sub.add_parser("status", help="Inspect stage readiness and missing exit gates")
    p_st.add_argument("--require-multiseed", action="store_true")
    p_st.add_argument("--json", action="store_true")

    p_adv = sub.add_parser("advance", help="Advance to next stage if exit gate passes")
    p_adv.add_argument("--require-multiseed", action="store_true")

    p_out = sub.add_parser("outer-eval", help="Evaluate Inner/Outer loop trajectory")
    p_out.add_argument("--apply-pivot", action="store_true", help="Automatically pivot to method if recommended")

    p_piv = sub.add_parser("pivot", help="Manually pivot back to method/gap_analysis/lit_review")
    p_piv.add_argument("--to", default="method", choices=["method", "gap_analysis", "lit_review"])
    p_piv.add_argument("--reason", default="Manual research pivot")

    p_loop = sub.add_parser("loop", help="Run controlled orchestration loop")
    p_loop.add_argument("--backend", default="prompt", choices=["prompt", "claude", "codex"])
    p_loop.add_argument("--runner-cmd", default=None, help="Custom shell template with {stage} and {prompt_file}")
    p_loop.add_argument("--hitl-mode", default="checkpoints", choices=["checkpoints", "step", "auto"])
    p_loop.add_argument("--max-steps", type=int, default=12)
    p_loop.add_argument("--max-retries", type=int, default=2)
    p_loop.add_argument("--require-multiseed", action="store_true")

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "status":
        state = load_state(root)
        stage = str(state.get("stage") or "intake")
        ready, missing = check_stage_exit_gate(root, stage, require_multiseed=args.require_multiseed)
        outer = evaluate_outer_loop(root) if stage in ("experimenting", "paper_writing", "done") else None
        payload = {
            "stage": stage,
            "role": STAGE_ROLE_MAP.get(stage, "coordinator"),
            "ready_to_advance": ready,
            "missing_gates": missing,
            "outer_loop": outer,
            "state": state,
        }
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(f"Stage: {stage} (role={payload['role']}, status={state.get('status')})")
            print(f"Ready to advance: {ready}")
            if missing:
                print("Missing gates:")
                for m in missing:
                    print(f"  - {m}")
            if outer:
                print(f"Outer loop: {outer['decision']} — {outer['reason']}")
        return 0

    if args.cmd == "advance":
        ok, new_stage, missing = advance_stage(root, require_multiseed=args.require_multiseed)
        if ok:
            print(f"orchestrator: stage={new_stage}")
            return 0
        print(f"orchestrator: BLOCKED at {new_stage}:", file=sys.stderr)
        for m in missing:
            print(f"  - {m}", file=sys.stderr)
        return 2

    if args.cmd == "outer-eval":
        outer = evaluate_outer_loop(root)
        update_state(root, {"outer_decision": outer["decision"]})
        if args.apply_pivot and outer["decision"] == "PIVOT":
            pivot_stage(root, target="method", reason=outer["reason"])
        print(json.dumps(outer, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "pivot":
        tgt = pivot_stage(root, target=args.to, reason=args.reason)
        print(f"orchestrator: pivoted to stage={tgt}")
        return 0

    if args.cmd == "loop":
        return run_loop(
            root,
            backend=args.backend,
            runner_cmd=args.runner_cmd,
            hitl_mode=args.hitl_mode,
            max_steps=args.max_steps,
            max_retries=args.max_retries,
            require_multiseed=args.require_multiseed,
        )

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
