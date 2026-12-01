---
name: cv-sanity-check
description: Checklist & helper Python (src/sanity.py) kiểm chứng nhanh cho mô hình Computer Vision & Optimization trước khi chạy train lâu (tránh đốt GPU và quota AI vào code lỗi).
---

# CV & Optimization Sanity Check

BẮT BUỘC chạy checklist này (mất < 1–2 phút trên CPU hoặc 1 GPU) trước mọi lần train dài hạn. Có thể import trực tiếp các hàm kiểm tra từ `src/sanity.py`:

1. **Deterministic Seed & Logging:**
   - Gọi `src.sanity.set_deterministic_seed(seed)` (cố định `random`, `numpy`, `torch`); log config + seed vào `experiments/<name>/metrics.json`.
2. **Tensor Shape, BBox & Forward Pass:**
   - Chạy 1 dummy/real mini-batch kiểm tra output shape, target shape; nếu là bài toán detection, gọi `src.sanity.check_bbox_coordinates(...)` kiểm tra `xyxy` vs `xywh`, chuẩn hóa `[0, 1]` hay pixel `[0, W]`.
3. **Gradient & Numerical Stability Check:**
   - Gọi `src.sanity.check_forward_and_gradients(model, inputs, targets, loss_fn, use_amp=...)`:
     - Kiểm tra loss hữu hạn (`NaN`/`Inf`).
     - Kiểm tra mọi tham số có `requires_grad=True` thuộc module mới đề xuất đều nhận `param.grad is not None` và không chứa `NaN`/`Inf` (cảnh báo `zero_grad_params` nếu nhánh bị tách graph).
     - Thử cả **AMP / FP16** (`use_amp=True` trên CUDA) xem loss/softmax/log có tràn số không.
4. **1-Batch Overfit Test (Bắt buộc):**
   - Gọi `src.sanity.check_one_batch_overfit(model, inputs, targets, loss_fn, optimizer, steps=50)`:
     - Tắt augmentation ngẫu nhiên/dropout, train 30–100 iterations trên 1–2 batch thật: loss PHẢI giảm mạnh (`min_drop_ratio >= 0.5`). Nếu không overfit nổi 1 batch → bug nằm ở loss/label/learning-rate, CẤM train full dataset!
5. **Compute Cost & Fairness Audit:**
   - Gọi `src.sanity.measure_model_cost(model, sample_input)` để đo `params_m`, `latency_ms` (và ghi `flops_g`, `epochs` vào `metrics.json`) phục vụ kiểm tra công bằng `--fair-budget` trong `bin/exp_runner.py`.
