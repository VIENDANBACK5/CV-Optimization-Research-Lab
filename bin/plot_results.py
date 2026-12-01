#!/usr/bin/env python3
"""Generate publication-ready figures & 6-section diagram prompts from verified logs.

Adopts Orchestra-Research academic-plotting styling (Ocean Dusk / Okabe-Ito
colorblind-safe palette, serif typography, clean spines, vector PDF + 300 DPI PNG)
and records paper/figures/manifest.json so every chart is data-grounded.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

from _common import atomic_write_json, atomic_write_text, find_repo_root, read_jsonl, utc_now_iso
from state import load_state

# Ocean Dusk / Okabe-Ito publication palette from academic-plotting
OUR_COLOR = "#E76F51"       # burnt coral (stands out)
BASELINE_COLOR = "#607D8B"  # slate gray (recedes)
KEEP_COLOR = "#2A9D8F"      # teal
FAIL_COLOR = "#C62828"      # muted red
ACCENT_BLUE = "#264653"     # deep teal

STYLE_BLOCKS: dict[str, tuple[str, str]] = {
    "A": (
        "HAND-DRAWN SKETCH",
        "- Slightly irregular hand-drawn line quality on warm off-white (#FAFAF7) background\n"
        "- Soft watercolor washes: muted blue (#D6E4F0), wheat (#F5DEB3), sage (#D4E6D4)\n"
        "- Dark charcoal (#2C2C2C) 2-3px borders, curved hand-drawn open arrowheads",
    ),
    "B": (
        "MODERN MINIMAL",
        "- Ultra-clean geometric shapes with rounded corners (12px radius), subtle drop shadow\n"
        "- Desaturated section fills: slate (#E8EDF2), warm sand (#F5F0E8), mint (#E8F2EE)\n"
        "- Accents: Deep blue (#2563EB), Emerald (#059669), Coral (#E76F51); thin 1.5px gray arrows",
    ),
    "C": (
        "ILLUSTRATED TECHNICAL",
        "- Soft rounded rectangles with 4px left color strip and consistent 2px line-art icons\n"
        "- Pure white background with faint tinted grouping regions (#F8FAFC, #FFF8F0)\n"
        "- Curved bezier connections colored by source; thicker 3px main flows, dashed 1px auxiliary",
    ),
    "D": (
        "CLASSIC ACCENT BAR",
        "- Horizontal section bands with pale gray (#F7F7F5) fill and 8px left accent bars\n"
        "- White content boxes with thin #DDD borders; palette #4A90D9, #5BA58B, #D4A252, #7B8794\n"
        "- Clean flat academic typography (Helvetica/Arial), grayscale-safe contrast",
    ),
}


def _latest_passing_by_exp(traj: list[dict[str, Any]]) -> list[dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for rec in traj:
        if rec.get("returncode") == 0 and isinstance(rec.get("metric_value"), (int, float)):
            name = str(rec.get("experiment") or "")
            if name:
                latest[name] = rec
    return list(latest.values())


def _apply_academic_rcparams(plt: Any) -> None:
    plt.rcParams.update({
        "font.family": "serif",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "font.size": 10,
        "axes.titlesize": 11,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "legend.fontsize": 8.5,
        "legend.frameon": False,
        "figure.dpi": 300,
        "savefig.dpi": 300,
        "savefig.bbox": "tight",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": True,
        "grid.alpha": 0.18,
        "grid.linestyle": "-",
        "lines.linewidth": 1.8,
        "lines.markersize": 5.5,
    })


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

    _apply_academic_rcparams(plt)
    traj = read_jsonl(root / "experiments" / "trajectory.jsonl")
    valid_runs = [r for r in traj if isinstance(r.get("metric_value"), (int, float))]
    if not valid_runs:
        raise ValueError("No numeric experiment runs found in experiments/trajectory.jsonl.")

    state = load_state(root)
    fig_dir = out_dir or (root / "paper" / "figures")
    fig_dir.mkdir(parents=True, exist_ok=True)

    metric_key = str(state.get("target_metric") or valid_runs[0].get("metric_key") or "metric")
    baseline_val = state.get("baseline_value")
    best_exp = state.get("best_experiment")
    manifest: dict[str, Any] = {
        "generated_at": utc_now_iso(),
        "style": "academic-plotting:OceanDusk",
        "metric_key": metric_key,
        "figures": {},
    }

    # 1. Optimization trajectory chart
    xs = list(range(1, len(valid_runs) + 1))
    ys = [float(r["metric_value"]) for r in valid_runs]
    yerrs = [float(r["metric_std"]) if isinstance(r.get("metric_std"), (int, float)) else 0.0 for r in valid_runs]
    colors = [
        OUR_COLOR if r.get("experiment") == best_exp else (KEEP_COLOR if r.get("decision") == "KEEP" else FAIL_COLOR)
        for r in valid_runs
    ]
    labels = [str(r.get("experiment") or i) for i, r in zip(xs, valid_runs)]

    fig, ax = plt.subplots(figsize=(5.5, 3.3), dpi=300)
    ax.plot(xs, ys, color=ACCENT_BLUE, linewidth=1.4, zorder=1)
    for x, y, ye, c, lbl in zip(xs, ys, yerrs, colors, labels):
        ax.errorbar(x, y, yerr=ye if ye > 0 else None, fmt="o", color=c, capsize=3, zorder=2)
        ax.annotate(lbl, (x, y), textcoords="offset points", xytext=(0, 6), ha="center", fontsize=7.5, color="#333333")
    if isinstance(baseline_val, (int, float)):
        ax.axhline(float(baseline_val), linestyle="--", color=BASELINE_COLOR, linewidth=1.1, label=f"Baseline ({baseline_val})")
        ax.legend(loc="best")
    ax.set_xlabel("Iteration")
    ax.set_ylabel(metric_key)
    ax.set_title("Optimization Trajectory")
    fig.tight_layout()
    for ext in ("png", "pdf"):
        fig.savefig(fig_dir / f"trajectory.{ext}")
    plt.close(fig)
    manifest["figures"]["trajectory"] = {
        "files": ["figures/trajectory.png", "figures/trajectory.pdf"],
        "experiments": labels,
        "values": ys,
    }

    # 2. Ablation / Comparison bar chart (highlight best/proposed method in burnt coral)
    passing = _latest_passing_by_exp(traj)
    if passing:
        p_names = [str(r["experiment"]) for r in passing]
        p_vals = [float(r["metric_value"]) for r in passing]
        p_stds = [float(r["metric_std"]) if isinstance(r.get("metric_std"), (int, float)) else 0.0 for r in passing]
        bar_colors = [
            OUR_COLOR if n == best_exp else (BASELINE_COLOR if n == "baseline" else KEEP_COLOR)
            for n in p_names
        ]

        fig, ax = plt.subplots(figsize=(5.5, 3.3), dpi=300)
        bars = ax.bar(
            range(len(p_names)),
            p_vals,
            yerr=p_stds if any(s > 0 for s in p_stds) else None,
            capsize=4,
            color=bar_colors,
            edgecolor="white",
            linewidth=0.6,
        )
        ax.set_xticks(range(len(p_names)))
        ax.set_xticklabels(p_names, rotation=20, ha="right", fontsize=8.5)
        ax.set_ylabel(metric_key)
        ax.set_title("Baseline vs Variants (Ablation)")
        for rect, val in zip(bars, p_vals):
            ax.annotate(
                f"{val:.2f}",
                (rect.get_x() + rect.get_width() / 2, rect.get_height()),
                textcoords="offset points",
                xytext=(0, 4),
                ha="center",
                fontsize=7.5,
                color="#333333",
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
        cc = [OUR_COLOR if n == best_exp else (BASELINE_COLOR if n == "baseline" else KEEP_COLOR) for n in cn]
        fig, ax = plt.subplots(figsize=(5.5, 3.3), dpi=300)
        ax.scatter(cx, cy, c=cc, s=65, edgecolors="white", linewidth=0.8, zorder=3)
        for x, y, lbl in zip(cx, cy, cn):
            ax.annotate(lbl, (x, y), textcoords="offset points", xytext=(5, 4), fontsize=8, color="#333333")
        ax.set_xlabel(cost_key)
        ax.set_ylabel(metric_key)
        ax.set_title(f"Efficiency Tradeoff ({metric_key} vs {cost_key})")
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


def build_diagram_prompt(
    root: Path,
    source_file: Path,
    *,
    style: str = "B",
    venue: str = "CVPR/NeurIPS",
) -> Path:
    """Build a 6-section architecture diagram prompt (academic-plotting Workflow 1) from proposal.md."""
    if not source_file.is_file():
        raise FileNotFoundError(f"Diagram source markdown not found: {source_file}")
    raw = source_file.read_text(encoding="utf-8", errors="replace")
    style_name, style_block = STYLE_BLOCKS.get(style.upper(), STYLE_BLOCKS["B"])

    # Extract key headings / bullet labels to seed the LAYOUT section
    bullets = [
        re.sub(r"\s+", " ", line.strip("-*# ").strip())
        for line in raw.splitlines()
        if line.strip().startswith(("-", "*", "##")) and len(line.strip()) > 6
    ][:12]
    layout_items = "\n".join(f"   - Component/Step: {b[:140]}" for b in bullets) or "   - Input -> Proposed Module -> Loss/Optimizer -> Output"

    prompt_md = (
        f"# Figure 1 Architecture Diagram Prompt (`academic-plotting` 6-Section Format)\n\n"
        f"1. **FRAMING:**\n"
        f"   Create a {style_name}-style technical architecture diagram for a {venue} Computer Vision & Optimization paper.\n"
        f"   The diagram should clearly communicate tensor flow, loss supervision, and the core novelty at a glance.\n\n"
        f"2. **VISUAL STYLE ({style_name}):**\n"
        f"{style_block}\n\n"
        f"3. **COLOR PALETTE (Ocean Dusk — Colorblind-Safe):**\n"
        f"   - Primary / Deep Teal: `#264653` | Teal: `#2A9D8F` | Gold: `#E9C46A` | Proposed Highlight Coral: `#E76F51` | Neutral Slate: `#607D8B`\n\n"
        f"4. **LAYOUT (Left-to-Right Pipeline extracted from `{source_file.name}`):**\n"
        f"{layout_items}\n\n"
        f"5. **CONNECTIONS:**\n"
        f"   - Solid arrows (`#264653`) for forward tensor data flow with shape annotations.\n"
        f"   - Highlighted coral arrows (`#E76F51`) for the newly proposed module / loss gradient signal.\n"
        f"   - Dashed gray arrows for auxiliary / regularization or stop-gradient paths.\n\n"
        f"6. **CONSTRAINTS:**\n"
        f"   - Spell every module & mathematical symbol EXACTLY as written in `method/proposal.md`.\n"
        f"   - High contrast, legible in grayscale print, zero overlapping labels, no decorative clipart.\n"
    )
    out = root / "paper" / "figures" / "diagram_prompt.md"
    atomic_write_text(out, prompt_md)
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Plot publication charts & generate diagram prompts from logs.")
    parser.add_argument("--root", type=Path, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--diagram-prompt", type=Path, default=None, help="Generate 6-section diagram prompt from markdown (e.g. method/proposal.md)")
    parser.add_argument("--style", choices=["A", "B", "C", "D"], default="B", help="academic-plotting diagram style")
    parser.add_argument("--venue", default="CVPR/NeurIPS")
    args = parser.parse_args(argv)

    root = (args.root or find_repo_root()).resolve()
    if args.diagram_prompt is not None:
        src = args.diagram_prompt if args.diagram_prompt.is_absolute() else (root / args.diagram_prompt)
        try:
            out = build_diagram_prompt(root, src, style=args.style, venue=args.venue)
        except Exception as exc:
            print(f"plot_results diagram error: {exc}", file=sys.stderr)
            return 1
        print(f"plot_results: wrote 6-section diagram prompt -> {out}")
        return 0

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
