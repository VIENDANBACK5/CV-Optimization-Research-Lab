---
name: paper-writing-and-plotting
description: Viết paper và vẽ hình khoa học từ run thật, truy nguồn từng ô bảng, kiểm hình render và tách kết quả khám phá/xác nhận.
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

1. Xác định claim được bằng chứng hỗ trợ và giới hạn dataset/split/budget. Tách prior facts, hypothesis, observation/result, confirmatory/exploratory; báo kết quả âm.
2. Viết LaTeX rõ ràng, không bịa trích dẫn/số liệu. Dùng claims registry cho assertion, kiểm bib thật và Limitations.
3. Vẽ từ archive đúng run_id; ghi nguồn, metric, aggregation, units và error bars. Không kéo giãn trục/cắt dữ liệu để phóng đại gain.
4. Bảng tabular dùng labrow và table_sources.json theo schema chung; mean/std là hai số có nguồn, cả hàng có cite phải kiểm.
5. Render và xem từng hình. Emit-vlm-prompt chỉ xuất prompt; cần reviewer thực sự kiểm rồi lưu figure_review.json với hash hiện tại.
6. Chạy paper_audit strict; review paper bằng orchestrator debate và chạy lại audit sau mọi sửa đầu vào. Compilation khi có compiler; thiếu compiler ghi rõ, không gọi là đã kiểm PDF.
7. Chỉ báo sẵn sàng khi checks thật pass; agent trả artifact cho controller, không tự GO/advance.
