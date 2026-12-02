---
name: cv-training-recipes
description: Chọn và điều chỉnh công thức PyTorch CV theo dữ liệu, optimizer, AMP và tài nguyên, giữ công bằng đối chứng và lịch sử tuning.
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

- Chọn công thức theo baseline nguồn, kích thước dữ liệu/batch, optimizer/scheduler và budget thực tế. Đổi một yếu tố khi cần suy luận tác động.
- Kiểm dtype/hardware; đo finite forward/backward và cost. OOM: ghi lại run lỗi, thử giảm batch/accumulation/resolution phù hợp với protocol; thay budget phải khai báo.
- Không dùng test chọn hyperparameter/seed/checkpoint. Ghi toàn bộ sweep và quy tắc chọn trước xác nhận; phân biệt khám phá và xác nhận.
- Fair-budget yêu cầu params_m/flops_g/epochs; không tự chứng minh cùng augmentation/optimizer/backbone. Lưu config để reviewer đối chiếu.
- Xác nhận winner bằng protocol và baseline cùng seed/dataset/split/eval, báo mean/std và giới hạn thống kê. Không loại seed xấu sau khi xem kết quả.
- Ghi bài học vào findings; add-fact chỉ supported khi có attestation đúng nguồn. Không biến kinh nghiệm một dataset thành quy luật phổ quát.
