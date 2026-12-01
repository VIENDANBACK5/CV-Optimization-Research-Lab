#!/usr/bin/env python3
"""Generate publication-ready figures directly from verified experiment logs.

Reads experiments/trajectory.jsonl and writes charts + paper/figures/manifest.json
so every figure embedded in LaTeX is grounded in real logged runs.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, find_repo_root, read_jsonl, utc_now_iso
from state import load_state


def _latest_passing_by_exp(traj: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for rec in traj:
        if rec.get("returncode") == 0 and isinstance(rec.get("metric_value"), (int, float)):
            name = str(rec.get("experiment") or "")
            if name:
                latest[name] = rec
    return list(latest.values())


def generate_figures(root: Path, *, out_dir: Path | None = None) -> dict[str, Any]:
    """Generate trajectory, ablation, and Pareto figures into paper/figures/."""
    try:
        import matplotlib  # type: ignore
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt  # type: ignore
    except ImportError as exc:
        raise RuntimeError(
            "matplotlib is required to plot figures. Install optional CV deps: pip install matplotlib"
        ) from exc

    traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
    valid_runs = [r for r in traj if isinstance(r.get("metric_value"), (int, float))]
    if not valid_runs:
        raise ValueError("No numeric experiment runs found in experiments/trajectory.jsonl.")

    state = load_state(root)
    fig_dir = out_dir or (root / "paper" / "figures")
    fig_dir.mkdir(parents=True, exist_ok=True)

    metric_key = str(state.get("target_metric") or valid_runs[0].get("metric_key") or "metric")
    baseline_val = state.get("baseline_value")
    manifest: dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "metric_key": metric_key,
        "figures": {},
    }

    # 1. Optimization trajectory chart
    xs = list(range(1, len(valid_runs) + 1))
    ys = [float(r["metric_value"]) for r in valid_runs]
    yerrs = [float(r["metric_std"]) if isinstance(r.get("metric_std"), (int, float)) else 0.0 for r in valid_runs]
    colors = ["#2e7d32" if r.get("decision") == "KEEP" else "#c62828" for r in valid_runs]
    labels = [str(r.get("experiment") or i) for i, r in zip(xs, valid_runs)]

    fig, ax = plt.subplots(figsize=(6.4, 3.8), dpi=300)
    ax.plot(xs, ys, color="#546e7a", linewidth=1.3, zorder=1)
    for x, y, ye, c, lbl in zip(xs, ys, yerrs, colors, labels):
        ax.errorbar(x, y, yerr=ye if ye > 0 else None, fmt="o", color=c, capsize=3, zorder=2)
        ax.annotate(lbl, (x, y), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=7.5)
    if isinstance(baseline_val, (int, float)):
        ax.axhline(float(baseline_val), linestyle="--", color="#37474f", linewidth=1.0, label=f"Baseline ({baseline_val})")
        ax.legend(fontsize=8)
    ax.set_xlabel("Iteration")
    ax.set_ylabel(metric_key)
    ax.set_title("Optimization Trajectory")
    ax.grid(True, linestyle=":", alpha=0.5)
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(fig_dir / f"trajectory.{ext}")
    plt.close(fig)
    manifest["figures"]["trajectory"] = {
        "files": ["figures/trajectory.png", "figures/trajectory.pdf"],
        "experiments": labels,
        "values": ys,
    }

    # 2. Ablation / Comparison bar chart (latest passing run per experiment)
    passing = _latest_passing_by_exp(traj)
    if passing:
        p_names = [str(r["experiment"]) for r in passing]
        p_vals = [float(r["metric_value"]) for r in passing]
        p_stds = [float(r["metric_std"]) if isinstance(r.get("metric_std"), (int, float)) else 0.0 for r in passing]
        bar_colors = ["#455a64" if n == "baseline" else "#1565c0" for n in p_names]

        fig, ax = plt.subplots(figsize=(6.2, 3.8), dpi=300)
        bars = ax.bar(
            range(len(p_names)),
            p_vals,
            yerr=p_stds if any(s > 0 for s in p_stds) else None,
            capsize=4,
            color=bar_colors,
            alpha=0.9,
        )
        ax.set_xticks(range(len(p_names)))
        ax.set_xticklabels(p_names, rotation=20, ha="right", fontsize=8)
        ax.set_ylabel(metric_key)
        ax.set_title("Baseline vs Variants (Ablation)")
        ax.grid(True, axis="y", linestyle=":", alpha=0.5)
        for rect, val in zip(bars, p_vals):
            ax.annotate(
                f"{val:.2f}",
                (rect.get_x() + rect.get_width() / 2, rect.get_height()),
                textcoords="offset points",
                xytext=(0, 4),
                ha="center",
                fontsize=7.5,
            )
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(fig_dir / f"ablation.{ext}")
        plt.close(fig)
        manifest["figures"]["ablation"] = {
            "files": ["figures/ablation.png", "figures/ablation.pdf"],
            "experiments": p_names,
            "values": p_vals,
        }

    # 3. Pareto accuracy vs compute cost (if flops_g or params_m present)
    cost_key = next(
        (
            k
            for k in ("flops_g", "params_m")
            if sum(
                1
                for r in passing
                if isinstance((r.get("metrics") or {}).get(k), (int, float))
                and not isinstance((r.get("metrics") or {}).get(k), bool)
            )
            >= 2
        ),
        None,
    )
    if cost_key:
        pts = [r for r in passing if isinstance((r.get("metrics") or {}).get(cost_key), (int, float))]
        cx = [float(r["metrics"][cost_key]) for r in pts]
        cy = [float(r["metric_value"]) for r in pts]
        cn = [str(r["experiment"]) for r in pts]
        fig, ax = plt.subplots(figsize=(5.8, 3.8), dpi=300)
        ax.scatter(cx, cy, c="#00897b", s=55)
        for x, y, lbl in zip(cx, cy, cn):
            ax.annotate(lbl, (x, y), textcoords="offset points", xytext=(5, 4), fontsize=8)
        ax.set_xlabel(cost_key)
        ax.set_ylabel(metric_key)
        ax.set_title(f"Efficiency Tradeoff ({metric_key} vs {cost_key})")
        ax.grid(True, linestyle=":", alpha=0.5)
        fig.tight_layout()
        for ext in ("png", "pdf"):
            fig.savefig(fig_dir / f"pareto.{ext}")
        plt.close(fig)
        manifest["figures"]["pareto"] = {
            "files": ["figures/pareto.png", "figures/pareto.pdf"],
            "cost_key": cost_key,
            "experiments": cn,
            "values": cy,
        }

    atomic_write_json(fig_dir / "manifest.json", manifest)
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plot trajectory, ablation, and Pareto figures from logs.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    out_dir = (args.out_dir if args.out_dir.is_absolute() else (root / args.out_dir)) if args.out_dir else None
    try:
        manifest = generate_figures(root, out_dir=out_dir)
    except Exception as exc:
        print(f"plot_results error: {exc}", file=sys.stderr)
        return 1

    print(f"plot_results: generated {len(manifest['figures'])} chart set(s): {', '.join(manifest['figures'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
