# Research Findings & Synthesis (Long-Term Memory)

> **Quy tắc:** Đây là bộ nhớ liên phiên giúp Claude Code, Codex CLI và bạn đồng bộ sau mỗi lần reset quota 5h hoặc khi kéo repo từ Windows lên Ubuntu GPU server. Đọc file này đầu mỗi phiên làm việc.

## 1. Research Question & Scope
- **Seed Paper / Problem:** *(chưa điền)*
- **Target Metric & Tradeoff:** *(ví dụ: mAP50-95 ↑, Params / FLOPs / Latency ↓)*
- **Identified Research Gap:** *(chưa điền)*

## 2. Current Understanding (Cập nhật sau mỗi Outer Loop)
- *(Chưa có thực nghiệm)*

## 3. Patterns & Insights (Tại sao cái gì chạy được / không chạy được?)
- *(Ghi cơ chế vật lý/toán học phía sau kết quả, không chỉ chép log)*

## 4. Lessons & Constraints (NHỮNG ĐIỀU CẤM LẶP LẠI)
- *(Ví dụ: "Baseline chỉ tái lập được với batch_size=32, lr=1e-4"; "Loss X bị NaN khi fp16 nếu không clamp eps=1e-6")*
- Dashboard: mô phỏng chỉ sinh snapshot trong bộ nhớ; không phát sự kiện demo vào `.locks/live_events.jsonl` của dự án thật.
- Dashboard: pha hiện tại, sự tồn tại của tệp, KEEP một seed và kết quả đã kiểm chứng là các bằng chứng khác nhau. Không suy ra phần trăm hoàn thành hay xác minh nội dung từ số thứ tự pha.
- Telemetry: schema v2 lưu nguồn + phiên + instance; thẻ vai trò tổng hợp mọi instance nên một instance dừng không làm mất instance khác. Heartbeat 5 giây chỉ phát khi harness còn giữ tiến trình/context thật; sau 20 giây phải đánh dấu stale. Hook không có heartbeat chỉ là hoạt động gần đây (120 giây), không tự chứng minh tiến trình còn sống.
- Dashboard: so sánh mỗi run với baseline hợp lệ cùng metric trước run đó; hướng minimize phải đổi dấu cải thiện; baseline bằng 0 không tính phần trăm. Dùng cursor cố định khi phân trang để bản ghi mới không dịch chuyển trang đang đọc.
- Bằng chứng: log/metrics mỗi run mới lưu riêng dưới `experiments/<name>/runs/<run_id>/`. Trình xem chỉ đọc vùng bằng chứng trong dự án, chặn đường dẫn vượt root/tệp ẩn và sandbox HTML; không chèn nội dung tệp vào innerHTML.
- Prompt audit 02/12: `knowledge.py add-fact` hiện gắn verified theo hình thức chuỗi nguồn, chưa kiểm tồn tại/nội dung; `verify-claim` là tìm related work bằng từ khóa, không chứng minh claim hay tính mới. Không dùng INTERNAL_MATCH/fresh=true như bảo chứng nội dung đúng.
- Prompt audit: đã tái hiện critic D1–D6 đều 1 nhưng `VERDICT: GO` vẫn được nhận; agent tự `advance` trong run_loop có thể vượt checkpoint. Cần cổng code cưỡng chế và chỉ một chủ thể sở hữu chuyển pha. Chi tiết và hash code: `to_human/prompt_audit_vi.html`, `to_human/prompt_audit_results.json`.
- Khi tạo fixture dưới `.locks` trong lab, `find_lab_root` có thể đi lên lab thật. Phải tạo marker `bin/_common.py` trong fixture hoặc mock resolver trước khi kiểm tra kho shared; không đưa bản ghi giả vào kho thật.

## 5. Open Questions & Next Direction
- [ ] Hoàn thành Literature Review + Gap Analysis
- [ ] Thiết kế Method + Kiểm tra toán học (Critic Gate)
- [ ] Reproduce Baseline trên dữ liệu thật / toy sanity check
- [x] Dashboard: heartbeat, phiên/instance, kiểm tra CLI/hook, GPU/VRAM, so sánh đối chứng, lịch sử đầy đủ và trình xem bằng chứng; thu gọn bản đồ/dòng sự kiện và đưa việc bị chặn lên đầu.
- [ ] Kiểm tra trực quan desktop/mobile còn thiếu: browser access host không khả dụng và Computer Use không được cấp quyền Google Chrome trong phiên này.
- [x] Prompt/harness: đã đồng bộ 7 role + 7 skill với docs/research_contract.md, claim registry/attestation, cổng GO tính từ điểm và issues, quyền chuyển pha controller, xác nhận đúng best_run_id/protocol/hypothesis snapshot/baseline/seed/eval, cost metrics bắt buộc và nguồn từng ô bảng/hình. Run/review cũ thiếu schema phải xác nhận lại; không tự nâng bằng chứng lịch sử.
- [ ] PyTorch chưa có trong môi trường này: nhánh kiểm AMP/dtype mới chưa được kiểm với tensor thật; cần chạy test có torch trên máy GPU trước train dài. Chưa có compiler LaTeX để kiểm biên dịch PDF.

- Kiểm chứng sửa prompt/harness (2026-12-01T18:01:32+00:00): 48 Python đạt, 1 skip vì thiếu torch; 20 JS đạt. 7 skill valid; 7 role body parity (header mirror khác định dạng), 7 skill byte-identical. Model mặc định không được tự bịa từ metadata; dùng CV_LAB_MODEL_CLAUDE/CODEX khi cần explicit. Chi tiết và giới hạn tại to_human/prompt_contract_fix_vi.html.
