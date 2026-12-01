---
name: cv-training-recipes
description: Kinh nghiệm huấn luyện PyTorch cho CV & Optimization từ Orchestra ml-training-recipes và Karpathy autoresearch (Vision recipes, AdamW/Muon/SGD, BF16/AMP, EMA, OOM ladder, chống P-hacking).
---

# CV & Optimization Training Recipes

Rút gọn thực chiến từ **`ml-training-recipes`** (`SKILL.md`, `domain-specific.md`, `optimizers.md`, `experiment-loop.md`) — tra chi tiết theo chủ đề qua `python bin/skill_bridge.py route "<topic>"`.

## 1. PyTorch Performance & Precision Mặc định
- Trước khi import `torch`: `os.environ["PYTORCH_ALLOC_CONF"] = "expandable_segments:True"`.
- Bật `torch.set_float32_matmul_precision("high")` (TF32 trên Ampere+) và `torch.backends.cudnn.benchmark = True` nếu kích thước ảnh cố định.
- **Mixed Precision:** Ưu tiên `torch.amp.autocast("cuda", dtype=torch.bfloat16)` trên RTX 30xx/40xx/50xx/A100/H100 (không cần `GradScaler`); chỉ dùng `fp16` + `GradScaler` trên GPU cũ (V100/T4) và nhớ `eps >= 1e-6` trong `log`/chia.
- Dùng `model.zero_grad(set_to_none=True)` thay vì `zero_grad()`.
- Căn chỉnh chiều Tensor Core theo bội số của `8` (`bf16`) hoặc `64`.

## 2. Công Thức Vision & Optimization Chuẩn
| Tình huống | Optimizer & LR gợi ý | Augmentation / Regularization |
|---|---|---|
| **ViT / Transformer CV** | `AdamW(lr=1e-3, wd=0.05, betas=(0.9, 0.999))` + Cosine + 5 epoch warmup | `RandAugment` + `MixUp(0.2)` / `CutMix(1.0)` + `DropPath` tăng tuyến tính + `label_smoothing=0.1` |
| **ConvNeXt / Modern CNN** | `AdamW(lr=4e-3, wd=0.05)` + Cosine + layer-wise LR decay | `DropPath` + Progressive Resizing (160 → 224 → 288) |
| **ResNet kinh điển** | `SGD(lr=0.1, momentum=0.9, wd=1e-4)` + Cosine/Step | Standard crop + flip; cẩn thận `drop_last=True` với BatchNorm |
| **2D Matrix / Muon hybrid** | 2D weights: `Muon(lr=0.04, wd=0.2)`; embeddings/head/scalars: `AdamW(wd=0.0)` | Gradient clipping `1.0` (tùy chọn với Muon); `adamw eps=1e-10` cho `bf16` |
| **Diffusion / Generative** | `AdamW(lr=1e-4)`, no WD trên bias/norm | **EMA (`decay=0.9999`) với decay warmup** bắt buộc khi eval |

## 3. Karpathy 5-Step Debugging & NaN / OOM Ladder
1. **Karpathy Recipe:** (1) Inspect data/labels trực quan → (2) Chạy end-to-end bản nhỏ nhất → (3) **1-batch overfit** qua `src/sanity.py` → (4) Thêm regularization sau khi overfit thành công → (5) Tune hyperparams (ưu tiên: **LR** → Batch size → Weight decay → Warmup).
2. **Loss nổ / NaN:** Giảm LR 3–10× → `clip_grad_norm_(params, 1.0)` → kiểm tra `loss / grad_accum_steps` → clamp mẫu số / logit soft-capping → kiểm tra `inf/nan` input.
3. **Thứ tự xử lý OOM:** (1) Giảm micro-batch & tăng `grad_accum_steps` → (2) `expandable_segments:True` → (3) `set_to_none=True` → (4) `torch.utils.checkpoint.checkpoint` → (5) 8-bit optimizer (`bitsandbytes`).

## 4. Kỷ Luật Autoresearch Loop & Chống P-Hacking
- **One change at a time** & **Fixed compute budget** (cùng epochs/wall-clock + `--fair-budget` trong `bin/exp_runner.py`).
- **Simplicity Penalty:** Bỏ bớt thành phần mà metric giữ nguyên = **thắng** (giảm độ phức tạp).
- Phân biệt **CONFIRMATORY** (theo `proposal.md`) vs **EXPLORATORY** (phát hiện lúc thử); mọi lựa chọn hyperparameter thực hiện trên validation split (không chọn theo test set).
- Sau khi xử lý xong bug NaN/OOM hoặc tìm ra ngưỡng ổn định, ghi lại vào `findings.md` và `python bin/knowledge.py add-fact --claim "..." --source "experiments/trajectory.jsonl#<exp>" --kind experiment` để dự án sau không vấp lại.
