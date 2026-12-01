---
name: autoresearch-loop
description: Vòng lặp tự chủ 2 tầng (Karpathy Inner Loop + CORAL Reflect/Consolidate/Pivot), giữ trung thực kết quả âm, chống rò rỉ dữ liệu, báo cáo HTML và bộ nhớ liên phiên/liên dự án.
---

# Autoresearch Two-Loop & Continuity Protocol

Kết hợp **`karpathy/autoresearch`**, **`CORAL` (Reflect → Consolidate → Pivot)**, **`AutoResearchClaw`** và bộ điều phối cứng của repo (`orchestrator.py`, `git_lab.py`, `exp_runner.py`, `knowledge.py`, `meta_learn.py`).

## 1. Vòng Lặp 2 Tầng & Kỷ Luật Thực Nghiệm
- **Bootstrap:** Khóa metric + khóa eval bất biến (`python bin/eval_guard.py lock <eval_paths>`) + tái lập `baseline`. CẤM sửa eval script hay peek test set sau khi đã khóa.
- **Inner Loop (tối đa 3–5 runs/đợt — One Change at a Time):**
  1. Dán nhãn rõ giả thuyết **CONFIRMATORY** (từ `proposal.md`) hoặc **EXPLORATORY**; kiểm chứng ý tưởng lạ qua `knowledge.py verify-claim`.
  2. Tách worktree nếu thử song song: `python bin/git_lab.py spawn <exp> --parent baseline`.
  3. Commit protocol & code **TRƯỚC** khi chạy.
  4. Chạy qua `python bin/exp_runner.py --name <exp> --require-baseline --fair-budget --hypothesis "<H>" --metric-key <key> -- <cmd>` (dùng `--auto-rollback` nếu muốn tự revert code khi `DISCARD`).
  5. **Simplicity Penalty:** Nếu code phình phức tạp mà gain không đáng kể ngoài nhiễu → chọn `DISCARD`.
  6. **CORAL Reflect (sau MỖI run):** ghi ngay *nguyên nhân thật* vào `findings.md` (kể cả `DISCARD`/`NaN`/OOM — cấm xóa run lỗi để làm đẹp `trajectory.jsonl`). Thắng → `git_lab.py land <exp>` + chạy đủ `--seeds 0,1,2` (báo `mean ± std`); thua → `git_lab.py prune <exp>`.
- **Outer Loop (`CORAL Consolidate / Pivot` sau mỗi 3–5 runs hoặc khi kẹt):**
  - Chạy `python bin/orchestrator.py outer-eval --apply-pivot`:
    - `DEEPEN` | `BROADEN` | `PIVOT` (khi chạm ngưỡng `stagnant_iters` hoặc 3 lỗi liên tiếp) | `CONCLUDE` (khi vượt baseline + đã verify multi-seed).
  - *Consolidate:* Chắt lọc quy luật đã kiểm chứng vào `findings.md` và `python bin/knowledge.py add-fact --claim "..." --source "experiments/trajectory.jsonl#<exp>" --kind experiment`.

## 2. Chống Mất Trí Nhớ (Anti-Amnesia) & Báo Cáo Cho Người Dùng
- **Trước khi kết thúc phiên / compaction:** cập nhật `findings.md`, `research_log.md`, kiểm tra `python bin/orchestrator.py status`, và chạy:
  `python bin/orchestrator.py report-html` (xuất báo cáo sạch tại `to_human/progress_report.html`).
- **Claude Code `/loop`:**
  ```text
  /loop 20m Chạy `python bin/orchestrator.py status`, đọc `findings.md` và `knowledge.py lookup`. Tiếp tục bước kế tiếp của `autoresearch-loop`, dùng `bin/exp_runner.py`, cập nhật `findings.md` (cả run thua) và chạy `report-html` khi có mốc mới.
  ```
- **Cuối dự án:** `python bin/meta_learn.py extract` (gắn provenance tags `user` / `ai-executed` / `ai-suggested`) vào `meta/playbooks.jsonl` dùng chung mọi dự án.
