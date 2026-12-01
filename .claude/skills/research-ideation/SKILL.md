---
name: research-ideation
description: Khung tư duy tìm Research Gap và thiết kế Method đột phá cho CV & Optimization, kết hợp Orchestra brainstorming-research-ideas (10 lenses) + creative-thinking-for-research (8 cognitive frameworks).
---

# Research Ideation & Creative Framing (CV & Optimization)

Tổng hợp thực chiến từ **`brainstorming-research-ideas`** và **`creative-thinking-for-research`** (nếu có bản đầy đủ trên máy, đọc thêm qua `python bin/skill_bridge.py show brainstorming-research-ideas`).

## Pha 1 — Diverge (Mở rộng không gian ý tưởng)
Chọn 2–3 lăng kính phù hợp để sinh 5–10 ứng viên trước khi lọc:
1. **Constraint Manipulation (Hard / Soft / Hidden):** Liệt kê mọi giả thiết của paper gốc (vd: bbox không suy biến, batch lớn cho BN, dữ liệu cân bằng, loss lồi/trơn, độ phân giải cố định). Phủ định các ràng buộc **Soft/Hidden** (*TRIZ Negation*): *"Nếu bỏ giả thiết này, hệ thống sụp đổ ở đâu và xử lý thế nào?"*
2. **Tension & Janusian Synthesis:** Chọn cặp trade-off cốt lõi (`Accuracy ↔ FLOPs/Latency`, `Clean ↔ OOD`, `Convergence Speed ↔ Stability`). Thay vì chọn 1 bên, hỏi: *"Khi nào sự đánh đổi này chỉ là hệ quả của biểu diễn hiện tại (Problem Reformulation)?"*
3. **What Changed? (Adjacent Possible):** Điều gì mới xuất hiện trong 1–3 năm qua (BF16/FlashAttention, ViT/SAM/CLIP backbone, Muon optimizer) khiến hướng từng thất bại trước đây nay khả thi?
4. **Bisociation & Structure-Mapping Analogy:** Mô tả bài toán thuần cơ chế toán học (bỏ thuật ngữ CV), mượn cơ chế từ Control Theory, Physics (energy/diffusion), Signal Processing hoặc Optimization.
5. **Composition / Decomposition:** Tách riêng thành phần thực sự gây bottleneck trong pipeline thay vì chồng thêm module.

## Pha 2 — Converge (Bộ lọc loại ý tưởng yếu)
Mỗi ứng viên bắt buộc qua 4 cổng lọc:
- **Explain-It Test (2 câu):**
  - *Problem:* "[Miền CV] gặp khó ở [vấn đề] vì [hậu quả]."
  - *Insight:* "Chúng tôi giải quyết bằng [cơ chế X], hoạt động vì [lý do Y]."
- **Problem-First Check:** Ai thực sự cần? Có giải quyết đúng gap hay chỉ là "cây búa đi tìm đinh"?
- **Simplicity Test:** Nếu đơn giản hóa về 1 thay đổi cốt lõi, độ tăng còn đáng kể không? Tránh "complexity worship" (nhiều tham số nhạy, ghép trick rời rạc).
- **Kill Criterion (Falsifiability):** Nêu rõ ngưỡng hoặc phép thử sẽ bác bỏ giả thuyết ngay trong pilot.

## Pha 3 — Refine (Chốt cho `gap_analysis.md` / `proposal.md`)
Ghi top 2–3 Gap (`G1, G2...`) kèm **Two-Sentence Pitch**, **Falsification Criteria**, và danh sách **Confirmatory Ablations** trước khi chuyển `method-theorist` hoặc `critic-gate`.
