---
name: autoresearch-loop
description: Vòng lặp tự chủ 2 tầng (Inner/Outer Loop), báo cáo tiến độ HTML (to_human/), quản lý bộ nhớ liên phiên findings.md & ARA provenance, tương thích Claude Code /loop và Codex CLI.
---

# Autoresearch Two-Loop & Continuity Protocol

Kết hợp **`0-autoresearch-skill`** + **`ara-research-manager`** với bộ điều phối cứng của repo (`bin/orchestrator.py`, `bin/git_lab.py`, `bin/exp_runner.py`, `bin/meta_learn.py`).

## 1. Vòng lặp 2 tầng (Two-Loop Engine)
- **Bootstrap:** Khóa metric mục tiêu (`target_metric`, `direction`) + khóa file eval (`python bin/eval_guard.py lock <eval_paths>`) + tái lập `baseline`.
- **Inner Loop (tối đa 3–5 vòng/đợt):**
  1. Chọn giả thuyết ưu tiên cao nhất (nhãn **CONFIRMATORY** hoặc **EXPLORATORY**).
  2. Cô lập nhánh bằng worktree nếu thử song song: `python bin/git_lab.py spawn <exp> --parent baseline`.
  3. Commit protocol (`method/proposal.md`) TRƯỚC khi chạy kết quả.
  4. Chạy qua `bin/exp_runner.py --require-baseline --fair-budget --auto-rollback ...`.
  5. Thắng → `git_lab.py land <exp>` + chạy `--seeds 0,1,2`; Thua → ghi nguyên nhân & `git_lab.py prune <exp>`.
- **Outer Loop (sau mỗi 3–5 thí nghiệm hoặc khi kẹt):**
  - Chạy `python bin/orchestrator.py outer-eval --apply-pivot`:
    - `DEEPEN` (đang cải thiện → đào sâu hoặc chạy multi-seed)
    - `BROADEN` (đi ngang sớm → mở nhánh song song khác)
    - `PIVOT` (đụng trần `stagnant_iters` hoặc 3 lỗi liên tiếp → quay về `method` / `literature`)
    - `CONCLUDE` (đã vượt baseline & xác minh multi-seed → viết paper)
  - Cập nhật `findings.md` (*Quality test:* người khác đọc `findings.md` phải viết được Abstract từ đó, không chỉ copy log thô).

## 2. Báo cáo Tiến độ cho Người dùng (`to_human/`)
Sinh trang HTML tổng hợp trực quan (kèm số liệu, bảng thử nghiệm, `findings.md`, biểu đồ `paper/figures/`):
```bash
python bin/orchestrator.py report-html
```

## 3. Liên tục hóa Phiên Chạy (Claude Code `/loop` & Codex CLI)
- **Claude Code (khi muốn chạy liên hoàn hoặc giám sát server):**
  ```text
  /loop 20m Chạy `python bin/orchestrator.py status`, đọc `findings.md`. Tiếp tục bước kế tiếp của `autoresearch-loop`, dùng `bin/exp_runner.py`, cập nhật `findings.md` và `python bin/orchestrator.py report-html` khi có mốc mới.
  ```
- **Codex CLI / Đổi máy:** Dùng `/codex-handoff` và `python bin/orchestrator.py loop --backend prompt` để bàn giao không mất ngữ cảnh.

## 4. Epilogue & Provenance (`ara-research-manager` + `meta_learn.py`)
Sau khi xong một mốc lớn hoặc kết thúc dự án, chạy `python bin/meta_learn.py extract` để trích xuất bài học (gắn thẻ nguồn `user` / `ai-executed` / `ai-suggested`) vào `meta/playbooks.jsonl` và tạo skill phòng ngừa cho các dự án sau.
