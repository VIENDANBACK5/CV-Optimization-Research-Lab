---
name: codex-handoff
description: Tạo bản bàn giao không mất ngữ cảnh giữa 3 não (Antigravity ↔ Claude Code ↔ Codex CLI) hoặc giữa máy Windows và server Ubuntu SSH qua Git.
---

# Cross-Agent & Cross-Machine Handoff (Tri-Brain)

Dùng skill này khi chuyển lượt giữa **Antigravity** (web sâu/PDF/baseline/VLM soi hình), **Claude Code** (thiết kế/code cốt lõi) và **Codex CLI** (phản biện toán `D1–D6`/audit), hoặc kéo từ Windows lên Ubuntu GPU SSH.

## Bước 1 — Chốt Bộ Nhớ & Bằng Chứng Trên Đĩa (Bắt buộc)
1. Kiểm tra đang đúng dự án: `python bin/project.py current` (và `git status` để không commit checkpoint/dataset/PDF cache).
2. Cập nhật `findings.md` (tóm tắt kết quả vừa đạt, **cả hướng thất bại / dead-end** và lý do cụ thể) và `research_log.md`.
3. Nếu vừa đọc paper hoặc phát hiện quy luật đã kiểm chứng, lưu vào kho dùng chung để bên nhận không đọc lại tốn token:
   - `python bin/knowledge.py ingest-pdf ...` / `python bin/knowledge.py add-fact --claim "..." --source "..."`
4. Nếu viết file tài liệu (`survey.md`, `gap_analysis.md`, `proposal.md`), kiểm tra nguồn trước: `python bin/knowledge.py check-doc <file>`.
5. Đồng bộ skill & role mới nhất sang `.agents/`: `python bin/sync_agents.py`.
6. Chốt trạng thái & xuất prompt bàn giao từ state machine:
   `python bin/state.py set notes="handoff: <việc tiếp theo cần làm>"`
   `python bin/orchestrator.py loop --backend prompt`

## Bước 2 — Xuất Prompt Bàn Giao Gọn Cho Agent Kế Tiếp
Gửi cho người dùng đoạn prompt dưới đây để dán sang `antigravity`, `claude`, hoặc `codex` (chú ý giữ đúng chế độ `--audit fast|strict` và không yêu cầu agent đọc lại PDF thô đã có `digest.md`):

```text
Đọc `AGENTS.md` (hoặc `CLAUDE.md`), kiểm tra `python bin/project.py current` và `python bin/orchestrator.py status`.
Đọc `findings.md` và tra kho dùng chung `python bin/knowledge.py lookup "<topic>"` + `python bin/meta_learn.py query "<topic>"` trước khi làm mới.
Tài liệu nền đã kiểm chứng sẵn ở: `<liệt kê paths file digest/survey/proposal/logs vừa chốt>`.
Nhiệm vụ phiên này (<brain: antigravity|claude|codex>, <role>):
1. Thực hiện đúng bước `<việc cụ thể: tra mạng/check claim / thiết kế method / phản biện D1-D6 / chạy exp_runner>`.
2. Không tự bịa số liệu hay BibTeX; giữ trung thực cả kết quả âm vào `findings.md` và gắn nguồn `[SOURCE: ...]` cho mọi claim mới.
3. Khi xong: chạy `python bin/orchestrator.py status` (và `advance` nếu đủ cổng).
```
