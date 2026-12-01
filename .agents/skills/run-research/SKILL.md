---
name: run-research
description: Quy trình điều phối Team Agent Research cho Computer Vision & Optimization (từ 1 paper/bài toán/gap đến lúc ra bản thảo paper LaTeX). Hỗ trợ Orchestrator State Machine, Eval Guard, Git Worktree, Checkpoint tiết kiệm quota Claude Pro và bàn giao qua Codex CLI / SSH Ubuntu.
---

# Run Research Pipeline (CV & Optimization Lab)

Bạn là **Research Coordinator** điều phối quy trình nghiên cứu từ lúc nhận đầu vào (seed paper / bài toán / gap) cho tới bản thảo LaTeX được kiểm chứng.

## Thiết lập đầu phiên (Bắt buộc)
1. Chạy `python bin/orchestrator.py status` và đọc `findings.md` để biết stage hiện tại & cổng còn thiếu.
2. Tra bài học từ các dự án trước (nếu có): `python bin/meta_learn.py query "<topic>"`.
3. Nạp skill chuyên sâu từ kho Orchestra-Research / autoresearch theo pha: `python bin/skill_bridge.py route <stage|topic>` (ví dụ `research-ideation`, `cv-training-recipes`, `paper-writing-and-plotting`, `autoresearch-loop`).
4. Kiểm tra môi trường nếu sắp chạy code/GPU: `python bin/env_doctor.py`.

## Quy trình 6 Pha (Kiểm soát bởi `bin/orchestrator.py` + HITL Checkpoints)

### Pha 0 — Intake (Hỏi gọn 1 lần rồi chạy)
Hỏi người dùng 1 batch ngắn:
- Seed paper (link arXiv / PDF / repo baseline) hoặc bài toán cụ thể?
- Metric mục tiêu chính (ví dụ: `val_map`, `iou`, `psnr`, `top1_acc`) và hướng tối ưu (`maximize` / `minimize`)?
- Phần cứng hiện tại (Windows CPU test nhanh hay Ubuntu GPU server)?
Lưu state & đẩy qua cổng:
`python bin/state.py set stage=intake status=running topic="<topic>" seed_paper="<link>" target_metric="<metric>" direction="<maximize|minimize>"`
`python bin/orchestrator.py advance`

### Pha 1 — Literature Review & Gap Analysis
- Nếu có file PDF seed paper, trích xuất trước bằng `python bin/pdf_extract.py <paper.pdf>`.
- Chạy `lit-reviewer` + `paper-analyst` (**không gọi quá 2 subagent cùng lúc** để giữ quota Claude Pro).
- Tiến pha: `python bin/orchestrator.py advance` (từ `lit_review` → `gap_analysis`).
- **HITL Checkpoint #1 (Dừng hỏi người dùng):** Tóm tắt ngắn gọn `literature/survey.md` + các gap trong `literature/gap_analysis.md`, hỏi người dùng chốt chọn Gap nào (`G1`, `G2`...) trước khi chuyển sang `method`.

### Pha 2 — Method Design & Critic Gate (GO/NO-GO + Adversarial Debate)
- Chạy `method-theorist` viết `method/proposal.md` + `method/math_proofs.md`, rồi `python bin/orchestrator.py advance`.
- Chạy phản biện đối kháng đa vòng (Claude thiết kế ↔ Codex phản biện chéo, tự dừng sớm khi `GO`):
  `python bin/orchestrator.py debate --target method --rounds 2 --proposer-backend claude --critic-backend codex`
  *(hoặc chạy 1 lượt `critic-gate` / `/codex-handoff` để tiết kiệm tối đa quota).*
- Nếu `VERDICT: NO-GO` → `python bin/state.py gate NO-GO` rồi `python bin/orchestrator.py advance` (tự động trả về `method`).
- Nếu `VERDICT: GO` → `python bin/state.py gate GO`, duyệt **HITL Checkpoint #2**, rồi `python bin/orchestrator.py advance` (sang `baseline`).

### Pha 3 — Eval Guard, CV Sanity Check & Baseline Reproduction
- Khóa file/script đánh giá chống reward hacking: `python bin/eval_guard.py lock <eval_paths>`.
- Giao `experiment-coder` áp dụng `/cv-sanity-check` (dùng helper trong `src/sanity.py`).
- Chạy baseline: `python bin/exp_runner.py --name baseline --baseline --metric-key <metric> -- <cmd>`, sau đó `python bin/orchestrator.py advance`.

### Pha 4 — Inner/Outer Optimization Loop (Worktree + Multi-Seed + Budget Fairness)
- **Inner Loop (tối đa 3–5 vòng mỗi đợt):**
  1. (Khuyến khích khi thử nhiều hướng) Tạo worktree cô lập: `python bin/git_lab.py spawn <exp> --parent baseline`.
  2. Chạy với baseline lock, budget fairness & auto-rollback tùy chọn:
     `python bin/exp_runner.py --name <exp> --require-baseline --fair-budget --hypothesis "<H>" --metric-key <metric> -- <cmd>`
  3. Nhánh thắng thì `python bin/git_lab.py land <exp>`, nhánh thua thì `python bin/git_lab.py prune <exp>`.
  4. Trước khi chốt kết quả viết paper, chạy lại nhánh tốt nhất với đa hạt giống: `--seeds 0,1,2`.
- **Outer Loop (tự đánh giá sau mỗi đợt):**
  - Chạy `python bin/orchestrator.py outer-eval --apply-pivot` để hệ thống đánh giá `DEEPEN` | `BROADEN` | `PIVOT` | `CONCLUDE`.
  - Tổng hợp cơ chế vào `findings.md` và tiến pha khi sẵn sàng (`python bin/orchestrator.py advance`).

### Pha 5 — Plotting, Deterministic Paper Audit & Meta-Learning
- Sinh biểu đồ từ log thật: `python bin/plot_results.py` (và `--diagram-prompt method/proposal.md` cho Figure 1), cùng báo cáo HTML `python bin/orchestrator.py report-html`.
- Nếu nộp hội nghị (NeurIPS/ICML/ICLR/AAAI/ACL/COLM), cài template chuẩn bằng `python bin/skill_bridge.py use-template <venue>`.
- Chạy `paper-writer` (áp dụng `/paper-writing-and-plotting`) viết `paper/main.tex`, chạy `critic-gate` kiểm tra chéo theo 6 chiều `ara-rigor-reviewer`.
- Chạy `python bin/lit_fetch.py verify-bib --check-tex paper/main.tex` và `python bin/paper_audit.py` (bắt buộc `Verdict: PASS`, không sai số liệu bảng, không thiếu `GO`, không bịa `\cite`).
- Rút kinh nghiệm liên dự án: `python bin/meta_learn.py extract`, rồi `python bin/orchestrator.py advance` để chốt `stage=done`.
