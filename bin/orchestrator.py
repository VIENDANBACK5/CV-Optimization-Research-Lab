#!/usr/bin/env python3
"""External deterministic state-machine orchestrator for cv-opt-research-lab.

Enforces evidence gates between research stages, evaluates Inner/Outer loops,
routes automatic retries/pivots on failure or stagnation, and dispatches tasks
via prompt export, Claude Code CLI, Codex CLI, or custom runner commands.
"""

from __future__ import annotations

import argparse
import asyncio
import html
import importlib.util
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, atomic_write_text, find_lab_root, find_repo_root, read_jsonl, utc_now_iso
from eval_guard import verify_eval
from lit_fetch import existing_bib_keys
from live_events import emit_event
from live_runtime import RunHeartbeat, run_tracked
from paper_audit import audit_paper
from skill_bridge import route_for_stage
from state import STAGE_ORDER, load_state, update_state, is_managed_agent, managed_agent_scope
from research_contracts import assess_review, parse_review, input_hashes, validate_saved_review, verified_best_run, load_claims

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

# Default Tri-Brain routing for `--backend auto` (not a measured cost guarantee):
# Antigravity (Gemini + browser/PDF) handles scouting/boilerplate;
# Claude handles synthesis/method/experiment design; Codex (GPT) audits math & D1-D6.
STAGE_BACKEND_MAP: dict[str, str] = {
    "intake": "antigravity",
    "lit_review": "antigravity",
    "gap_analysis": "claude",
    "method": "claude",
    "critic_gate": "codex",
    "baseline": "antigravity",
    "experimenting": "claude",
    "paper_writing": "claude",
    "done": "prompt",
}


def resolve_backend_for_stage(stage: str, backend: str) -> str:
    """Resolve concrete backend ('prompt'|'claude'|'codex'|'antigravity') for a stage."""
    if backend == "auto":
        return STAGE_BACKEND_MAP.get(stage, "claude")
    return backend


def backend_requires_interactive_handoff(eff_backend: str, runner_cmd: str | None) -> bool:
    """Return True when a backend should emit prompt + pause for interactive execution."""
    if runner_cmd:
        return False
    if eff_backend == "prompt":
        return True
    if eff_backend == "antigravity":
        has_agy = shutil.which("agy") is not None
        has_sdk = (
            os.environ.get("CV_LAB_AGY_SDK") == "1"
            and importlib.util.find_spec("google.antigravity") is not None
        )
        return not (has_agy or has_sdk)
    return False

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


def resolve_audit_mode(state: dict[str, Any], audit_mode: str | None = None) -> str:
    """Return 'fast' or 'strict' audit strictness (explicit flag overrides research_state.json)."""
    mode = str(audit_mode or state.get("audit_mode") or "strict").strip().lower()
    return "fast" if mode == "fast" else "strict"


def check_stage_exit_gate(
    root: Path,
    stage: str,
    *,
    require_multiseed: bool = False,
    audit_mode: str | None = None,
) -> tuple[bool, list[str]]:
    """Return (ready_to_advance, missing_requirements) for leaving `stage`."""
    state = load_state(root)
    mode = resolve_audit_mode(state, audit_mode)
    lab_root = find_lab_root(root)
    missing: list[str] = []

    if stage == "intake":
        if not (str(state.get("topic") or "").strip() or str(state.get("seed_paper") or "").strip()):
            missing.append("research_state.json: set topic or seed_paper")
        if not str(state.get("target_metric") or "").strip():
            missing.append("research_state.json: set target_metric")

    elif stage == "lit_review":
        bib_keys = existing_bib_keys(root / "literature" / "references.bib")
        shared_papers = read_jsonl(lab_root / "shared" / "papers" / "index.jsonl")
        has_survey = _file_has_substance(root / "literature" / "survey.md", ("*(chưa có)*",))
        if mode == "fast":
            if not (bib_keys or shared_papers or has_survey):
                missing.append("fast audit: add >= 1 verified citation (references.bib) or cached shared paper")
        else:
            if not bib_keys:
                missing.append("literature/references.bib has 0 verified entries (run bin/lit_fetch.py)")
            if not has_survey:
                missing.append("literature/survey.md lacks SOTA comparison entries")

    elif stage == "gap_analysis":
        gap_ok = _file_has_substance(root / "literature" / "gap_analysis.md", ("- **Gap G1:**",))
        prop_ok = _file_has_substance(root / "method" / "proposal.md", ('> Format: "Changing',))
        if mode == "fast":
            if not (gap_ok or prop_ok):
                missing.append("fast audit: sketch gap in literature/gap_analysis.md or idea in method/proposal.md")
        elif not gap_ok:
            missing.append("literature/gap_analysis.md lacks detailed analysis / candidate gaps")

    elif stage == "method":
        prop_file = root / "method" / "proposal.md"
        proof_file = root / "method" / "math_proofs.md"
        has_prop = _file_has_substance(prop_file, ('> Format: "Changing',))
        has_findings = _file_has_substance(root / "findings.md", ("*(chưa",))
        if mode == "fast":
            if not (has_prop or has_findings):
                missing.append("fast audit: document hypothesis in method/proposal.md or findings.md")
        else:
            if not has_prop:
                missing.append("method/proposal.md lacks hypothesis & mathematical formulation")
            if not proof_file.is_file() or len(proof_file.read_text(encoding="utf-8", errors="replace").strip()) < 30:
                missing.append("method/math_proofs.md is missing or empty")
            claims, claim_errors = load_claims(root)
            missing.extend(claim_errors)
            if not any(c.get("kind") == "hypothesis" for c in claims.values()):
                missing.append("method/claims.json needs a hypothesis with falsification criteria")
            elif prop_file.is_file():
                from knowledge import check_doc_grounding
                missing.extend(f'Proposal line {f.get("line")}: {f["reason"]}' for f in check_doc_grounding(prop_file, root)['flagged'])
                proposal_text = prop_file.read_text(encoding='utf-8')
                if not any(f'[CLAIM:{ident}]' in proposal_text for ident, claim in claims.items() if claim.get('kind') == 'hypothesis'):
                    missing.append('Proposal must reference its hypothesis CLAIM ID')

    elif stage == "critic_gate":
        gate_val = str(state.get("gate_decision") or "").upper()
        missing.extend(validate_saved_review(root, "method", mode=mode))
        if gate_val != "GO":
            missing.append(f"gate_decision is {state.get('gate_decision')!r} (must be 'GO')")

    elif stage == "baseline":
        if not state.get("baseline_reproduced"):
            missing.append("baseline_reproduced is false (run exp_runner.py --baseline)")
        traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
        has_pass_base = any(
            (r.get("is_baseline") or r.get("experiment") == "baseline")
            and r.get("returncode") == 0 and not r.get("anomalies") and isinstance(r.get("metric_value"), (int, float))
            and r.get('metric_key') == state.get('target_metric')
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
        if require_multiseed or mode == "strict":
            _, verification_errors = verified_best_run(root, state)
            missing.extend(verification_errors)
            if not state.get("eval_locked"):
                missing.append("Strict experiment exit requires locked evaluation")

    elif stage == "paper_writing":
        passed, errors, _ = audit_paper(root, strict_rigor=(mode == "strict"))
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

    verified, verification_errors = verified_best_run(root, state)
    if verified:
        exact_best = next(r for r in traj if r.get('run_id') == state.get('best_run_id'))
        paired_base = next(r for r in traj if r.get('run_id') == exact_best['baseline_run_id'])
        base_val = paired_base['metric_value']
        improved_over_base = (best_val > base_val) if direction == 'maximize' else (best_val < base_val)
    if stagnant >= max_inner or (recent_all_failed and not improved_over_base):
        decision = "PIVOT"
        reason = (
            f"Stagnant for {stagnant} run(s) (cap={max_inner}) or 3 consecutive failures without beating baseline."
        )
    elif improved_over_base and verified:
        decision = "CONCLUDE"
        reason = f"Improved over baseline ({base_val} -> {best_val}) with multi-seed verification."
    elif improved_over_base and len(non_base) >= max_inner and not last_kept:
        decision = "DEEPEN"
        reason = "Inner-loop horizon reached; verify the exact best run against a paired multi-seed baseline before concluding."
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
        "multi_seed_verified": verified,
        "verification_errors": verification_errors,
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


def advance_stage(
    root: Path,
    *,
    require_multiseed: bool = False,
    audit_mode: str | None = None,
    expected_stage: str | None = None,
) -> tuple[bool, str, list[str]]:
    """Advance research_state.json to the next stage if all exit gates pass."""
    state = load_state(root)
    cur = str(state.get("stage") or "intake")
    if is_managed_agent():
        return False, cur, ["Managed agents return artifacts; only the controller advances stages"]
    if expected_stage is not None and cur != expected_stage:
        return False, cur, ["Stage changed during dispatch; controller stopped before another transition"]
    if cur == "done":
        return True, "done", []

    if cur == "critic_gate" and str(state.get("gate_decision") or "").upper() == "NO-GO":
        update_state(root, {"stage": "method", "status": "idle", "notes": "Critic Gate NO-GO -> returned to method"}, expected_stage=cur, expected_version=state.get("state_version", 0))
        _append_research_log(root, "critic_gate->method", "NO-GO_ROUTING", str(state.get("active_hypothesis") or ""), "Returned to method-theorist")
        emit_event(root, agent="coordinator", event_type="StageRoute", status="IDLE", task="critic_gate -> method", detail="NO-GO routing")
        return True, "method", []

    ok, missing = check_stage_exit_gate(root, cur, require_multiseed=require_multiseed, audit_mode=audit_mode)
    if not ok:
        return False, cur, missing

    idx = STAGE_ORDER.index(cur)
    nxt = STAGE_ORDER[min(idx + 1, len(STAGE_ORDER) - 1)]
    new_status = "passed" if nxt == "done" else "idle"
    try:
        update_state(root, {"stage": nxt, "status": new_status, "notes": f"Orchestrator advanced {cur} -> {nxt}"}, expected_stage=cur, expected_version=state.get("state_version", 0))
    except ValueError as exc:
        return False, str(load_state(root)["stage"]), [str(exc)]
    _append_research_log(root, f"{cur}->{nxt}", "ADVANCE", str(state.get("active_hypothesis") or ""), "Gate passed")
    emit_event(root, agent="coordinator", event_type="StageAdvance", status="IDLE", task=f"{cur} -> {nxt}", detail="Exit gate passed")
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
    emit_event(root, agent="coordinator", event_type="OuterPivot", status="IDLE", task=f"PIVOT -> {target}", detail=reason)
    return target


def build_stage_prompt(root: Path, stage: str, *, backend: str = "prompt", audit_mode: str | None = None) -> str:
    """Construct a concise, role-grounded prompt for Antigravity, Claude Code, or Codex CLI."""
    eff_backend = resolve_backend_for_stage(stage, backend)
    lab_root = find_lab_root(root)
    state = load_state(root)
    mode = resolve_audit_mode(state, audit_mode)
    role = STAGE_ROLE_MAP.get(stage, "coordinator")
    role_file = (
        lab_root / ".claude" / "agents" / f"{role}.md"
        if eff_backend == "claude"
        else lab_root / ".agents" / "roles" / f"{role}.md"
    )
    try:
        role_rel = role_file.relative_to(lab_root).as_posix()
    except ValueError:
        role_rel = str(role_file)
    role_hint = f"Follow role spec `{role_file.resolve()}`." if role_file.is_file() else f"Act as role `{role}`."
    scout_hint = ""
    if eff_backend == "antigravity":
        scout_md = lab_root / ".agents" / "roles" / "antigravity-scout.md"
        if scout_md.is_file():
            scout_hint = (
                f"\nTri-Brain Antigravity rule: follow `.agents/roles/antigravity-scout.md` "
                "— query shared paper cache (`python bin/knowledge.py lookup`) before fetching, "
                "and compress findings onto disk so Claude/Codex consume minimal tokens."
            )
    ok, missing = check_stage_exit_gate(root, stage, audit_mode=mode)
    missing_txt = "; ".join(missing) if missing else "Ready to advance."
    routed = route_for_stage(lab_root, stage)
    skill_lines: list[str] = []
    for item in routed[:4]:
        skill_lines.append(f"  - `{item['id']}` ({item['source']}): `{item['skill_md']}`")
        for ref in item.get("recommended_refs", [])[:2]:
            skill_lines.append(f"      ref: `{ref}`")
    skills_block = "\n".join(skill_lines) if skill_lines else "  - (run `python bin/skill_bridge.py route`)"
    return (
        f"[cv-opt-research-lab | stage={stage} | role={role} | brain={eff_backend} | audit={mode}]\n"
        f"{role_hint}{scout_hint}\n"
        f"Read shared contract `{lab_root / 'docs' / 'research_contract.md'}`. "
        "Return artifacts and READY/BLOCKED; never advance/pivot or change stage/gate_decision. "
        "Search hits are candidates, not verified claims. Record unknowns honestly.\n"
        f"Read `research_state.json` and `findings.md` first.\n"
        f"Topic: {state.get('topic') or '(unset)'} | Metric: {state.get('target_metric') or '(unset)'} "
        f"({state.get('direction')}) | Baseline: {state.get('baseline_value')} | Best: {state.get('best_value')}.\n"
        f"Recommended skills & Orchestra references for stage `{stage}`:\n{skills_block}\n"
        f"Current exit-gate status: {missing_txt}\n"
        f"Complete the artifacts for stage `{stage}` and verify with `python bin/orchestrator.py status`."
    )


def generate_progress_html(root: Path, *, out_path: Path | None = None) -> Path:
    """Render a self-contained HTML progress presentation in to_human/ (0-autoresearch-skill style)."""
    stage_labels = dict(zip(STAGE_ORDER, ("Tiếp nhận", "Tổng quan tài liệu", "Phân tích khoảng trống", "Xây dựng phương pháp", "Phản biện phương pháp", "Tái lập đối chứng", "Thực nghiệm", "Viết bài và kiểm tra", "Hoàn tất")))
    decision_labels = {"KEEP": "Giữ lại", "DISCARD": "Loại bỏ", "GO": "Thông qua", "NO-GO": "Không thông qua", "pending": "Đang chờ"}
    state = load_state(root)
    traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
    findings_raw = ""
    if (root / "findings.md").is_file():
        findings_raw = (root / "findings.md").read_text(encoding="utf-8", errors="replace")

    base_v = state.get("baseline_value")
    best_v = state.get("best_value")
    delta_s = "chưa có"
    if isinstance(base_v, (int, float)) and isinstance(best_v, (int, float)):
        diff = float(best_v) - float(base_v)
        delta_s = f"{diff:+.4g}"

    rows_html: list[str] = []
    for r in traj:
        dec = str(r.get("decision") or "?")
        badge_cls = "badge-supported" if dec == "KEEP" else "badge-refuted"
        std_v = r.get("metric_std")
        val_txt = f"{r.get('metric_value')}" + (f" ± {std_v}" if isinstance(std_v, (int, float)) else "")
        rows_html.append(
            "<tr>"
            f"<td>{html.escape(str(r.get('experiment', '')))}</td>"
            f"<td>{html.escape(str(r.get('hypothesis', '')))}</td>"
            f"<td>{html.escape(val_txt)}</td>"
            f"<td>{html.escape(str(r.get('wall_sec', '')))}s</td>"
            f"<td><span class=\"badge {badge_cls}\">{html.escape(decision_labels.get(dec, dec))}</span></td>"
            "</tr>"
        )
    if not rows_html:
        rows_html.append("<tr><td colspan=\"5\">Chưa có thí nghiệm được ghi nhận.</td></tr>")

    fig_blocks: list[str] = []
    fig_dir = root / "paper" / "figures"
    if fig_dir.is_dir():
        for png in sorted(fig_dir.glob("*.png")):
            rel = os.path.relpath(png, (out_path or (root / "to_human" / "progress_report.html")).parent).replace("\\", "/")
            fig_blocks.append(
                f"<div class=\"chart-container\"><h3>{html.escape(png.stem)}</h3>"
                f"<img src=\"{html.escape(rel)}\" style=\"max-width:100%;border-radius:6px;background:#fff;padding:6px;\"/></div>"
            )

    doc_html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html.escape(str(state.get('project_name') or 'Tiến độ nghiên cứu'))}</title>
<style>
*{{margin:0;padding:0;box-sizing:border-box}}
body{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',system-ui,sans-serif;background:#0d1117;color:#e6edf3;line-height:1.6;padding:2rem;max-width:1080px;margin:0 auto}}
header{{text-align:center;padding:2rem 0 1.5rem;border-bottom:1px solid #21262d;margin-bottom:2rem}}
h1{{font-size:2rem;color:#f0f6fc}} .subtitle{{color:#8b949e;margin:.5rem 0}}
.meta span{{display:inline-block;margin:.2rem .4rem;padding:.15rem .6rem;background:#161b22;border:1px solid #21262d;border-radius:12px;font-size:.85rem;color:#8b949e}}
.result-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:1rem;margin-bottom:2rem}}
.stat-card{{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:1.1rem;text-align:center}}
.stat-card .value{{font-size:1.75rem;font-weight:700;color:#58a6ff}}
.stat-card.positive .value{{color:#3fb950}}
.stat-card .label{{font-size:.78rem;color:#8b949e;text-transform:uppercase}}
section{{margin-bottom:2.2rem}} h2{{font-size:1.3rem;margin-bottom:.8rem;padding-bottom:.4rem;border-bottom:1px solid #21262d}}
.card,.chart-container{{background:#161b22;border:1px solid #21262d;border-radius:8px;padding:1.2rem;margin-bottom:1rem}}
pre{{white-space:pre-wrap;font-family:ui-monospace,monospace;font-size:.88rem;color:#c9d1d9}}
table{{width:100%;border-collapse:collapse}} th,td{{text-align:left;padding:.55rem .8rem;border-bottom:1px solid #21262d;font-size:.9rem}}
th{{color:#8b949e;font-size:.78rem;text-transform:uppercase}}
.badge{{padding:.15rem .5rem;border-radius:10px;font-size:.75rem;font-weight:600}}
.badge-supported{{background:#0d2818;color:#3fb950;border:1px solid #1b4332}}
.badge-refuted{{background:#2d1215;color:#f85149;border:1px solid #4a1c20}}
</style>
</head>
<body>
<header>
  <h1>{html.escape(str(state.get('project_name') or 'cv-opt-research-lab'))}</h1>
  <p class="subtitle">{html.escape(str(state.get('topic') or 'Quy trình nghiên cứu CV và tối ưu hóa'))}</p>
  <p class="meta">
    <span>Pha: {html.escape(stage_labels.get(str(state.get('stage')), str(state.get('stage'))))}</span>
    <span>Chỉ số: {html.escape(str(state.get('target_metric') or 'chưa chọn'))}</span>
    <span>Lần chạy: {len(traj)}</span>
    <span>Cập nhật: {html.escape(utc_now_iso())}</span>
  </p>
</header>
<section><div class="result-grid">
  <div class="stat-card positive"><div class="value">{html.escape(str(best_v if best_v is not None else 'chưa có'))}</div><div class="label">Tốt nhất ({html.escape(str(state.get('best_experiment') or '-'))})</div></div>
  <div class="stat-card"><div class="value">{html.escape(str(base_v if base_v is not None else 'chưa có'))}</div><div class="label">Đối chứng</div></div>
  <div class="stat-card positive"><div class="value">{html.escape(delta_s)}</div><div class="label">Chênh lệch với đối chứng</div></div>
  <div class="stat-card"><div class="value">{html.escape(decision_labels.get(str(state.get('gate_decision')), str(state.get('gate_decision'))))}</div><div class="label">Phản biện phương pháp</div></div>
</div></section>
<section><h2>Thí nghiệm</h2>
<div class="card"><table><thead><tr><th>Thí nghiệm</th><th>Giả thuyết</th><th>Chỉ số</th><th>Thời gian</th><th>Quyết định</th></tr></thead>
<tbody>{''.join(rows_html)}</tbody></table></div></section>
{('<section><h2>Hình minh họa</h2>' + ''.join(fig_blocks) + '</section>') if fig_blocks else ''}
<section><h2>Ghi nhớ dự án (findings.md)</h2><div class="card"><pre>{html.escape(findings_raw)}</pre></div></section>
</body></html>
"""
    target = out_path or (root / "to_human" / "progress_report.html")
    atomic_write_text(target, doc_html)
    return target


def _split_cmd(cmd_str: str) -> list[str]:
    parts = shlex.split(cmd_str, posix=(os.name != "nt"))
    if os.name == "nt":
        return [
            p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in ('"', "'") else p
            for p in parts
        ]
    return parts


def _run_antigravity_dispatch(
    root: Path,
    stage: str,
    prompt: str,
    pf: Path,
    *,
    capture_output: bool,
    write_access: bool,
) -> tuple[int, str]:
    """Execute via `agy` CLI or optional `google-antigravity` SDK; otherwise emit App handoff."""
    agy_bin = shutil.which("agy")
    if agy_bin:
        cmd_a = [agy_bin, "-p", *(["--dangerously-skip-permissions"] if write_access else []), prompt]
        emit_event(root, agent="antigravity", event_type="StageDispatch", status="RUNNING", task=stage, tool="agy")
        returncode, _, out = run_tracked(
            cmd_a, root, source="antigravity",
            agent="antigravity", task=stage, capture_output=capture_output,
        )
        if capture_output and out:
            print(out, end="" if out.endswith("\n") else "\n")
        emit_event(
            root,
            agent="antigravity",
            event_type="StageFinish",
            status="IDLE" if returncode == 0 else "ERROR",
            task=stage,
            tool="agy",
            detail=f"rc={returncode}",
        )
        return returncode, out

    if os.environ.get("CV_LAB_AGY_SDK") == "1" and importlib.util.find_spec("google.antigravity") is not None:
        from google.antigravity import Agent, CapabilitiesConfig, LocalAgentConfig  # type: ignore

        async def _run_sdk() -> str:
            cfg = LocalAgentConfig(capabilities=CapabilitiesConfig()) if write_access else LocalAgentConfig()
            chunks: list[str] = []
            async with Agent(cfg) as ag:
                resp = await ag.chat(prompt)
                async for tok in resp:
                    chunks.append(tok)
                    if not capture_output:
                        sys.stdout.write(tok)
                        sys.stdout.flush()
            return "".join(chunks)

        emit_event(root, agent="antigravity", event_type="StageDispatch", status="RUNNING", task=stage, tool="agy-sdk")
        try:
            with RunHeartbeat(root, agent="antigravity", source="antigravity", task=stage):
                text_out = asyncio.run(_run_sdk())
            emit_event(root, agent="antigravity", event_type="StageFinish", status="IDLE", task=stage, tool="agy-sdk")
            if capture_output and text_out:
                print(text_out, end="" if text_out.endswith("\n") else "\n")
            return 0, text_out
        except Exception as exc:
            emit_event(root, agent="antigravity", event_type="StageFinish", status="ERROR", task=stage, tool="agy-sdk", detail=str(exc))
            return 1, str(exc)

    emit_event(
        root,
        agent="antigravity",
        event_type="AntigravityHandoff",
        status="IDLE",
        task=stage,
        tool="antigravity-app",
        detail=f"Wrote {pf.relative_to(root).as_posix()}",
    )
    print(f"orchestrator: stage={stage} routed to Antigravity App -> {pf.relative_to(root)}")
    print(prompt)
    return 0, ""


def _dispatch_backend(*args, **kwargs) -> tuple[int, str]:
    with managed_agent_scope():
        return _dispatch_backend_impl(*args, **kwargs)


def _dispatch_backend_impl(
    root: Path,
    stage: str,
    prompt: str,
    *,
    backend: str,
    runner_cmd: str | None,
    prompt_file: Path | None = None,
    role: str = "",
    round_num: int = 0,
    out_file: Path | None = None,
    capture_output: bool = False,
    write_access: bool = True,
) -> tuple[int, str]:
    eff_backend = resolve_backend_for_stage(stage, backend)
    pf = prompt_file or (root / ".locks" / "next_prompt.md")
    configured_model = os.environ.get(f'CV_LAB_MODEL_{eff_backend.upper()}', '').strip()
    model_args = ['--model', configured_model] if configured_model else []
    atomic_write_text(pf, prompt + "\n")

    if runner_cmd:
        cmd = [
            part.replace("{stage}", stage)
            .replace("{backend}", eff_backend)
            .replace("{prompt_file}", str(pf))
            .replace("{role}", role)
            .replace("{round}", str(round_num))
            .replace("{out_file}", str(out_file) if out_file else "")
            for part in _split_cmd(runner_cmd)
        ]
        returncode, _, out = run_tracked(
            cmd, root, source=eff_backend if eff_backend in ("claude", "codex", "antigravity") else "harness",
            agent=STAGE_ROLE_MAP.get(stage, "coordinator"), task=stage, capture_output=capture_output,
        )
        if capture_output and out:
            print(out, end="" if out.endswith("\n") else "\n")
        return returncode, out

    if eff_backend == "prompt":
        print(f"orchestrator: wrote prompt to {pf.relative_to(root)}")
        print(prompt)
        return 0, ""
    if eff_backend == "antigravity":
        return _run_antigravity_dispatch(
            root,
            stage,
            prompt,
            pf,
            capture_output=capture_output,
            write_access=write_access,
        )
    if eff_backend == "claude":
        cmd_c = ["claude", "-p", *(["--permission-mode", "acceptEdits"] if write_access else ["--tools", "Read,Glob,Grep", "--permission-mode", "dontAsk"]), *model_args, prompt]
        returncode, _, out = run_tracked(
            cmd_c, root, source="claude",
            agent=STAGE_ROLE_MAP.get(stage, "coordinator"), task=stage, capture_output=capture_output,
        )
        if capture_output and out:
            print(out, end="" if out.endswith("\n") else "\n")
        return returncode, out
    if eff_backend == "codex":
        cmd_x = ["codex", "exec", "-s", "workspace-write" if write_access else "read-only", *model_args, prompt]
        returncode, _, out = run_tracked(
            cmd_x, root, source="codex",
            agent=STAGE_ROLE_MAP.get(stage, "coordinator"), task=stage, capture_output=capture_output,
        )
        if capture_output and out:
            print(out, end="" if out.endswith("\n") else "\n")
        return returncode, out

    raise ValueError(f"Unsupported backend: {eff_backend}")


DEBATE_TARGETS: dict[str, dict[str, Any]] = {
    "method": {
        "stage": "critic_gate",
        "proposer_role": "method-theorist",
        "critic_role": "critic-gate",
        "input_files": ["literature/gap_analysis.md", "method/proposal.md", "method/math_proofs.md"],
        "review_out": "method/critic_review.md",
        "debate_dir": "method/debate",
    },
    "paper": {
        "stage": "paper_writing",
        "proposer_role": "paper-writer",
        "critic_role": "critic-gate",
        "input_files": ["paper/main.tex", "experiments/trajectory.jsonl", "findings.md"],
        "review_out": "paper/critic_review.md",
        "debate_dir": "paper/debate",
    },
    "gap": {
        "stage": "gap_analysis",
        "proposer_role": "paper-analyst",
        "critic_role": "critic-gate",
        "input_files": ["literature/survey.md", "literature/gap_analysis.md"],
        "review_out": "literature/gap_critic_review.md",
        "debate_dir": "literature/debate",
    },
}

VERDICT_LINE_RE = re.compile(r"^\s*(?:[-*]\s*)?(?:\*\*)?VERDICT:\s*(NO-GO|GO)\b", re.IGNORECASE | re.MULTILINE)
DIM_SCORE_RE = re.compile(r"\b(D[1-6])\b[^0-9\n]{0,20}([1-5](?:\.\d+)?)\s*(?:/\s*5)?")


def extract_debate_verdict(text: str) -> str:
    """Parse final VERDICT: GO or NO-GO from critic output (checking NO-GO first)."""
    matches = VERDICT_LINE_RE.findall(text)
    if matches:
        return matches[-1].upper()
    # Fallback scan for explicit NO-GO / GO token at end
    tail = text.strip().splitlines()[-3:] if text.strip() else []
    tail_txt = "\n".join(tail).upper()
    if "NO-GO" in tail_txt:
        return "NO-GO"
    if re.search(r"\bGO\b", tail_txt):
        return "GO"
    return "NO-GO"


def extract_dimension_scores(text: str) -> dict[str, float]:
    scores: dict[str, float] = {}
    for dim, val in DIM_SCORE_RE.findall(text):
        try:
            f = float(val)
            if 1.0 <= f <= 5.0:
                scores[dim] = f
        except ValueError:
            pass
    return scores


def _role_spec_hint(root: Path, role: str, backend: str) -> str:
    lab = find_lab_root(root)
    p = (lab / ".claude" / "agents" / f"{role}.md") if backend == "claude" else (lab / ".agents" / "roles" / f"{role}.md")
    try:
        return str(p.resolve()) if p.is_file() else f".claude/agents/{role}.md"
    except ValueError:
        return str(p)


def run_debate(
    root: Path,
    *,
    target: str = "method",
    rounds: int = 2,
    proposer_backend: str = "claude",
    critic_backend: str = "codex",
    proposer_cmd: str | None = None,
    critic_cmd: str | None = None,
) -> dict[str, Any]:
    """Run multi-round cross-agent adversarial debate (Critic <-> Proposer) until GO or max rounds."""
    if target not in DEBATE_TARGETS:
        raise ValueError(f"Unsupported debate target: {target}")
    if rounds < 1:
        raise ValueError("rounds must be >= 1")

    spec = DEBATE_TARGETS[target]
    debate_dir = root / spec["debate_dir"]
    debate_dir.mkdir(parents=True, exist_ok=True)
    review_out = root / spec["review_out"]
    proposer_role = spec["proposer_role"]
    critic_role = spec["critic_role"]
    files_txt = ", ".join(f"`{f}`" for f in spec["input_files"])
    state = load_state(root)

    history: list[dict[str, Any]] = []
    final_verdict = "NO-GO"
    final_critic_text = ""

    for rnd in range(1, rounds + 1):
        reviewed_inputs = input_hashes(root, target)
        c_file = debate_dir / f"round_{rnd}_critic.md"
        c_prompt_file = debate_dir / f"round_{rnd}_critic_prompt.md"
        prev_rebuttal = debate_dir / f"round_{rnd - 1}_rebuttal.md"
        prev_hint = (
            f"Read previous rebuttal `{prev_rebuttal.relative_to(root).as_posix()}` first.\n"
            if rnd > 1 and prev_rebuttal.is_file()
            else ""
        )
        c_prompt = (
            f"[DEBATE ROUND {rnd}/{rounds} — CRITIC TURN | target={target} | role={critic_role}]\n"
            f"Follow `{_role_spec_hint(root, critic_role, critic_backend)}`.\n"
            f"Topic: {state.get('topic') or '(unset)'} | Metric: {state.get('target_metric') or '(unset)'}.\n"
            f"Inspect artifacts: {files_txt}.\n"
            f"{prev_hint}"
            f"Score D1–D6 (1–5), cite verbatim `evidence_span` for every critical/major/minor issue, "
            f"write your review to `{c_file.relative_to(root).as_posix()}`, and end with a final line "
            f"`VERDICT: GO` or `VERDICT: NO-GO — <actionable fixes>`."
        )

        c_prompt += ('\nInclude fenced JSON: {"scores":{"D1":4,"D2":4,"D3":4,"D4":4,"D5":4,"D6":4},'
                     '"issues":[{"severity":"major","evidence_span":"path:line and exact quote",'
                     '"fix":"specific correction","resolved":false}],"recommendation":"NO-GO"}. '
                     'Use [] only when no issues remain. Score independently; these are example scores. '
                     'Method review judges the plan, not experimental success. Do not edit research inputs. '
                     'Only the controller computes GO and changes state.')

        # In interactive/prompt mode without pre-written round file, emit prompt and pause cleanly
        if backend_requires_interactive_handoff(critic_backend, critic_cmd) and not c_file.is_file():
            c_seat_wait = "antigravity" if critic_backend == "antigravity" else ("codex-reviewer" if critic_backend == "codex" else critic_role)
            emit_event(
                root,
                agent=c_seat_wait,
                event_type="DebatePrompt",
                status="IDLE",
                task=f"Round {rnd}/{rounds} ({target})",
                detail=f"Awaiting {c_file.name}",
            )
            _dispatch_backend(
                root,
                spec["stage"],
                c_prompt,
                backend=critic_backend,
                runner_cmd=None,
                prompt_file=c_prompt_file,
                role=critic_role,
                round_num=rnd,
                out_file=c_file,
            )
            return {
                "status": "paused_for_human_or_cli",
                "verdict": "pending",
                "round": rnd,
                "awaiting_file": str(c_file.relative_to(root).as_posix()),
                "prompt_file": str(c_prompt_file.relative_to(root).as_posix()),
                "history": history,
            }

        c_seat = "antigravity" if critic_backend == "antigravity" else ("codex-reviewer" if critic_backend == "codex" else critic_role)
        emit_event(root, agent=c_seat, event_type="DebateCriticStart", status="RUNNING", task=f"Round {rnd}/{rounds} ({target})", tool=critic_backend)
        if c_file.is_file() and (critic_cmd or critic_backend != "prompt"):
            c_file.unlink()
        c_rc, c_stdout = _dispatch_backend(
            root,
            spec["stage"],
            c_prompt,
            backend=critic_backend,
            runner_cmd=critic_cmd,
            prompt_file=c_prompt_file,
            role=critic_role,
            round_num=rnd,
            out_file=c_file,
            capture_output=True,
            write_access=False,
        )
        if not c_file.is_file() or c_file.stat().st_size == 0:
            if c_stdout.strip():
                atomic_write_text(c_file, c_stdout.rstrip() + "\n")
            else:
                emit_event(root, agent=c_seat, event_type="DebateCriticError", status="ERROR", detail=f"rc={c_rc}")
                raise RuntimeError(
                    f"Critic turn round {rnd} (rc={c_rc}) produced neither {c_file} nor stdout."
                )

        final_critic_text = c_file.read_text(encoding="utf-8", errors="replace")
        structured_review = parse_review(final_critic_text)
        verdict, review_errors = assess_review(structured_review, mode=resolve_audit_mode(state, None))
        if c_rc != 0:
            review_errors.append(f"Critic process failed: rc={c_rc}")
        if input_hashes(root, target) != reviewed_inputs or any(v is None for v in reviewed_inputs.values()):
            review_errors.append("Review inputs missing or changed during critic execution")
        if review_errors:
            verdict = "NO-GO"
        scores = structured_review.get("scores", {}) if structured_review else {}
        if not isinstance(scores, dict):
            scores = {}
        emit_event(
            root,
            agent=c_seat,
            event_type="DebateCriticEnd",
            status="IDLE",
            task=f"Round {rnd}/{rounds} ({target})",
            detail=f"VERDICT={verdict}",
            metadata={"scores": scores},
        )
        round_rec: dict[str, Any] = {
            "round": rnd,
            "critic_backend": "custom" if critic_cmd else critic_backend,
            "critic_file": str(c_file.relative_to(root).as_posix()),
            "contract_errors": review_errors,
            "scores": scores,
            "verdict": verdict,
        }

        if verdict == "GO":
            final_verdict = "GO"
            history.append(round_rec)
            break

        if rnd == rounds:
            final_verdict = "NO-GO"
            history.append(round_rec)
            break

        # Proposer rebuttal & revision turn
        r_file = debate_dir / f"round_{rnd}_rebuttal.md"
        r_prompt_file = debate_dir / f"round_{rnd}_rebuttal_prompt.md"
        r_prompt = (
            f"[DEBATE ROUND {rnd}/{rounds} — PROPOSER REBUTTAL | target={target} | role={proposer_role}]\n"
            f"Follow `{_role_spec_hint(root, proposer_role, proposer_backend)}`.\n"
            f"Read critic feedback `{c_file.relative_to(root).as_posix()}`.\n"
            f"Address every critical and major flaw by updating {files_txt} directly (do not hide assumptions). "
            f"Summarize your revisions and responses in `{r_file.relative_to(root).as_posix()}`."
        )

        if backend_requires_interactive_handoff(proposer_backend, proposer_cmd) and not r_file.is_file():
            history.append(round_rec)
            _dispatch_backend(
                root,
                spec["stage"],
                r_prompt,
                backend=proposer_backend,
                runner_cmd=None,
                prompt_file=r_prompt_file,
                role=proposer_role,
                round_num=rnd,
                out_file=r_file,
            )
            return {
                "status": "paused_for_human_or_cli",
                "verdict": "pending",
                "round": rnd,
                "awaiting_file": str(r_file.relative_to(root).as_posix()),
                "prompt_file": str(r_prompt_file.relative_to(root).as_posix()),
                "history": history,
            }

        p_seat = "antigravity" if proposer_backend == "antigravity" else ("codex-reviewer" if proposer_backend == "codex" else proposer_role)
        emit_event(root, agent=p_seat, event_type="DebateRebuttalStart", status="RUNNING", task=f"Round {rnd}/{rounds} ({target})", tool=proposer_backend)
        if r_file.is_file() and (proposer_cmd or proposer_backend != "prompt"):
            r_file.unlink()
        p_rc, p_stdout = _dispatch_backend(
            root,
            spec["stage"],
            r_prompt,
            backend=proposer_backend,
            runner_cmd=proposer_cmd,
            prompt_file=r_prompt_file,
            role=proposer_role,
            round_num=rnd,
            out_file=r_file,
            capture_output=True,
            write_access=True,
        )
        if not r_file.is_file() or r_file.stat().st_size == 0:
            if p_stdout.strip():
                atomic_write_text(r_file, p_stdout.rstrip() + "\n")
            else:
                emit_event(root, agent=p_seat, event_type="DebateRebuttalError", status="ERROR", detail=f"rc={p_rc}")
                raise RuntimeError(
                    f"Proposer rebuttal round {rnd} (rc={p_rc}) produced neither {r_file} nor stdout."
                )
        emit_event(root, agent=p_seat, event_type="DebateRebuttalEnd", status="IDLE", task=f"Round {rnd}/{rounds} ({target})", detail="Updated artifacts")

        round_rec["proposer_backend"] = "custom" if proposer_cmd else proposer_backend
        round_rec["rebuttal_file"] = str(r_file.relative_to(root).as_posix())
        history.append(round_rec)

    # Write consolidated critic_review.md preserving final verdict line
    summary_lines = [
        f"# Adversarial Debate Review (`target={target}`)",
        "",
        f"- **Timestamp (UTC):** `{utc_now_iso()}`",
        f"- **Pairing:** `{proposer_role}` (`{'custom' if proposer_cmd else proposer_backend}`) <-> `{critic_role}` (`{'custom' if critic_cmd else critic_backend}`)",
        f"- **Rounds Executed:** {len(history)} / {rounds}",
        "",
        "## Round Trajectory",
        "| Round | Verdict | Scores (D1–D6) | Critic Artifact | Rebuttal Artifact |",
        "|---|---|---|---|---|",
    ]
    for h in history:
        sc_txt = ", ".join(f"{k}={v:g}" for k, v in sorted(h.get("scores", {}).items())) or "—"
        summary_lines.append(
            f"| {h['round']} | {h['verdict']} | {sc_txt} | `{h['critic_file']}` | `{h.get('rebuttal_file', '—')}` |"
        )
    summary_lines.extend([
        "",
        "## Final Critic Assessment",
        "",
        final_critic_text.strip(),
    ])
    summary_lines.extend(["", "Controller validation: " + ("; ".join(review_errors) or "passed"), "", f"VERDICT: {final_verdict}"])

    atomic_write_text(review_out, "\n".join(summary_lines) + "\n")
    record_path = root / ("literature/critic_review.json" if target == "gap" else f"{review_out.parent.relative_to(root).as_posix()}/critic_review.json")
    atomic_write_json(record_path, {"review": structured_review, "input_hashes": reviewed_inputs,
                                   "verdict": final_verdict, "contract_errors": review_errors,
                                   "reviewer_backend": critic_backend, "reviewed_at": utc_now_iso()})

    if target in ("method", "paper"):
        update_state(
            root,
            {
                "gate_decision": final_verdict,
                "notes": f"Debate ({target}) finished in {len(history)} round(s): VERDICT={final_verdict}",
            },
            expected_stage=str(state.get('stage') or 'intake'),
        )
    _append_research_log(
        root,
        f"debate:{target}",
        f"DEBATE_{final_verdict}",
        str(state.get("active_hypothesis") or ""),
        f"{len(history)} round(s) ({proposer_backend} vs {critic_backend})",
    )
    return {
        "status": "completed",
        "target": target,
        "verdict": final_verdict,
        "rounds_executed": len(history),
        "review_file": str(review_out.relative_to(root).as_posix()),
        "history": history,
    }


def run_loop(
    root: Path,
    *,
    backend: str = "prompt",
    runner_cmd: str | None = None,
    hitl_mode: str = "checkpoints",
    max_steps: int = 12,
    max_retries: int = 2,
    require_multiseed: bool = False,
    debate_rounds: int = 0,
    critic_backend: str | None = None,
    audit_mode: str | None = None,
) -> int:
    """Run controlled state-machine transitions with retries, outer-loop pivots, and HITL stops."""
    for step_idx in range(1, max_steps + 1):
        state = load_state(root)
        stage = str(state.get("stage") or "intake")
        mode = resolve_audit_mode(state, audit_mode)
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

        eff_backend = resolve_backend_for_stage(stage, backend)

        # Optional multi-round adversarial debate at critic_gate (skipped in fast audit mode)
        if stage == "critic_gate" and mode == "strict" and debate_rounds > 0 and not runner_cmd and eff_backend != "prompt":
            deb_proposer = "claude" if backend == "auto" else eff_backend
            deb_critic = critic_backend or ("codex" if backend == "auto" else eff_backend)
            res = run_debate(
                root,
                target="method",
                rounds=debate_rounds,
                proposer_backend=deb_proposer,
                critic_backend=deb_critic,
            )
            if res.get("verdict") == "NO-GO":
                advance_stage(root, require_multiseed=require_multiseed, audit_mode=mode)
                continue

        # Check if current stage already satisfies its exit gate
        ready, missing = check_stage_exit_gate(root, stage, require_multiseed=require_multiseed, audit_mode=mode)
        if not ready:
            prompt = build_stage_prompt(root, stage, backend=eff_backend, audit_mode=mode)
            if backend_requires_interactive_handoff(eff_backend, runner_cmd):
                _dispatch_backend(root, stage, prompt, backend=eff_backend, runner_cmd=None)
                return 0

            dispatched_ok = False
            for attempt in range(1, max_retries + 1):
                before_review = input_hashes(root, "method") if stage == "critic_gate" else None
                if stage == "critic_gate":
                    previous_review = root / 'method/critic_review.md'
                    if previous_review.is_file():
                        import uuid
                        atomic_write_text(root / '.locks/review_history' / f'{uuid.uuid4().hex}.md', previous_review.read_text(encoding='utf-8'))
                        previous_review.unlink()
                with managed_agent_scope():
                    rc, dispatch_stdout = _dispatch_backend(root, stage, prompt, backend=eff_backend, runner_cmd=runner_cmd, capture_output=(stage == 'critic_gate'), write_access=(stage != 'critic_gate'))
                if load_state(root)["stage"] != stage:
                    print("orchestrator: stage changed during dispatch; stopped for review.", file=sys.stderr)
                    return 1
                if stage == "critic_gate":
                    review_file = root / 'method/critic_review.md'
                    if not review_file.is_file() and dispatch_stdout.strip():
                        atomic_write_text(review_file, dispatch_stdout)
                    review = parse_review(review_file.read_text(encoding='utf-8')) if review_file.is_file() else None
                    verdict, review_errors = assess_review(review, mode=mode)
                    if rc != 0 or input_hashes(root, 'method') != before_review or any(v is None for v in before_review.values()):
                        review_errors.append('Critic failed or inputs changed/missing')
                    if review_errors:
                        verdict = 'NO-GO'
                    atomic_write_json(root / 'method/critic_review.json', {'review': review, 'input_hashes': before_review,
                                      'verdict': verdict, 'contract_errors': review_errors, 'reviewed_at': utc_now_iso()})
                    update_state(root, {'gate_decision': verdict}, expected_stage=stage)
                ready_after, missing_after = check_stage_exit_gate(
                    root, stage, require_multiseed=require_multiseed, audit_mode=mode
                )
                if rc == 0 and ready_after:
                    dispatched_ok = True
                    break
                print(
                    f"orchestrator: stage={stage} (brain={eff_backend}) attempt {attempt}/{max_retries} incomplete: {missing_after}",
                    file=sys.stderr,
                )
            if not dispatched_ok:
                if stage == "critic_gate" and str(load_state(root).get("gate_decision") or "").upper() == "NO-GO":
                    advance_stage(root, require_multiseed=require_multiseed, audit_mode=mode)
                    continue
                print(f"orchestrator: halted at stage={stage} after {max_retries} attempt(s).", file=sys.stderr)
                return 1

        idx = STAGE_ORDER.index(stage)
        nxt = STAGE_ORDER[min(idx + 1, len(STAGE_ORDER) - 1)]
        if hitl_mode == "checkpoints" and (stage, nxt) in HITL_CHECKPOINT_TRANSITIONS:
            prompt = build_stage_prompt(root, nxt, backend=backend, audit_mode=mode)
            atomic_write_text(root / ".locks" / "next_prompt.md", prompt + "\n")
            print(f"orchestrator: HITL checkpoint reached before {stage} -> {nxt}. Review & run `orchestrator.py advance`.")
            return 0

        ok, new_stage, err_list = advance_stage(root, require_multiseed=require_multiseed, audit_mode=mode, expected_stage=stage)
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
    p_st.add_argument("--audit", default=None, choices=["fast", "strict"])
    p_st.add_argument("--json", action="store_true")

    p_adv = sub.add_parser("advance", help="Advance to next stage if exit gate passes")
    p_adv.add_argument("--require-multiseed", action="store_true")
    p_adv.add_argument("--audit", default=None, choices=["fast", "strict"])

    p_out = sub.add_parser("outer-eval", help="Evaluate Inner/Outer loop trajectory")
    p_out.add_argument("--apply-pivot", action="store_true", help="Automatically pivot to method if recommended")

    p_piv = sub.add_parser("pivot", help="Manually pivot back to method/gap_analysis/lit_review")
    p_piv.add_argument("--to", default="method", choices=["method", "gap_analysis", "lit_review"])
    p_piv.add_argument("--reason", default="Manual research pivot")

    p_loop = sub.add_parser("loop", help="Run controlled orchestration loop")
    p_loop.add_argument("--backend", default="prompt", choices=["prompt", "claude", "codex", "antigravity", "auto"])
    p_loop.add_argument("--runner-cmd", default=None, help="Custom shell template with {stage}, {backend}, and {prompt_file}")
    p_loop.add_argument("--hitl-mode", default="checkpoints", choices=["checkpoints", "step", "auto"])
    p_loop.add_argument("--max-steps", type=int, default=12)
    p_loop.add_argument("--max-retries", type=int, default=2)
    p_loop.add_argument("--require-multiseed", action="store_true")
    p_loop.add_argument("--audit", default=None, choices=["fast", "strict"])
    p_loop.add_argument("--debate-rounds", type=int, default=0, help="Run multi-round debate at critic_gate")
    p_loop.add_argument("--critic-backend", default=None, choices=["prompt", "claude", "codex", "antigravity"])

    p_deb = sub.add_parser("debate", help="Run multi-round cross-agent adversarial debate (Proposer <-> Critic)")
    p_deb.add_argument("--target", default="method", choices=["method", "paper", "gap"])
    p_deb.add_argument("--rounds", type=int, default=2, help="Max debate rounds (stops early on VERDICT: GO)")
    p_deb.add_argument("--proposer-backend", default="claude", choices=["claude", "codex", "antigravity", "prompt"])
    p_deb.add_argument("--critic-backend", default="codex", choices=["claude", "codex", "antigravity", "prompt"])
    p_deb.add_argument("--proposer-cmd", default=None, help="Custom command template for proposer")
    p_deb.add_argument("--critic-cmd", default=None, help="Custom command template for critic")
    p_deb.add_argument("--json", action="store_true")

    p_rep = sub.add_parser("report-html", help="Generate HTML progress presentation in to_human/")
    p_rep.add_argument("--out", type=Path, default=None)

    args = parser.parse_args(argv)
    root = (args.root or find_repo_root()).resolve()

    if args.cmd == "status":
        state = load_state(root)
        stage = str(state.get("stage") or "intake")
        mode = resolve_audit_mode(state, args.audit)
        ready, missing = check_stage_exit_gate(root, stage, require_multiseed=args.require_multiseed, audit_mode=mode)
        outer = evaluate_outer_loop(root) if stage in ("experimenting", "paper_writing", "done") else None
        payload = {
            "stage": stage,
            "role": STAGE_ROLE_MAP.get(stage, "coordinator"),
            "recommended_backend": STAGE_BACKEND_MAP.get(stage, "claude"),
            "audit_mode": mode,
            "ready_to_advance": ready,
            "missing_gates": missing,
            "outer_loop": outer,
            "state": state,
        }
        if args.json:
            print(json.dumps(payload, indent=2, ensure_ascii=False))
        else:
            print(
                f"Stage: {stage} (role={payload['role']}, brain={payload['recommended_backend']}, "
                f"audit={mode}, status={state.get('status')})"
            )
            print(f"Ready to advance: {ready}")
            if missing:
                print("Missing gates:")
                for m in missing:
                    print(f"  - {m}")
            if outer:
                print(f"Outer loop: {outer['decision']} — {outer['reason']}")
        return 0

    if args.cmd == "advance":
        ok, new_stage, missing = advance_stage(root, require_multiseed=args.require_multiseed, audit_mode=args.audit)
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
            debate_rounds=args.debate_rounds,
            critic_backend=args.critic_backend,
            audit_mode=args.audit,
        )

    if args.cmd == "debate":
        try:
            res = run_debate(
                root,
                target=args.target,
                rounds=args.rounds,
                proposer_backend=args.proposer_backend,
                critic_backend=args.critic_backend,
                proposer_cmd=args.proposer_cmd,
                critic_cmd=args.critic_cmd,
            )
        except Exception as exc:
            print(f"orchestrator debate error: {exc}", file=sys.stderr)
            return 1
        if args.json:
            print(json.dumps(res, indent=2, ensure_ascii=False))
        else:
            print(
                f"orchestrator debate: status={res['status']} verdict={res.get('verdict')} "
                f"rounds={res.get('rounds_executed', res.get('round'))}"
            )
        if res["status"] == "paused_for_human_or_cli":
            return 0
        return 0 if res.get("verdict") == "GO" else 1

    if args.cmd == "report-html":
        out = (args.out if args.out.is_absolute() else (root / args.out)) if args.out else None
        report_p = generate_progress_html(root, out_path=out)
        print(f"orchestrator: generated HTML progress report -> {report_p}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
