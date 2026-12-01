---
name: cv-sanity-check
description: Checklist & helper Python (src/sanity.py) kiểm chứng nhanh trước train lâu + kiểm toán chống data leakage, eval tampering và giấu run lỗi.
---

# CV & Optimization Sanity & Integrity Check

BẮT BUỘC chạy checklist này (< 1–2 phút trên CPU hoặc 1 GPU) trước mọi đợt huấn luyện dài. Dùng helper có sẵn trong `src/sanity.py`:

1. **Deterministic Seed & Logging:**
   - Gọi `src.sanity.set_deterministic_seed(seed)` (cố định `random`, `numpy`, `torch`); ghi đầy đủ config, seed, git commit vào `experiments/<name>/metrics.json`.
2. **Data Leakage & Eval Isolation Audit (Bắt buộc):**
   - Xác minh không trùng ID / đường dẫn / image hash giữa `train` và `val`/`test`.
   - Thống kê chuẩn hóa (mean/std, class weights, PCA/codebook) chỉ được fit trên `train`.
   - Khóa code đánh giá + metric + test split bằng `python bin/eval_guard.py lock <eval_paths>`; **cấm tuyệt đối** dùng `test` set để tune hyperparameters hay sửa eval script sau khi khóa.
3. **Tensor Shape, BBox & Forward Pass:**
   - Chạy 1 mini-batch kiểm tra shape đầu ra/target; với bài toán detection gọi `src.sanity.check_bbox_coordinates(...)` bắt lỗi `xyxy` vs `xywh`, chuẩn hóa `[0, 1]` vs pixel `[0, W]`, hoặc box suy biến $w \le 0, h \le 0$.
4. **Gradient Flow & Numerical Stability (AMP Finite):**
   - Gọi `src.sanity.check_forward_and_gradients(model, inputs, targets, loss_fn, use_amp=...)`:
     - Loss hữu hạn (không `NaN`/`Inf`).
     - Mọi tham số `requires_grad=True` của module mới đề xuất đều nhận gradient thực sự (`zero_grad_params` phải rỗng).
     - Kiểm tra dưới chế độ `AMP / FP16 / BF16` không bị tràn số hay chia 0 (`eps >= 1e-6`).
5. **1-Batch Overfit Test (Karpathy Sanity Gate):**
   - Gọi `src.sanity.check_one_batch_overfit(model, inputs, targets, loss_fn, optimizer, steps=50)` (tắt dropout/random aug): loss PHẢI giảm mạnh (`min_drop_ratio >= 0.5`). Nếu fail → bug ở loss/label/LR, **cấm chạy full training**.
6. **Compute Fairness & Honest Trajectory:**
   - Gọi `src.sanity.measure_model_cost(model, sample_input)` log `params_m`, `latency_ms`, `flops_g`, `epochs` phục vụ `--fair-budget`.
   - Luôn chạy qua `bin/exp_runner.py`; mọi lần chạy `DISCARD`/`ERROR` phải giữ nguyên trong `experiments/trajectory.jsonl`.
