"""Runnable Computer Vision & Optimization sanity-check helpers (/cv-sanity-check).

Implements deterministic seeding, forward/gradient flow checks, AMP finite checks,
1-batch overfit verification, and parameter/latency profiling.
"""

from __future__ import annotations

import math
import random
import time
from typing import Any, Callable


def set_deterministic_seed(seed: int = 42) -> None:
    """Fix Python, NumPy, and PyTorch (if installed) random seeds."""
    random.seed(seed)
    try:
        import numpy as np  # type: ignore
        np.random.seed(seed)
    except ImportError:
        pass
    try:
        import torch  # type: ignore
        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


def check_bbox_coordinates(boxes: Any, *, fmt: str = "xyxy", normalized: bool = False, width: float = 1.0, height: float = 1.0) -> list[str]:
    """Validate bounding boxes for NaN, negative dims, or coordinate range mismatches."""
    issues: list[str] = []
    for idx, b in enumerate(boxes):
        if len(b) != 4:
            issues.append(f"box[{idx}] length != 4")
            continue
        vals = [float(x) for x in b]
        if any(not math.isfinite(x) for x in vals):
            issues.append(f"box[{idx}] has non-finite value: {vals}")
            continue
        x1, y1, x2, y2 = vals
        if fmt == "xyxy":
            if x2 <= x1 or y2 <= y1:
                issues.append(f"box[{idx}] degenerate xyxy: {vals}")
        elif fmt == "xywh":
            if x2 <= 0 or y2 <= 0:
                issues.append(f"box[{idx}] non-positive wh: {vals}")
        if normalized and any(v < -1e-5 or v > 1.0 + 1e-5 for v in vals):
            issues.append(f"box[{idx}] out of [0,1] normalized bounds: {vals}")
        if not normalized and fmt == "xyxy" and (x2 > width + 1e-3 or y2 > height + 1e-3):
            issues.append(f"box[{idx}] exceeds image size ({width}x{height}): {vals}")
    return issues


def check_forward_and_gradients(
    model: Any,
    inputs: Any,
    targets: Any,
    loss_fn: Callable[[Any, Any], Any],
    *,
    use_amp: bool = False,
    amp_dtype: Any = None,
    allow_missing_grad: tuple[str, ...] = (),
    require_nonzero_grad: bool = False,
) -> dict[str, Any]:
    """Verify forward finite loss, backward gradient flow to all trainable params, and optional AMP."""
    import torch  # type: ignore

    model.train()
    model.zero_grad(set_to_none=True)
    device = next(model.parameters()).device if any(True for _ in model.parameters()) else torch.device("cpu")

    if use_amp:
        actual_dtype = amp_dtype or (torch.float16 if device.type == 'cuda' else torch.bfloat16)
        if actual_dtype not in (torch.float16, torch.bfloat16):
            raise ValueError('AMP sanity supports float16 or bfloat16')
        if device.type == 'cpu' and actual_dtype != torch.bfloat16:
            raise ValueError('CPU AMP sanity requires bfloat16; do not silently skip AMP')
        with torch.autocast(device_type=device.type, dtype=actual_dtype):
            out = model(inputs)
            loss = loss_fn(out, targets)
    else:
        out = model(inputs)
        loss = loss_fn(out, targets)

    loss_val = float(loss.detach().item())
    if not math.isfinite(loss_val):
        raise ValueError(f"Non-finite forward loss: {loss_val}")

    loss.backward()
    zero_grad_params: list[str] = []
    missing_grad_params: list[str] = []
    nonfinite_grad_params: list[str] = []

    for name, p in model.named_parameters():
        if not p.requires_grad:
            continue
        if p.grad is None:
            missing_grad_params.append(name)
        elif not torch.isfinite(p.grad).all():
            nonfinite_grad_params.append(name)
        elif float(p.grad.abs().sum().item()) == 0.0:
            zero_grad_params.append(name)

    unexpected_missing = [name for name in missing_grad_params if name not in allow_missing_grad]
    if unexpected_missing or nonfinite_grad_params or (require_nonzero_grad and zero_grad_params):
        raise RuntimeError(
            f"Gradient check failed: missing={unexpected_missing}, nonfinite={nonfinite_grad_params}, zero={zero_grad_params}"
        )

    return {
        "loss": loss_val,
        "output_shape": tuple(out.shape) if hasattr(out, "shape") else None,
        "zero_grad_params": zero_grad_params,
        "allowed_missing_grad_params": [name for name in missing_grad_params if name in allow_missing_grad],
        "amp_enabled": use_amp,
        "amp_dtype": str(actual_dtype) if use_amp else None,
        "passed": not unexpected_missing and not nonfinite_grad_params,
    }


def check_one_batch_overfit(
    model: Any,
    inputs: Any,
    targets: Any,
    loss_fn: Callable[[Any, Any], Any],
    optimizer: Any,
    *,
    steps: int = 50,
    min_drop_ratio: float = 0.5,
) -> dict[str, Any]:
    """Train on 1 fixed batch and verify loss drops significantly (catches label/LR/graph bugs)."""
    model.train()
    initial_loss: float | None = None
    final_loss: float = 0.0
    for _ in range(steps):
        optimizer.zero_grad(set_to_none=True)
        out = model(inputs)
        loss = loss_fn(out, targets)
        val = float(loss.detach().item())
        if not math.isfinite(val):
            raise ValueError(f"NaN/Inf during 1-batch overfit: {val}")
        if initial_loss is None:
            initial_loss = val
        loss.backward()
        optimizer.step()
        final_loss = val

    assert initial_loss is not None
    drop_ratio = (initial_loss - final_loss) / max(abs(initial_loss), 1e-12)
    passed = drop_ratio >= min_drop_ratio
    if not passed:
        raise RuntimeError(
            f"1-batch overfit failed: initial={initial_loss:.4f} -> final={final_loss:.4f} (drop={drop_ratio:.2%})"
        )
    return {
        "initial_loss": initial_loss,
        "final_loss": final_loss,
        "drop_ratio": round(drop_ratio, 4),
        "passed": passed,
    }


def measure_model_cost(model: Any, sample_input: Any | None = None, *, runs: int = 10) -> dict[str, Any]:
    """Measure parameter count (M) and optional forward wall-clock latency (ms)."""
    total_params = sum(p.numel() for p in model.parameters())
    trainable_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    info: dict[str, Any] = {
        "params_m": round(total_params / 1e6, 4),
        "trainable_params_m": round(trainable_params / 1e6, 4),
    }
    if sample_input is not None:
        import torch  # type: ignore

        model.eval()
        with torch.no_grad():
            _ = model(sample_input)
            t0 = time.perf_counter()
            for _ in range(runs):
                _ = model(sample_input)
            elapsed_ms = ((time.perf_counter() - t0) / max(1, runs)) * 1000.0
        info["latency_ms"] = round(elapsed_ms, 3)
    return info
