---
name: codex-handoff
description: Tạo bản tóm tắt bàn giao công việc giữa Claude Code (Claude Pro) và Codex CLI (ChatGPT Plus) hoặc giữa máy Windows và server Ubuntu SSH qua Git.
---

# Cross-Agent & Cross-Machine Handoff

Dùng skill này khi:
- Claude Pro sắp hết quota 5h và bạn muốn chuyển sang **Codex CLI** làm tiếp (hoặc ngược lại).
- Bạn vừa xong bước thiết kế/code trên **Windows** và muốn kéo sang **Ubuntu GPU SSH** chạy thực nghiệm.

## Bước 1 — Chốt trạng thái trên ổ đĩa
1. Cập nhật `findings.md` (những gì vừa khám phá + lỗi cần tránh).
2. Cập nhật `research_log.md` với mốc vừa xong.
3. Đảm bảo skill & role đồng bộ sang Codex: `python bin/sync_agents.py`.
4. Chạy `python bin/state.py set notes="handoff: <việc tiếp theo cần làm>"` và xuất prompt chuẩn từ orchestrator: `python bin/orchestrator.py loop --backend prompt`.
5. Kiểm tra Git: `git status` (đảm bảo không lọt checkpoint/dataset nặng nhờ `.gitignore`).

## Bước 2 — In ra Prompt Bàn Giao ngắn gọn cho Agent bên kia
Xuất ra cho người dùng đoạn prompt copy-paste ngắn để dán thẳng vào `codex` (hoặc `claude` trên Ubuntu SSH):

```text
Đọc `AGENTS.md` (hoặc `CLAUDE.md`), `research_state.json`, `findings.md` và playbook vai trò trong `.agents/roles/<role>.md`.
Chạy `python bin/orchestrator.py status` để xem cổng hiện tại (stage `<stage>`, baseline_reproduced=`<true/false>`, best=`<best_experiment>:<best_value>`).
Nhiệm vụ của bạn trong phiên này:
1. Đọc `<đường dẫn file vừa tạo>`.
2. Thực hiện `<việc cụ thể tiếp theo: phản biện toán / chạy exp_runner / sửa bug>`.
3. Ghi kết quả vào `<đường dẫn output>`, cập nhật `findings.md`, và chạy `python bin/orchestrator.py advance` (hoặc `python bin/state.py set ...`).
```
