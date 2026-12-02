---
name: codex-handoff
description: Bàn giao công việc giữa Antigravity, Claude Code, Codex và Windows/Ubuntu, giữ đúng dự án, artifact, quyền điều phối và vấn đề còn mở.
---

Đọc [hợp đồng dùng chung](../../../docs/research_contract.md), chỉ phần liên quan nhiệm vụ.

- Ghi project root/slug, branch/worktree/commit, thay đổi chưa commit, stage, audit_mode, backend thực tế và vai trò bên nhận; không đoán model từ frontmatter.
- Bàn giao metric/direction, eval lock hash, best_run_id, baseline_run_id, protocol, seed và các evidence path. Đính kèm checks đã chạy với kết quả, không chỉ nói passed.
- Tóm tắt quyết định, giả thiết chưa xác nhận, blockers và bước tiếp theo. Giữ kết quả âm cùng phần còn dang dở.
- Bên nhận đọc state/findings và artifact gốc khi cần; digest/cache không thay nguồn. Khi sang GPU Ubuntu chạy env_doctor và kiểm đường dẫn/config.
- Không tự push/gửi tin/land nhánh chỉ để bàn giao; dùng phạm vi đã được giao. Agent nhận việc không tự đổi stage hoặc gate_decision.
