"""Evidence and review contracts. Structural validation never substitutes for semantic review."""
from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
from pathlib import Path
from typing import Any

from _common import find_lab_root, read_jsonl, sha256_file

CLAIM_KINDS = {"hypothesis", "prior_fact", "observation", "result", "definition", "configuration"}
EVIDENCE_STATES = {"unverified", "supported", "refuted", "inconclusive"}
REVIEW_INPUTS = {
    "method": ("literature/gap_analysis.md", "method/proposal.md", "method/math_proofs.md"),
    "gap": ("literature/survey.md", "literature/gap_analysis.md"),
    "paper": ("paper/main.tex", "experiments/trajectory.jsonl"),
}


def fingerprint(paths: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(paths, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def local_artifact(root: Path, raw: str) -> Path:
    """Resolve only inside this project or its shared paper cache, never arbitrary host files."""
    relative = Path(raw.split("#", 1)[0])
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        raise ValueError("Evidence artifact must be a relative path inside project/shared cache")
    base = find_lab_root(root) if relative.parts[0] == "shared" else root
    target = (base / relative).resolve()
    if not target.is_relative_to(base.resolve()) or not target.is_file():
        raise ValueError(f"Evidence artifact missing or outside workspace: {raw}")
    return target


def validate_evidence(root: Path, evidence: Any) -> list[str]:
    """Check an attested quote against immutable bytes; entailment remains the reviewer's job."""
    if not isinstance(evidence, dict):
        return ["Evidence must be an object"]
    errors = [f"Evidence missing {key}" for key in ("artifact", "sha256", "locator", "quote", "reviewer") if not str(evidence.get(key) or "").strip()]
    if errors:
        return errors
    try:
        path = local_artifact(root, str(evidence["artifact"]))
    except ValueError as exc:
        return [str(exc)]
    if sha256_file(path) != evidence["sha256"]:
        errors.append(f"Evidence hash changed: {evidence['artifact']}")
    if path.suffix.lower() not in {".md", ".txt", ".json", ".jsonl", ".csv", ".tex", ".log", ".py"}:
        errors.append("Quote evidence needs a text extraction/source file, not a binary PDF/image")
    elif str(evidence["quote"]) not in path.read_text(encoding="utf-8", errors="replace"):
        errors.append(f"Evidence quote not found: {evidence['artifact']}")
    return errors


def input_hashes(root: Path, target: str) -> dict[str, str | None]:
    paths = list(REVIEW_INPUTS[target])
    if target == "paper":
        paths.extend(p.relative_to(root).as_posix() for p in sorted((root / "paper/figures").glob("*")) if p.is_file())
        paths.extend(rel for rel in ("paper/table_sources.json", "paper/figure_review.json", "literature/references.bib") if (root / rel).is_file())
    if (root / "method/claims.json").is_file():
        paths.append("method/claims.json")
    return {rel: sha256_file(root / rel) if (root / rel).is_file() else None for rel in paths}


def parse_review(text: str) -> dict[str, Any] | None:
    candidates = re.findall(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidates += [text.strip()]
    for candidate in candidates:
        try:
            value = json.loads(candidate)
            if isinstance(value, dict) and "scores" in value:
                return value
        except (ValueError, TypeError):
            pass
    return None


def assess_review(review: Any, *, mode: str = "strict") -> tuple[str, list[str]]:
    if not isinstance(review, dict):
        return "NO-GO", ["Missing structured review JSON"]
    errors = []
    scores = review.get("scores")
    required = ("D4",) if mode == "fast" else tuple(f"D{i}" for i in range(1, 7))
    if not isinstance(scores, dict):
        scores = {}
    for key in required:
        value = scores.get(key)
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 1 <= value <= 5:
            errors.append(f"Missing/invalid score {key}")
        elif value < 3:
            errors.append(f"{key} below 3")
    if not errors and mode == "strict" and sum(scores[k] for k in required) / 6 < 3.8:
        errors.append("Mean D1-D6 below 3.8")
    issues = review.get("issues")
    if not isinstance(issues, list):
        errors.append("Missing issues array (use [] for no findings)")
    else:
        for issue in issues:
            if not isinstance(issue, dict) or not isinstance(issue.get('severity'), str) or issue["severity"] not in {"critical", "major", "minor", "suggestion"}:
                errors.append("Malformed review issue")
                continue
            if not all(str(issue.get(k) or "").strip() for k in ("evidence_span", "fix")):
                errors.append("Review issue needs evidence_span and fix")
            if issue.get("severity") in ("critical", "major") and issue.get("resolved") is not True:
                errors.append(f"Unresolved {issue['severity']} finding")
    if review.get("recommendation") != "GO":
        errors.append("Reviewer did not recommend GO")
    return ("NO-GO" if errors else "GO"), errors


def validate_saved_review(root: Path, target: str, *, mode: str = "strict") -> list[str]:
    path = root / ("paper/critic_review.json" if target == "paper" else "method/critic_review.json" if target == "method" else "literature/critic_review.json")
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(record, dict):
            raise ValueError('Review envelope must be an object')
    except (OSError, ValueError):
        return [f"Missing/invalid structured {target} critic_review.json; run orchestrator debate"]
    verdict, errors = assess_review(record.get("review"), mode=mode)
    if record.get("contract_errors"):
        errors.extend(str(e) for e in record["contract_errors"])
    current = input_hashes(root, target)
    if record.get("input_hashes") != current or any(v is None for v in current.values()):
        errors.append(f"{target} review inputs missing or changed; review again")
    if verdict != "GO" or record.get("verdict") != "GO":
        errors.append(f"{target} review is not GO")
    return errors


def load_claims(root: Path) -> tuple[dict[str, dict[str, Any]], list[str]]:
    path = root / "method/claims.json"
    if not path.is_file():
        return {}, []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data["claims"]
        if not isinstance(rows, list):
            raise ValueError("claims must be a list")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return {}, [f"Invalid method/claims.json: {exc}"]
    claims, errors = {}, []
    for item in rows:
        if not isinstance(item, dict):
            errors.append("Claim must be an object")
            continue
        ident = str(item.get("id") or "")
        if not re.fullmatch(r"C\d+", ident) or ident in claims:
            errors.append(f"Missing/duplicate claim ID: {ident}")
        claims[ident] = item
        if not isinstance(item.get('kind'), str) or item['kind'] not in CLAIM_KINDS or not isinstance(item.get('status'), str) or item['status'] not in EVIDENCE_STATES or not isinstance(item.get('statement'), str) or not item['statement'].strip():
            errors.append(f"{ident}: invalid kind/status/statement")
            continue
        if item.get("kind") == "hypothesis":
            falsification = item.get("falsification")
            if not isinstance(falsification, dict) or not all(str(falsification.get(k) or '').strip() for k in ('metric', 'comparison', 'failure_rule')):
                errors.append(f"{ident}: hypothesis needs falsification metric/comparison/failure_rule")
        if item.get("status") in {"supported", "refuted"}:
            evidence = item.get("evidence")
            if not isinstance(evidence, list) or not evidence:
                errors.append(f"{ident}: attested status needs evidence")
            else:
                for record in evidence:
                    errors.extend(f"{ident}: {message}" for message in validate_evidence(root, record))
    return claims, errors


def verified_best_run(root: Path, state: dict[str, Any]) -> tuple[bool, list[str]]:
    """Verification belongs to the best candidate's exact run, never a global Boolean."""
    from eval_guard import verify_eval
    if not state.get('eval_locked'):
        return False, ['Best verification requires current evaluation lock']
    eval_ok, eval_errors = verify_eval(root)
    if not eval_ok:
        return False, eval_errors
    rows = read_jsonl(root / "experiments/trajectory.jsonl")
    best = next((r for r in reversed(rows) if r.get("run_id") == state.get("best_run_id")), None) if state.get("best_run_id") else None
    if not best:
        return False, ["Best run has no immutable best_run_id; re-run verification"]
    if best.get("experiment") == "baseline" or best.get("is_baseline"):
        return False, ["Best run is baseline, not a candidate"]
    seeds = best.get("seeds")
    if not isinstance(seeds, list) or any(isinstance(s, bool) or not isinstance(s, int) for s in seeds) or len(set(seeds)) < 2 or best.get("returncode") != 0 or best.get("anomalies"):
        return False, ["Best candidate needs successful predeclared multi-seed verification"]
    if best.get("metric_value") != state.get("best_value") or best.get("experiment") != state.get("best_experiment"):
        return False, ["Best run does not match current best result"]
    if not best.get("code_hash") or not best.get("eval_manifest_hash") or not best.get("protocol_hash"):
        return False, ["Best verification lacks code/eval/protocol identity"]
    if not best.get("baseline_run_id"):
        return False, ["Best verification lacks paired baseline run"]
    baseline = next((r for r in rows if r.get("run_id") == best["baseline_run_id"]), None)
    if not baseline or baseline.get("metric_key") != best.get("metric_key") or baseline.get("seeds") != seeds or baseline.get("returncode") != 0 or baseline.get("anomalies"):
        return False, ["Baseline must use the same metric and predeclared seeds"]
    if not (baseline.get("is_baseline") or baseline.get("experiment") == "baseline"):
        return False, ["Paired run is not a baseline"]
    if baseline.get("eval_manifest_hash") != best.get("eval_manifest_hash") or best.get("eval_manifest_hash") != state.get("eval_manifest_hash"):
        return False, ["Evaluation identity differs from baseline/current project"]
    errors = []
    protocols = []
    current_claims, claim_errors = load_claims(root)
    errors.extend(claim_errors)
    for row in (baseline, best):
        errors.extend(validate_run_artifacts(root, row))
        if not row.get('fair_budget_required'):
            errors.append('Confirmatory verification requires recorded fair-budget checks')
        try:
            protocol = json.loads(local_artifact(root, row.get('protocol_file', '')).read_text(encoding='utf-8'))
            if not isinstance(protocol, dict):
                raise ValueError('Protocol must be an object')
            protocols.append(protocol)
            if protocol.get('purpose') != 'confirmatory' or row.get('purpose') != 'confirmatory':
                errors.append('Verification requires a predeclared confirmatory protocol')
            if any(protocol.get(k) != row.get(k) for k in ('metric_key', 'direction', 'seeds')):
                errors.append('Protocol differs from recorded run')
            if row is best and protocol.get('baseline_run_id') != baseline.get('run_id'):
                errors.append('Baseline pairing was not predeclared')
            snapshot = protocol.get('hypothesis_snapshot')
            if not isinstance(snapshot, dict) or snapshot.get('id') != protocol.get('hypothesis_id') or not snapshot.get('statement') or not snapshot.get('falsification'):
                errors.append('Protocol lacks pre-run hypothesis and falsification snapshot')
            elif row is best:
                current = current_claims.get(protocol.get('hypothesis_id'), {})
                if any(current.get(k) != snapshot[k] for k in ('id', 'statement', 'falsification')):
                    errors.append('Current hypothesis differs from preregistered run; retain exploratory revision separately')
        except (OSError, ValueError, TypeError):
            errors.append('Missing/invalid archived protocol')
    if len(protocols) == 2 and any(not protocols[0].get(k) or protocols[0].get(k) != protocols[1].get(k) for k in ('dataset', 'split')):
        errors.append('Baseline/candidate dataset and split must match')
    for key in ('params_m', 'flops_g', 'epochs'):
        base_cost, cost = (baseline.get('metrics') or {}).get(key), (best.get('metrics') or {}).get(key)
        if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v <= 0 for v in (base_cost, cost)):
            errors.append(f'Paired comparison lacks valid {key}')
        elif cost > base_cost * 1.05:
            errors.append(f'Paired comparison exceeds {key} budget')
        for row in (baseline, best):
            for measurement in (row.get('metrics') or {}).get('per_seed', {}).values():
                value = measurement.get(key)
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
                    errors.append(f'Per-seed comparison lacks valid {key}')
    if best.get('metric_key') != state.get('target_metric') or best.get('direction') != state.get('direction'):
        errors.append('Best result metric/direction differs from project')
    if errors:
        return False, errors
    return True, []


def validate_run_artifacts(root: Path, row: dict[str, Any]) -> list[str]:
    errors = []
    for field, hash_field in (('metrics_file', 'metrics_hash'), ('protocol_file', 'protocol_hash')):
        try:
            path = local_artifact(root, row.get(field, ''))
            if sha256_file(path) != row.get(hash_field):
                errors.append(f"Run {row.get('run_id')}: {field} hash mismatch")
            if field == 'metrics_file' and json.loads(path.read_text(encoding='utf-8')) != row.get('metrics'):
                errors.append('Archived metrics differ from trajectory')
        except (ValueError, OSError, TypeError):
            errors.append(f"Run {row.get('run_id')}: missing/invalid {field}")
    source_hashes = row.get('source_hashes')
    identity = {'files': source_hashes, 'command': row.get('command'), 'eval_command': row.get('eval_command')}
    if not isinstance(source_hashes, dict) or not source_hashes or fingerprint(identity) != row.get('code_hash'):
        errors.append('Run needs a recorded source code identity')
    else:
        try:
            archive = local_artifact(root, row.get('protocol_file', '')).parent
            for rel, digest in source_hashes.items():
                path = (archive / 'source' / rel).resolve()
                if not path.is_relative_to(archive.resolve()) or not path.is_file() or sha256_file(path) != digest:
                    errors.append('Archived source code missing/changed')
        except (ValueError, OSError, TypeError):
            errors.append('Archived source code unavailable')
    metrics = row.get('metrics') or {}
    if not isinstance(metrics, dict):
        return errors + ['Run metrics must be an object']
    if metrics.get(row.get('metric_key')) != row.get('metric_value'):
        errors.append('Recorded metric differs from archived metrics')
    seeds = row.get('seeds')
    if seeds:
        per_seed = metrics.get('per_seed', {})
        if not isinstance(seeds, list) or any(isinstance(s, bool) or not isinstance(s, int) for s in seeds) or not isinstance(per_seed, dict):
            return errors + ['Seeds/per_seed have invalid types']
        if len(set(seeds)) != len(seeds) or set(map(str, seeds)) != set(per_seed):
            errors.append('Incomplete/duplicate per-seed measurements')
        else:
            try:
                values = [per_seed[str(s)][row['metric_key']] for s in seeds]
                if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in values) or round(sum(values) / len(values), 6) != row.get('metric_value'):
                    errors.append('Per-seed mean differs from recorded metric')
                elif len(values) >= 2:
                    expected_std = round(statistics.stdev(values), 6)
                    if row.get('metric_std') != expected_std or metrics.get(f"{row['metric_key']}_std") != expected_std:
                        errors.append('Per-seed standard deviation differs from recorded metric')
            except (KeyError, TypeError, AttributeError):
                errors.append('Invalid per-seed measurement')
    return errors
