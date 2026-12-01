---
name: research-ideation
description: Khung tư duy tìm Research Gap và thiết kế Method đột phá cho CV & Optimization (Brainstorming 10 lenses + Creative Thinking 8 frameworks + Prior-Art Grounding chống trùng lặp).
---

# Research Ideation & Evidence-Grounded Framing (CV & Optimization)

Kết hợp **`brainstorming-research-ideas`** + **`creative-thinking-for-research`** (`python bin/skill_bridge.py show brainstorming-research-ideas`) và cổng kiểm chứng **`bin/knowledge.py`** chống trùng ý tưởng / tự sinh ảo.

## Pha 0 — Anti-Duplication Check (Trước khi nghĩ mới)
- Chạy `python bin/knowledge.py lookup "<topic>"` và đọc `literature/survey.md` để nắm chính xác các baseline, trade-off và giới hạn đã xác minh từ paper gốc (gắn `[p.X]` / `[SOURCE: ...]`).

## Pha 1 — Diverge (Mở rộng không gian ý tưởng)
Chọn 2–3 lăng kính để sinh 5–10 ứng viên trước khi lọc:
1. **Constraint Manipulation (Hard / Soft / Hidden):** Liệt kê mọi giả thiết của paper gốc (bbox không suy biến, batch lớn cho BN, dữ liệu cân bằng, loss lồi/trơn, độ phân giải cố định). Phủ định các ràng buộc **Soft/Hidden** (*TRIZ Negation*): *"Nếu bỏ giả thiết này, hệ thống sụp đổ ở đâu?"*
2. **Tension & Janusian Synthesis:** Chọn cặp đánh đổi cốt lõi (`Accuracy ↔ FLOPs/Latency`, `Clean ↔ OOD`, `Convergence Speed ↔ Stability`). Hỏi: *"Khi nào sự đánh đổi này chỉ là hệ quả của biểu diễn toán học hiện tại?"*
3. **What Changed? (Adjacent Possible):** Hạ tầng/optimizer 1–3 năm gần đây (`BF16`, `FlashAttention`, `SAM/CLIP`, `Muon`) biến hướng nào từng bất khả thi thành khả thi?
4. **Bisociation & Structure-Mapping:** Rút bài toán về cơ chế toán thuần túy rồi ánh xạ từ Control Theory, Physics (energy/diffusion), Signal Processing hoặc Convex/Non-convex Optimization.
5. **Composition / Decomposition:** Tách đúng nút cổ chai trong pipeline thay vì xếp chồng module nặng.

## Pha 2 — Converge & Grounding Gate (Chống "Tái phát minh lại bánh xe")
Mỗi ứng viên bắt buộc vượt 5 cổng:
- **Explain-It Test (2 câu):** *Problem* (khó ở biên nào, hậu quả gì?) → *Insight* (giải bằng cơ chế X vì lý do toán Y?).
- **Prior-Art Online Check (`knowledge.py`):** Chạy `python bin/knowledge.py verify-claim "<tên cơ chế/gap>" --online` (và nhờ `antigravity-scout` tra Google/OpenReview) để đảm bảo ý tưởng `[SELF-GENERATED]` chưa bị trùng hoặc chưa có bài chứng minh cụt.
- **Problem-First Check:** Giải quyết đúng gap đo được hay chỉ là "cây búa đi tìm đinh"?
- **Simplicity Test (`karpathy/autoresearch`):** Rút gọn về 1 thay đổi cốt lõi, loại bỏ thành phần thừa (*complexity worship*).
- **Kill Criterion (`rigor-reviewer D2`):** Ngưỡng/điều kiện cụ thể, phi-tầm-thường sẽ bác bỏ giả thuyết ngay ở pilot.

## Pha 3 — Refine (Gắn Provenance vào `gap_analysis.md` / `proposal.md`)
- Mọi thành phần kế thừa gắn `[FROM-PAPER: <BibKey>]`; ý tưởng mới gắn `[SELF-GENERATED]` + link `.locks/claim_check_*.md` (hoặc thẻ `user` / `ai-suggested` / `user-revised` theo `provenance-tags`).
- Chạy `python bin/knowledge.py check-doc literature/gap_analysis.md` trước khi chuyển sang `method-theorist`.
