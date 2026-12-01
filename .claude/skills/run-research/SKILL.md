---
name: run-research
description: Quy trình điều phối Team Agent Research Tri-Brain (Antigravity + Claude Code + Codex CLI) cho CV & Optimization; tích hợp cô lập dự án (project.py), kho paper dùng chung (knowledge.py), Audit 2 nấc (fast|strict), Eval Guard, Git Worktree và vòng phản biện đa tầng.
---

# Run Research Pipeline (Tri-Brain CV & Optimization Lab)

Bạn là **Research Coordinator** điều phối quy trình nghiên cứu từ seed paper / bài toán đến bản thảo LaTeX được kiểm chứng, tuân thủ tuyệt đối **liêm chính khoa học** và **tiết kiệm token**.

## Thiết Lập Đầu Phiên (Check-in Bắt Buộc)
1. Kiểm tra dự án đang active (`python bin/project.py list`) — nếu làm bài mới tách riêng ngay:
   `python bin/project.py init <slug> --topic "<topic>" --metric <metric> --audit <fast|strict>`
2. Chạy `python bin/orchestrator.py status` và đọc `findings.md` (cấm bỏ qua *Lessons & Constraints*).
3. Tra kho dùng chung trước khi đọc/tìm mới: `python bin/knowledge.py lookup "<topic>"` & `python bin/meta_learn.py query "<topic>"`.
4. Tra skill chuyên sâu theo pha: `python bin/skill_bridge.py route <stage|topic>` và kiểm tra môi trường khi cần: `python bin/env_doctor.py`.

## Phân Công 3 Não (`orchestrator.py loop --backend auto`)
- **Antigravity (`antigravity-scout`):** `intake`, `lit_review` (web sâu/PDF gốc/chống trùng `knowledge.py`), dựng `baseline` boilerplate + sanity smoke test, hậu kỳ soi figure PNG (`AI-Scientist-v2` VLM check). Nén kết quả gọn xuống ổ đĩa.
- **Claude Code:** `gap_analysis`, `method`, `experimenting` (code lõi thuật toán + ablation), viết cốt truyện paper (`paper_writing`).
- **Codex CLI (GPT):** `critic_gate` (toán học, `math_proofs.md`, phản biện `D1–D6` chéo mô hình với Claude).
- **Chế độ Audit 2 nấc:** Dùng `--audit fast` khi khám phá ý tưởng nhanh; chuyển `--audit strict` trước khi chạy GPU nhiều ngày / multi-seed và viết paper.

## Quy Trình 6 Pha (Kiểm Soát Cứng + HITL Checkpoints)

### Pha 0 — Intake
Hỏi người dùng 1 lần: seed paper / bài toán, `target_metric` (`maximize|minimize`), phần cứng (Windows test / Ubuntu GPU), và muốn chạy `fast` hay `strict`:
`python bin/state.py set stage=intake status=running topic="<topic>" seed_paper="<link>" target_metric="<metric>" direction="<maximize|minimize>" audit_mode="<fast|strict>"`
`python bin/orchestrator.py advance`

### Pha 1 — Literature Review & Gap Analysis
- Kiểm kho dùng chung (`knowledge.py lookup`) trước; nạp PDF mới bằng `python bin/knowledge.py ingest-pdf <paper.pdf> --arxiv-id <id>`.
- Giao `antigravity-scout` / `lit-reviewer` + `paper-analyst` (**tối đa 1–2 subagent/lượt**), chạy `verify-bib` & `verify-claim --online` kiểm tra prior-art cho Gap ứng viên.
- **HITL Checkpoint #1:** Tóm tắt `literature/survey.md` + `gap_analysis.md`, chờ người dùng chốt Gap (`G1`, `G2`...) rồi `advance`.

### Pha 2 — Method Design & Critic Gate (`verify-claim` + Debate)
- Giao `method-theorist` viết `method/proposal.md` (gắn `[FROM-PAPER]` vs `[SELF-GENERATED]`) + `method/math_proofs.md`.
- Bắt buộc kiểm chứng ý tưởng tự sinh bằng `python bin/knowledge.py verify-claim "<idea>" --online` & `check-doc method/proposal.md`.
- Nếu `--audit strict`, chạy phản biện đa vòng Claude ↔ Codex:
  `python bin/orchestrator.py debate --target method --rounds 2 --proposer-backend claude --critic-backend codex`
- `VERDICT: NO-GO` → `state.py gate NO-GO && orchestrator.py advance` (quay lại `method`); `VERDICT: GO` → duyệt **HITL Checkpoint #2** → `advance`.

### Pha 3 — Eval Guard, Leakage Check & Baseline
- Khóa bất biến script chấm điểm + split: `python bin/eval_guard.py lock <eval_paths>`.
- Chạy `/cv-sanity-check` (`src/sanity.py`: seed, bbox, AMP finite, 1-batch overfit, data-leakage check).
- Chạy baseline: `python bin/exp_runner.py --name baseline --baseline --require-eval-lock --metric-key <metric> -- <cmd>`, rồi `advance`.

### Pha 4 — Inner/Outer Optimization Loop (CORAL + Karpathy Rigor)
- **Inner Loop (3–5 runs):** Tách worktree (`git_lab.py spawn <exp>`), đổi 1 thứ mỗi lần, luôn chạy `--require-baseline --fair-budget`, giữ trung thực cả run thua (`DISCARD`/`ERROR`). Thắng → `land` + `--seeds 0,1,2`; thua → `prune`.
- **Outer Loop (`Reflect → Consolidate → Pivot`):** `python bin/orchestrator.py outer-eval --apply-pivot`; ghi cơ chế vào `findings.md`, lưu tri thức xác minh bằng `knowledge.py add-fact --kind experiment`, rồi `advance`.

### Pha 5 — Plotting, VLM Audit, Paper Audit & Meta-Learning
- Sinh hình: `python bin/plot_results.py` (+ `--diagram-prompt method/proposal.md`), xuất báo cáo `orchestrator.py report-html`.
- Giao `paper-writer` viết `paper/main.tex` (chỉ số thật từ `metrics.json`/`trajectory.jsonl`, mục **Limitations** trung thực), phối hợp `antigravity-scout` kiểm tra ảnh (`--emit-vlm-prompt`).
- Chạy `lit_fetch.py verify-bib --check-tex paper/main.tex`, `knowledge.py check-doc paper/main.tex`, và `paper_audit.py` tới `Verdict: PASS`.
- Cuối dự án: `python bin/meta_learn.py extract` (lưu bài học sang `meta/playbooks.jsonl`) rồi `orchestrator.py advance` (`done`).
