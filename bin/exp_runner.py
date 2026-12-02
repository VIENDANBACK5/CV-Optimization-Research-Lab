#!/usr/bin/env python3
"""Cross-platform locked experiment runner with strict validation, multi-seed rigor,
eval-tampering protection, budget fairness checks, and Git integration.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from _common import (
    CrossPlatformLock,
    append_jsonl,
    atomic_write_json,
    find_repo_root,
    git_info,
    run_git,
    utc_now_iso,
    read_jsonl,
    sha256_file,
)
from eval_guard import verify_eval
from live_events import emit_event
from state import load_state, update_state, is_managed_agent
from research_contracts import fingerprint, verified_best_run, load_claims

ANOMALY_RE = re.compile(r"\b(nan|inf|-inf|cuda out of memory|runtimeerror)\b", re.IGNORECASE)


def _is_better(new_val: float, old_val: float | None, direction: str) -> bool:
    if old_val is None:
        return True
    return new_val > old_val if direction == "maximize" else new_val < old_val


def _reject_json_constant(val: str) -> Any:
    raise ValueError(f"Non-standard JSON numeric constant disallowed: {val}")


def _extract_finite_float(data: dict[str, Any], key: str) -> float | None:
    raw = data.get(key)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    fval = float(raw)
    return fval if math.isfinite(fval) else None


def _read_metrics_strict(path: Path, metric_key: str) -> tuple[dict[str, Any], float | None, list[str]]:
    """Load metrics.json strictly, rejecting NaN/Inf/bool/missing keys."""
    if not path.is_file():
        return {}, None, ["missing_metrics_file"]
    try:
        raw_text = path.read_text(encoding="utf-8")
        data = json.loads(raw_text, parse_constant=_reject_json_constant)
    except Exception as exc:
        return {}, None, [f"bad_metrics_json:{exc}"]
    if not isinstance(data, dict):
        return {}, None, ["bad_metrics_json:root_not_object"]

    metric_val = _extract_finite_float(data, metric_key)
    if metric_val is None:
        raw_val = data.get(metric_key)
        if isinstance(raw_val, bool):
            return data, None, [f"bool_metric:{metric_key}"]
        return data, None, [f"missing_or_invalid_metric:{metric_key}"]
    return data, metric_val, []


def _check_budget_fairness(
    root: Path,
    metrics_data: dict[str, Any],
    *,
    is_baseline: bool,
    fair_budget: bool,
    max_params_m: float | None,
    max_flops_g: float | None,
    max_epochs: float | None,
    budget_tolerance: float = 1.05,
) -> list[str]:
    """Ensure candidate experiments respect explicit or baseline-matched compute caps."""
    issues: list[str] = []
    caps: dict[str, float] = {}
    if max_params_m is not None:
        caps["params_m"] = max_params_m
    if max_flops_g is not None:
        caps["flops_g"] = max_flops_g
    if max_epochs is not None:
        caps["epochs"] = max_epochs

    if fair_budget and not is_baseline:
        base_metrics = root / "experiments" / "baseline" / "metrics.json"
        if base_metrics.is_file():
            try:
                bdata = json.loads(base_metrics.read_text(encoding="utf-8"))
                for key in ("params_m", "flops_g", "epochs"):
                    bval = _extract_finite_float(bdata, key)
                    if bval is None or bval <= 0:
                        issues.append(f"missing_baseline_budget:{key}")
                    if bval is not None and bval > 0 and key not in caps:
                        caps[key] = bval * budget_tolerance
            except Exception:
                issues.append("invalid_baseline_budget_metrics")
        else:
            issues.append("missing_baseline_budget_metrics")

    if fair_budget:
        for key in ("params_m", "flops_g", "epochs"):
            val = _extract_finite_float(metrics_data, key)
            if val is None or val <= 0:
                issues.append(f"missing_or_invalid_budget:{key}")
            if not is_baseline and key not in caps:
                issues.append(f"missing_baseline_budget:{key}")

    for key, cap in caps.items():
        val = _extract_finite_float(metrics_data, key)
        if not math.isfinite(cap) or cap <= 0:
            issues.append(f"invalid_budget_cap:{key}")
        elif val is None or val <= 0:
            issues.append(f"missing_or_invalid_budget:{key}")
        elif val > cap:
            issues.append(f"unfair_budget:{key}={val:.4g}>{cap:.4g}")
    return issues


def _run_subprocess(
    cmd: list[str],
    root: Path,
    timeout_sec: int,
    extra_env: dict[str, str],
) -> tuple[int, bool, str]:
    from live_runtime import run_tracked
    env = os.environ.copy()
    env.update(extra_env)
    live_log = Path(extra_env["CV_LAB_LIVE_LOG_PATH"]) if extra_env.get("CV_LAB_LIVE_LOG_PATH") else None
    return run_tracked(cmd, root, source="harness", agent="experiment-coder",
                       task=Path(extra_env.get("CV_LAB_EXP_DIR", "thí nghiệm")).name,
                       timeout=timeout_sec, env=env, live_log=live_log)


def _sub_seed(cmd: list[str], seed: int | None) -> list[str]:
    if seed is None:
        return list(cmd)
    return [part.replace("{seed}", str(seed)) for part in cmd]


def _update_tree(
    root: Path,
    *,
    name: str,
    parent: str,
    hypothesis: str,
    metric_key: str,
    metric_val: float | None,
    decision: str,
    git_commit: str | None,
    git_branch: str | None,
) -> None:
    tree_path = root / "experiments" / "tree.json"
    tree: dict[str, Any] = {"nodes": {}}
    if tree_path.is_file():
        try:
            loaded = json.loads(tree_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("nodes"), dict):
                tree = loaded
        except Exception:
            pass
    tree["nodes"][name] = {
        "name": name,
        "parent": parent,
        "hypothesis": hypothesis,
        "metric_key": metric_key,
        "metric_value": metric_val,
        "decision": decision,
        "git_commit": git_commit,
        "git_branch": git_branch,
        "updated_at": utc_now_iso(),
    }
    atomic_write_json(tree_path, tree)


def _git_dirty_code_files(root: Path, ginfo: dict[str, Any]) -> list[str]:
    ignored_prefixes = (
        "experiments/trajectory.jsonl",
        "experiments/tree.json",
        "research_state.json",
        "research_log.md",
        "findings.md",
        "paper/audit_report.md",
    )
    dirty = []
    for path in ginfo.get("changed_files") or []:
        norm = path.replace("\\", "/")
        if norm.startswith(ignored_prefixes) or norm.endswith("/run.log"):
            continue
        dirty.append(norm)
    return dirty


def _maybe_git_finalize(
    root: Path,
    ginfo: dict[str, Any],
    *,
    name: str,
    decision: str,
    metric_key: str,
    metric_val: float | None,
    auto_commit: bool,
    auto_rollback: bool,
) -> str | None:
    if not ginfo.get("is_repo"):
        return ginfo.get("head")

    if decision == "KEEP" and auto_commit:
        run_git(root, ["add", "-A"])
        msg = f"exp({name}): KEEP {metric_key}={metric_val}"
        run_git(root, ["commit", "-m", msg])
        return git_info(root).get("head")

    if decision != "KEEP" and auto_rollback:
        # Restore tracked source/method files without erasing trajectory/logs/state
        for folder in ("src", "method"):
            if (root / folder).exists():
                run_git(root, ["checkout", "--", folder])
        exp_dir = root / "experiments" / name
        if exp_dir.exists():
            # Keep run.log and metrics.json for post-mortem, restore tracked code files if any
            for p in exp_dir.rglob("*.py"):
                rel = p.relative_to(root).as_posix()
                chk = run_git(root, ["ls-files", "--error-unmatch", rel])
                if chk.returncode == 0:
                    run_git(root, ["checkout", "--", rel])
    return git_info(root).get("head")


def _aggregate_seed_metrics(
    per_seed: dict[int, dict[str, Any]],
    metric_key: str,
) -> tuple[dict[str, Any], float, float]:
    """Compute mean, sample std, min, max, and 95% CI across seeds."""
    vals = [float(d[metric_key]) for d in per_seed.values()]
    mean_v = statistics.mean(vals)
    std_v = statistics.stdev(vals) if len(vals) > 1 else 0.0
    ci95 = (1.96 * std_v / math.sqrt(len(vals))) if len(vals) > 1 else 0.0

    agg: dict[str, Any] = {
        metric_key: round(mean_v, 6),
        f"{metric_key}_std": round(std_v, 6),
        f"{metric_key}_min": round(min(vals), 6),
        f"{metric_key}_max": round(max(vals), 6),
        f"{metric_key}_ci95": round(ci95, 6),
        "seeds": sorted(per_seed.keys()),
        "per_seed": {str(k): v for k, v in sorted(per_seed.items())},
    }
    # Average shared secondary numeric metrics (e.g., params_m, flops_g, epochs, fps)
    all_keys = set().union(*(d.keys() for d in per_seed.values()))
    for k in sorted(all_keys):
        if k == metric_key or k in agg:
            continue
        nums = [_extract_finite_float(d, k) for d in per_seed.values()]
        if nums and all(x is not None for x in nums):
            agg[k] = round(statistics.mean(x for x in nums if x is not None), 6)
    return agg, mean_v, std_v


def run_experiment(
    root: Path,
    name: str,
    cmd: list[str],
    *,
    is_baseline: bool = False,
    require_baseline: bool = False,
    hypothesis: str = "",
    parent: str = "",
    metric_key: str = "metric",
    direction: str = "maximize",
    timeout_sec: int = 1800,
    metrics_file: Path | None = None,
    seeds: list[int] | None = None,
    eval_cmd: list[str] | None = None,
    require_eval_lock: bool = False,
    fair_budget: bool = False,
    max_params_m: float | None = None,
    max_flops_g: float | None = None,
    max_epochs: float | None = None,
    require_clean: bool = False,
    auto_commit: bool = False,
    auto_rollback: bool = False,
    protocol_file: Path | None = None,
) -> int:
    state = load_state(root)
    if Path(name).name != name or name in {".", ".."}:
        raise ValueError("Experiment name must be one directory name")
    if seeds and len(set(seeds)) != len(seeds):
        raise ValueError("Seeds must be unique; repeats do not count as replication")
    if require_baseline and not is_baseline and not state.get("baseline_reproduced"):
        print(
            "BLOCKED: baseline_reproduced is false in research_state.json. "
            "Reproduce baseline first with --baseline before running optimizations.",
            file=sys.stderr,
        )
        return 3

    # Anti-reward-hacking: verify immutable eval guard before running
    if require_eval_lock and not state.get("eval_locked"):
        print(
            "BLOCKED: --require-eval-lock set, but eval_locked is false. "
            "Run: python bin/eval_guard.py lock <eval_paths>",
            file=sys.stderr,
        )
        return 4
    eval_ok, eval_errs = verify_eval(root)
    if not eval_ok:
        for err in eval_errs:
            print(f"BLOCKED (eval_tampered): {err}", file=sys.stderr)
        return 4

    ginfo = git_info(root)
    if require_clean and ginfo.get("is_repo"):
        dirty_code = _git_dirty_code_files(root, ginfo)
        if dirty_code:
            print(
                f"BLOCKED (--require-clean): uncommitted code changes: {', '.join(dirty_code)}",
                file=sys.stderr,
            )
            return 5

    exp_dir = root / "experiments" / name
    exp_dir.mkdir(parents=True, exist_ok=True)
    log_path = exp_dir / "run.log"
    m_path = metrics_file if metrics_file else (exp_dir / "metrics.json")
    if not m_path.is_absolute():
        m_path = root / m_path

    lock_path = root / ".locks" / "gpu_exp.lock"
    import uuid
    run_id = uuid.uuid4().hex
    seed_list: list[int | None] = list(seeds) if seeds else [None]
    print(f"exp_runner: waiting for gpu_exp lock ({name}) ...")
    with CrossPlatformLock(lock_path, timeout_sec=float(timeout_sec)):
        state = load_state(root)
        protocol = {"purpose": "exploratory", "metric_key": metric_key, "direction": direction, "seeds": seeds,
                    "hypothesis_id": hypothesis or name}
        if protocol_file:
            supplied = protocol_file if protocol_file.is_absolute() else root / protocol_file
            protocol = json.loads(supplied.read_text(encoding="utf-8"))
            if not isinstance(protocol, dict):
                raise ValueError('Protocol must be a JSON object')
            if any(protocol.get(k) != v for k, v in {"metric_key": metric_key, "direction": direction, "seeds": seeds}.items()):
                raise ValueError("Protocol metric/direction/seeds differ from command")
            if protocol.get("purpose") not in {"exploratory", "confirmatory"}:
                raise ValueError("Protocol purpose must be exploratory or confirmatory")
            if protocol.get("purpose") == "confirmatory" and (not seeds or len(seeds) < 2 or not all(protocol.get(k) for k in ("hypothesis_id", "dataset", "split")) or not state.get("eval_locked")):
                raise ValueError("Confirmatory protocol needs hypothesis_id, dataset, split, >=2 seeds and eval lock")
            if not is_baseline and protocol.get("purpose") == "confirmatory" and not protocol.get("baseline_run_id"):
                raise ValueError("Confirmatory candidate protocol needs baseline_run_id")
            if protocol.get('purpose') == 'confirmatory':
                claims, claim_errors = load_claims(root)
                claim = claims.get(protocol['hypothesis_id'])
                if claim_errors or not claim or claim.get('kind') != 'hypothesis':
                    raise ValueError('Confirmatory protocol needs a valid hypothesis in method/claims.json: ' + '; '.join(claim_errors))
                protocol['hypothesis_snapshot'] = {key: claim[key] for key in ('id', 'statement', 'falsification')}
        source_paths = set((root / "src").rglob("*.py")) if (root / "src").exists() else set()
        source_paths.update(p for part in [*cmd, *(eval_cmd or [])] if (p := (root / part)).is_file() and p.is_relative_to(root))
        source_hashes = {p.relative_to(root).as_posix(): sha256_file(p) for p in sorted(source_paths)}
        code_hash = fingerprint({'files': source_hashes, 'command': cmd, 'eval_command': eval_cmd})
        archive = exp_dir / "runs" / run_id
        archive.mkdir(parents=True, exist_ok=True)
        atomic_write_json(archive / "protocol.json", protocol)
        atomic_write_json(archive / "source_hashes.json", source_hashes)
        import shutil
        for rel in source_hashes:
            snapshot = archive / 'source' / rel
            snapshot.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / rel, snapshot)
        protocol_hash = sha256_file(archive / "protocol.json")
        emit_event(
            root,
            agent="experiment-coder",
            event_type="ExperimentStart",
            status="RUNNING",
            task=f"{name} ({hypothesis or name})",
            tool="exp_runner",
            detail=f"metric={metric_key} seeds={seeds or ['single']}",
        )
        start_updates = {"status": "running", "active_hypothesis": hypothesis or name}
        if not is_managed_agent():
            start_updates["stage"] = "baseline" if is_baseline else "experimenting"
        update_state(root, start_updates)
        log_path.write_text("", encoding="utf-8")
        t0 = time.monotonic()
        all_logs: list[str] = []
        anomalies: list[str] = []
        per_seed_data: dict[int, dict[str, Any]] = {}
        rc = 0
        timed_out = False

        for s in seed_list:
            if m_path.is_file():
                m_path.unlink()
            seed_env = {
                "CV_LAB_EXP_DIR": str(exp_dir),
                "CV_LAB_METRICS_PATH": str(m_path),
                "CV_LAB_LIVE_LOG_PATH": str(log_path),
            }
            if s is not None:
                seed_env["CV_LAB_SEED"] = str(s)
                seed_header = f"\n=== [exp_runner] seed={s} ===\n"
                all_logs.append(seed_header)
                with log_path.open("a", encoding="utf-8") as live_log:
                    live_log.write(seed_header)
                if m_path == (exp_dir / "metrics.json") and m_path.is_file():
                    m_path.unlink()

            step_cmd = _sub_seed(cmd, s)
            s_rc, s_to, s_out = _run_subprocess(step_cmd, root, timeout_sec, seed_env)
            all_logs.append(s_out)
            if s_to:
                timed_out = True
            if s_rc != 0:
                rc = s_rc

            if s_rc == 0 and not s_to and eval_cmd:
                ev_cmd = _sub_seed(eval_cmd, s)
                e_rc, e_to, e_out = _run_subprocess(ev_cmd, root, timeout_sec, seed_env)
                all_logs.append("\n--- [exp_runner] eval_cmd ---\n" + e_out)
                if e_to:
                    timed_out = True
                if e_rc != 0:
                    rc = e_rc
                    anomalies.append("eval_cmd_failed")

            if s_rc == 0 and not timed_out:
                m_data, m_val, m_errs = _read_metrics_strict(m_path, metric_key)
                anomalies.extend(m_errs)
                if s is not None and m_val is not None:
                    per_seed_data[s] = m_data
                    atomic_write_json(exp_dir / f"seed_{s}_metrics.json", m_data)

            if rc != 0 or timed_out:
                break

        wall_sec = round(time.monotonic() - t0, 2)
        log_text = "".join(all_logs)
        log_path.write_text(log_text, encoding="utf-8")

        anomalies.extend(m.group(0).lower() for m in ANOMALY_RE.finditer(log_text))
        post_eval_ok, post_eval_errors = verify_eval(root)
        if not post_eval_ok:
            anomalies.extend(f"eval_changed:{e}" for e in post_eval_errors)
        if any(not (root / rel).is_file() or sha256_file(root / rel) != digest for rel, digest in source_hashes.items()):
            anomalies.append("source_changed_during_run")
        anomalies = sorted(set(anomalies))

        metrics_data: dict[str, Any] = {}
        metric_val: float | None = None
        metric_std: float | None = None

        if seeds and len(per_seed_data) == len(seeds) and rc == 0 and not timed_out:
            metrics_data, metric_val, metric_std = _aggregate_seed_metrics(per_seed_data, metric_key)
            atomic_write_json(m_path, metrics_data)
        elif not seeds and rc == 0 and not timed_out:
            metrics_data, metric_val, m_errs = _read_metrics_strict(m_path, metric_key)
            if m_errs:
                anomalies = sorted(set([*anomalies, *m_errs]))

        if metrics_data:
            budget_issues = _check_budget_fairness(
                root,
                metrics_data,
                is_baseline=is_baseline,
                fair_budget=fair_budget,
                max_params_m=max_params_m,
                max_flops_g=max_flops_g,
                max_epochs=max_epochs,
            )
            if budget_issues:
                anomalies = sorted(set([*anomalies, *budget_issues]))
        if fair_budget and per_seed_data:
            for seed, data in per_seed_data.items():
                anomalies.extend(f"seed_{seed}:{error}" for error in _check_budget_fairness(root, data, is_baseline=is_baseline, fair_budget=True,
                                 max_params_m=max_params_m, max_flops_g=max_flops_g, max_epochs=max_epochs))

        # Strict verification: ALL checks must pass for ok=True
        ok = (
            (rc == 0)
            and (not timed_out)
            and (metric_val is not None)
            and (not anomalies)
        )
        decision = "KEEP" if ok else "DISCARD"
        best_so_far = state.get("best_value")
        improved = False

        if ok and not is_baseline and metric_val is not None:
            previous = next((r for r in reversed(read_jsonl(root / "experiments/trajectory.jsonl")) if r.get("run_id") == state.get("best_run_id")), {})
            verifying_same = protocol.get("purpose") == "confirmatory" and previous.get("experiment") == name and previous.get("code_hash") == code_hash and previous.get("purpose") != "confirmatory"
            if isinstance(best_so_far, (int, float)) and not _is_better(
                metric_val, float(best_so_far), direction
            ) and not verifying_same:
                decision = "DISCARD_NO_GAIN"
            else:
                improved = True

        final_head = _maybe_git_finalize(
            root,
            ginfo,
            name=name,
            decision=decision,
            metric_key=metric_key,
            metric_val=metric_val,
            auto_commit=auto_commit,
            auto_rollback=auto_rollback,
        )

        record = {
            "ts": utc_now_iso(),
            "experiment": name,
            "parent": parent or ("baseline" if not is_baseline else "root"),
            "hypothesis": hypothesis or ("baseline" if is_baseline else name),
            "command": cmd,
            "eval_command": eval_cmd,
            "seeds": seeds,
            "run_id": run_id, "is_baseline": is_baseline, "direction": direction,
            "fair_budget_required": fair_budget,
            "purpose": protocol.get("purpose"), "protocol_hash": protocol_hash,
            "protocol_file": (archive / "protocol.json").relative_to(root).as_posix(),
            "code_hash": code_hash, "source_hashes": source_hashes,
            "eval_manifest_hash": state.get("eval_manifest_hash"),
            "baseline_run_id": protocol.get("baseline_run_id"),
            "returncode": rc,
            "wall_sec": wall_sec,
            "metric_key": metric_key,
            "metric_value": round(metric_val, 6) if metric_val is not None else None,
            "metric_std": round(metric_std, 6) if metric_std is not None else None,
            "anomalies": anomalies,
            "decision": decision,
            "git_commit": final_head,
            "git_branch": ginfo.get("branch"),
            "git_dirty": bool(ginfo.get("dirty")),
            "eval_locked": bool(state.get("eval_locked")),
            "metrics": metrics_data,
            "log": str(log_path.relative_to(root)),
        }
        archive = exp_dir / "runs" / run_id
        archive.mkdir(parents=True, exist_ok=True)
        (archive / "run.log").write_text(log_text, encoding="utf-8")
        atomic_write_json(archive / "metrics.json", metrics_data)
        record["log"] = str((archive / "run.log").relative_to(root).as_posix())
        record["metrics_file"] = str((archive / "metrics.json").relative_to(root).as_posix())
        record["metrics_hash"] = sha256_file(archive / "metrics.json")
        append_jsonl(root / "experiments" / "trajectory.jsonl", record)
        _update_tree(
            root,
            name=name,
            parent=record["parent"],
            hypothesis=record["hypothesis"],
            metric_key=metric_key,
            metric_val=record["metric_value"],
            decision=decision,
            git_commit=final_head,
            git_branch=ginfo.get("branch"),
        )

        cur_stagnant = int(state.get("stagnant_iters") or 0)
        updates: dict[str, Any] = {
            "stage": "experimenting" if not is_baseline else ("experimenting" if ok else "baseline"),
            "status": "idle" if ok else "failed",
            "iteration": int(state.get("iteration") or 0) + 1,
            "target_metric": metric_key,
            "direction": direction,
        }
        if is_managed_agent():
            updates.pop("stage", None)
        if is_baseline and ok and metric_val is not None:
            updates["baseline_reproduced"] = True
            updates["baseline_value"] = round(metric_val, 6)
            updates["stagnant_iters"] = 0
            if state.get("best_value") is None:
                updates["best_experiment"] = name
                updates["best_value"] = round(metric_val, 6)
                updates["best_run_id"] = run_id
        elif ok and metric_val is not None:
            cur_best = state.get("best_value")
            cur_best_f = float(cur_best) if isinstance(cur_best, (int, float)) else None
            previous = next((r for r in reversed(read_jsonl(root / "experiments/trajectory.jsonl")) if r.get("run_id") == state.get("best_run_id")), {})
            verifying_same = protocol.get("purpose") == "confirmatory" and previous.get("experiment") == name and previous.get("code_hash") == record["code_hash"] and previous.get("purpose") != "confirmatory"
            if _is_better(metric_val, cur_best_f, direction) or verifying_same:
                updates["best_experiment"] = name
                updates["best_value"] = round(metric_val, 6)
                updates["best_run_id"] = run_id
                updates["stagnant_iters"] = 0
            else:
                updates["stagnant_iters"] = cur_stagnant + 1
        else:
            updates["stagnant_iters"] = cur_stagnant + 1

        updates["multi_seed_verified"] = verified_best_run(root, {**state, **updates})[0]

        if anomalies:
            updates["notes"] = f"{name}: {decision} anomalies={anomalies}"
        else:
            std_txt = f"±{metric_std:.4g}" if metric_std is not None else ""
            updates["notes"] = f"{name}: {decision} ({metric_key}={metric_val}{std_txt}, {wall_sec}s)"

        update_state(root, updates)
        emit_event(
            root,
            agent="experiment-coder",
            event_type="ExperimentEnd",
            status="IDLE" if ok else "ERROR",
            task=name,
            tool="exp_runner",
            detail=f"{decision} {metric_key}={record['metric_value']} ({wall_sec}s)"
            + (f" anomalies={anomalies}" if anomalies else ""),
        )
        print(
            f"exp_runner: {name} rc={rc} wall={wall_sec}s "
            f"{metric_key}={record['metric_value']} decision={decision}"
        )
        if anomalies:
            print(f"exp_runner: WARNING anomalies detected: {anomalies}", file=sys.stderr)
        return 0 if ok else (rc or 1)


def _parse_seeds(raw: str | None) -> list[int] | None:
    if not raw:
        return None
    out: list[int] = []
    for part in raw.split(","):
        p = part.strip()
        if p:
            out.append(int(p))
    return out or None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run a locked CV/Optimization experiment.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--name", required=True, help="Experiment directory name under experiments/")
    parser.add_argument("--baseline", action="store_true", help="Mark as baseline reproduction run")
    parser.add_argument("--require-baseline", action="store_true", help="Refuse if baseline not reproduced")
    parser.add_argument("--hypothesis", default="")
    parser.add_argument("--parent", default="", help="Parent experiment name for search tree tracking")
    parser.add_argument("--metric-key", default="metric")
    parser.add_argument("--direction", choices=["maximize", "minimize"], default="maximize")
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--metrics-file", type=Path, default=None)
    parser.add_argument("--seeds", default=None, help="Comma-separated seeds, e.g. 0,1,2")
    parser.add_argument("--protocol", type=Path, default=None, help="Predeclared JSON protocol; required for confirmatory verification")
    parser.add_argument("--eval-cmd", default=None, help="Optional sealed evaluation command run after training")
    parser.add_argument("--require-eval-lock", action="store_true", help="Block unless eval_guard has locked eval files")
    parser.add_argument("--fair-budget", action="store_true", help="Enforce Params/FLOPs/Epochs <= 1.05x baseline")
    parser.add_argument("--max-params-m", type=float, default=None)
    parser.add_argument("--max-flops-g", type=float, default=None)
    parser.add_argument("--max-epochs", type=float, default=None)
    parser.add_argument("--require-clean", action="store_true", help="Refuse if tracked source files are uncommitted")
    parser.add_argument("--auto-commit", action="store_true", help="Auto git commit on KEEP")
    parser.add_argument("--auto-rollback", action="store_true", help="Auto git checkout tracked src/method on DISCARD")
    parser.add_argument("cmd", nargs=argparse.REMAINDER, help="Command after --")
    args = parser.parse_args(argv)

    cmd = list(args.cmd)
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        print("error: missing command after --", file=sys.stderr)
        return 2

    root = (args.root or find_repo_root()).resolve()
    eval_cmd = shlex.split(args.eval_cmd) if args.eval_cmd else None
    try:
        seeds = _parse_seeds(args.seeds)
    except ValueError as exc:
        print(f"error: invalid --seeds ({exc})", file=sys.stderr)
        return 2

    return run_experiment(
        root,
        args.name,
        cmd,
        is_baseline=args.baseline,
        require_baseline=args.require_baseline,
        hypothesis=args.hypothesis,
        parent=args.parent,
        metric_key=args.metric_key,
        direction=args.direction,
        timeout_sec=args.timeout,
        metrics_file=args.metrics_file,
        seeds=seeds,
        eval_cmd=eval_cmd,
        require_eval_lock=args.require_eval_lock,
        fair_budget=args.fair_budget,
        max_params_m=args.max_params_m,
        max_flops_g=args.max_flops_g,
        max_epochs=args.max_epochs,
        require_clean=args.require_clean,
        auto_commit=args.auto_commit,
        auto_rollback=args.auto_rollback,
        protocol_file=args.protocol,
    )


if __name__ == "__main__":
    raise SystemExit(main())
