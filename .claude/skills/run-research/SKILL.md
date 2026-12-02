---
name: run-research
description: Điều phối nghiên cứu CV/Optimization theo pha, chọn backend và kiểm tra cổng bằng chứng của repo; dùng khi được giao vận hành pipeline.
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

1. Chạy `python bin/orchestrator.py status`; đọc findings và tra meta/knowledge đúng chủ đề. Xác định đang làm controller hay agent được dispatch.
2. Dùng `project.py` nếu cần đổi dự án; xác nhận root, metric, audit_mode và artifact trước chạy. Mọi CLI xem --help khi không chắc flag.
3. Controller chạy `orchestrator.py loop --backend auto` với checkpoints mặc định. Không bỏ checkpoint chỉ vì artifact có GO dạng text; đọc structured review còn hiệu lực.
4. Agent làm đúng vai trò pha, trả READY/BLOCKED; không tự advance/pivot. Thiếu công cụ/nguồn phải ghi rõ thay vì giả đã chạy.
5. Strict là điều kiện chốt kết quả; fast là thăm dò vẫn có D4 review, không miễn cổng khoa học cuối cùng.
6. Kết thúc cập nhật findings/log, status và report-html khi cần. Sửa harness không tự nâng pha nghiên cứu.
