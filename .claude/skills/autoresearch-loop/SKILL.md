---
name: autoresearch-loop
description: Vận hành vòng khám phá và xác nhận thực nghiệm, ghi kết quả âm, phân biệt quan sát với giả thuyết nguyên nhân và giữ bộ nhớ phiên.
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

1. Chốt metric/direction, eval lock, baseline và một thay đổi có thể kiểm mỗi lượt. Khám phá mặc định exploratory.
2. Chạy bằng exp_runner với baseline/fair-budget; ghi đủ cost metrics và giữ archive mọi run. Dùng worktree khi có nhiều hướng đang chạy.
3. Sau mỗi lượt ghi quan sát, nguyên nhân khả dĩ và phép thử tiếp theo; không gọi một phỏng đoán là nguyên nhân thật. Ghi cả lỗi và đường cụt.
4. Winner khám phá phải xác nhận bằng protocol đã khai báo, baseline ghép cặp và nhiều seed. best_run_id xác định kết quả, không dùng cờ nhiều seed của run khác.
5. Xem `orchestrator.py outer-eval`. Agent đề xuất DEEPEN/BROADEN/PIVOT; controller mới áp dụng pivot/checkpoint. Hết budget không tự thành CONCLUDE.
6. Consolidate bài học có bằng chứng; add-fact mặc định unverified. Không land/prune/xóa artifact chỉ vì điểm kém. Ghi bộ nhớ trước compaction và kết thúc phiên.
