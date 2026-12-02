---
name: cv-sanity-check
description: "Kiểm nhanh mô hình CV trước train dài: shape, loss, gradient, split isolation và numerical stability theo dtype thực tế; không dùng thay benchmark khoa học."
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

- Xác nhận dataset/split không trùng ID/nội dung/group, preprocessing/normalization fit trên train; không dùng test để tune.
- Dùng src/sanity.py cho shape/loss/gradient và toy overfit khi phù hợp; kiểm thêm đúng dtype/hardware mục tiêu. Helper không bao phủ mọi mô hình hoặc FLOPs.
- Kiểm tensor/bbox rỗng hoặc degenerate, division/log, finite loss và gradient. Không coi epsilon cố định là bảo đảm FP16/BF16 an toàn.
- Phân biệt tham số chủ ý không có gradient với lỗi graph; ghi allowlist/lý do. Kiểm một batch có thể học, rồi thử backward AMP bằng dtype thực tế.
- Khóa eval/config/split cần bất biến; chạy train dài qua exp_runner với baseline và đủ cost metrics. Ghi check chưa chạy/không hỗ trợ thành BLOCKED hoặc limitation, không ghi pass.
- Sanity pass không chứng minh method tốt hoặc không leakage; reviewer vẫn cần đọc pipeline.
