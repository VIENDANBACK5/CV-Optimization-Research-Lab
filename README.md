# CV & Optimization Research Lab

Hợp đồng prompt/harness hiện tại: [claim, review, protocol và bằng chứng paper](docs/research_contract.md). Agent trả artifact; controller chuyển pha và tính GO. `add-fact` mặc định unverified; xác nhận cần đúng run, protocol khai báo trước và baseline ghép cặp. Kết quả cũ thiếu các trường này cần chạy xác nhận lại, không tự được nâng thành verified.

Workspace team agent nghiên cứu **Computer Vision & Optimization** thiết kế cho người dùng **solo** với **Claude Pro (`claude` CLI)** + **ChatGPT Plus (`codex` CLI)**, chạy mượt trên **Windows** và kéo qua Git lên **Ubuntu GPU SSH** để train.

Kiến trúc kết hợp kỷ luật thực chiến từ:
- **[shipyard](https://github.com/minhduc2803/shipyard):** state machine khóa file chống ghi đè, cổng `GO/NO-GO` trước bước tốn tài nguyên, kiểm tra bằng chứng hoàn thành (evidence-gated).
- **[Orchestra-Research/AI-Research-SKILLs](https://github.com/Orchestra-Research/AI-Research-SKILLs):** vòng lặp 2 tầng (Inner/Outer Loop), `findings.md` làm bộ nhớ liên phiên, tra cứu BibTeX qua API thật, audit chống bịa trích dẫn.
- **[AutoResearchClaw](https://github.com/aiming-lab/AutoResearchClaw), [CORAL](https://github.com/Human-Agent-Society/CORAL) & [AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2):** điều phối state-machine ngoài LLM (`orchestrator.py`), khóa eval chống reward hacking (`eval_guard.py`), cô lập nhánh thực nghiệm bằng Git worktree & tree search (`git_lab.py`), đa hạt giống & kiểm tra công bằng ngân sách (`exp_runner.py`), meta-learning liên dự án (`meta_learn.py`), và đồng bộ song phương `.claude/` ↔ `.agents/`.

---

## 1. Cấu trúc đội hình Agent & Role Parity (Claude ↔ Codex)

| Agent / Role | Claude Code | Codex CLI Mirror | Vai trò chính |
|---|---|---|---|
| **Lit Reviewer** | `.claude/agents/lit-reviewer.md` | `.agents/roles/lit-reviewer.md` | Tra cứu arXiv / CrossRef / Semantic Scholar / OpenAlex (`bin/lit_fetch.py`), viết `literature/survey.md` & `references.bib` |
| **Paper Analyst** | `.claude/agents/paper-analyst.md` | `.agents/roles/paper-analyst.md` | Trích xuất PDF (`bin/pdf_extract.py`), mổ xẻ paper gốc & giả thiết ẩn vào `literature/gap_analysis.md` |
| **Method Theorist** | `.claude/agents/method-theorist.md` | `.agents/roles/method-theorist.md` | Đề xuất công thức/loss/kiến trúc + chứng minh toán (`method/proposal.md`, `math_proofs.md`) |
| **Critic Gate** | `.claude/agents/critic-gate.md` | `.agents/roles/critic-gate.md` | Phản biện đối kháng, trả phán quyết `VERDICT: GO / NO-GO` |
| **Experiment Coder** | `.claude/agents/experiment-coder.md` | `.agents/roles/experiment-coder.md` | Sanity check (`src/sanity.py`) → `eval_guard` → baseline → multi-seed & fair-budget loop (`bin/exp_runner.py`) |
| **Paper Writer** | `.claude/agents/paper-writer.md` | `.agents/roles/paper-writer.md` | Sinh biểu đồ (`bin/plot_results.py`) + viết `paper/main.tex` + kiểm định (`bin/paper_audit.py`) |

---

## 2. Công cụ Harness (`bin/` & `src/`)

| Script | Chức năng chính |
|---|---|
| `bin/orchestrator.py` | **State-machine controller** kiểm tra cổng chuyển pha (`status`, `advance`), phản biện đối kháng đa vòng (`debate` Claude ↔ Codex), đánh giá Inner/Outer loop & tự động `PIVOT` (`outer-eval`, `pivot`), điều phối `loop` và báo cáo `report-html`. |
| `bin/live_dashboard.py` | **Dashboard tiếng Việt** (`127.0.0.1:8765`): ưu tiên việc bị chặn, kết nối công cụ, GPU/VRAM, phiên/instance, so sánh đối chứng, lịch sử có phân trang và trình xem bằng chứng. Tiến trình và bản đồ được thu gọn; SSE chia sẻ cache snapshot. |
| `bin/live_events.py` | **Hook & telemetry**: phân biệt nguồn, phiên và instance; nhận hook Claude/Antigravity, theo dõi hoạt động và hỗ trợ `run --source ... -- <command>` cho CLI chạy độc lập. |
| `bin/live_runtime.py` | **Heartbeat tiến trình**: xác nhận qua Popen handle mỗi 5 giây; quá 20 giây không có heartbeat thì đánh dấu cũ. Hook không có heartbeat chỉ xác nhận hoạt động gần đây, không chứng minh tiến trình còn sống. |
| `bin/dashboard_data.py` | **Dữ liệu dashboard chỉ đọc**: lịch sử đầy đủ với mốc phân trang ổn định, xếp hạng toàn lịch sử, so sánh với đối chứng hợp lệ trước mỗi run, GPU NVIDIA và đọc bằng chứng trong phạm vi dự án. |
| `bin/eval_guard.py` | **Chống reward hacking**: băm SHA-256 các script/config đánh giá (`lock`, `verify`, `unlock`) để chặn chỉnh sửa metric giữa chừng. |
| `bin/exp_runner.py` | **Runner thực nghiệm nghiêm ngặt**: chặn trước khi có baseline, chặn khi `eval_guard` bị sửa, kiểm tra `NaN`/`Inf`/`OOM`/`metrics.json` chặt chẽ, hỗ trợ `--seeds 0,1,2` (mean ± std), `--fair-budget` (Params/FLOPs/Epochs), `--eval-cmd` tách biệt, và `--auto-commit` / `--auto-rollback`. |
| `bin/git_lab.py` | **Git worktree & Progressive Tree Search**: `init-git`, `spawn` worktree `.worktrees/<exp>`, `land` nhánh thắng, `prune` nhánh thua, xem cây `tree`. |
| `bin/lit_fetch.py` | Tra cứu BibTeX thật từ **arXiv, CrossRef, Semantic Scholar, OpenAlex** (có retry/backoff & chống trùng), kèm `verify-bib` đối chiếu API và ngữ cảnh trích dẫn trong `.tex`. |
| `bin/pdf_extract.py` | Trích xuất văn bản theo section, bảng/công thức/caption và ảnh từ PDF paper gốc bằng `pymupdf`. |
| `bin/plot_results.py` | Vẽ biểu đồ `trajectory`, `ablation` (± std), `pareto` vào `paper/figures/` kèm `manifest.json` truy vết dữ liệu. |
| `bin/paper_audit.py` | Kiểm định bắt buộc: placeholder, BibTeX + ngữ cảnh, figure integrity/manifest, **`gate_decision == GO`**, **đối chiếu số liệu trong bảng LaTeX với `metrics.json`/`trajectory.jsonl`**, compile `pdflatex`/`tectonic` (`--compile`), xuất prompt kiểm tra VLM (`--emit-vlm-prompt`). |
| `bin/meta_learn.py` | **Cross-run Meta-Learning**: trích xuất lỗi/bài học thành công vào `meta/playbooks.jsonl` (`extract`, `query`) và tổng hợp skill mới (`synthesize-skill`). |
| `bin/skill_bridge.py` | **Orchestra / Autoresearch Bridge**: khám phá ~99 skill toàn cục (`catalog`, `search`, `route`, `show`), cài template LaTeX hội nghị (`use-template`), và export chọn lọc sang `~/.claude/skills` / `~/.codex/skills` (`export-to-cli`). |
| `bin/sync_agents.py` | Đồng bộ song phương `.claude/skills/` → `.agents/skills/` (7 skills cốt lõi) và `.claude/agents/` → `.agents/roles/` (6 roles chuẩn Orchestra + ARA). |
| `bin/bench_harness.py` | Bộ benchmark end-to-end giả lập toàn bộ pipeline (NO-GO, tampered eval, NaN, budget cheat, ungrounded table, multi-seed, pivot, recovery) để tự kiểm chứng harness. |
| `src/sanity.py` | Thư viện Python cho `/cv-sanity-check`: seed, kiểm tra bbox, gradient flow, AMP FP16, 1-batch overfit, đo Params/latency. |

---

## 3. Lệnh nhanh hằng ngày (Windows → Ubuntu GPU SSH)

```powershell
# 1. Kiểm tra môi trường, unit test & E2E harness benchmark
python bin/env_doctor.py
python -m unittest discover -s tests -v
python bin/bench_harness.py

# 2. Mở Web Dashboard trực quan live (kiểu PequalNp / Shipyard) trước hoặc song song khi chạy claude
python bin/live_dashboard.py --open
# (Hoặc xem demo các con agent chạy thử ngay: python bin/live_dashboard.py --demo --open)
# Demo chỉ sinh dữ liệu trong bộ nhớ, không ghi vào nhật ký thật.

# Theo dõi CLI độc lập bằng heartbeat (các lệnh orchestrator/exp_runner đã tích hợp sẵn)
python bin/live_events.py run --source claude --agent coordinator -- claude
# Hoặc: python bin/live_events.py run --source codex --agent codex-reviewer -- codex
# Kiểm tra logic UI: node --test tests/test_dashboard_ui.cjs

# 3. Xem trạng thái, route Orchestra skill, phản biện chéo & điều phối pipeline
python bin/orchestrator.py status
python bin/skill_bridge.py route experimenting
python bin/orchestrator.py debate --target method --rounds 2 --proposer-backend claude --critic-backend codex
python bin/orchestrator.py advance

# 3. (Tuỳ chọn) Cài bộ skill cốt lõi của Orchestra/autoresearch trực tiếp vào Claude CLI / Codex CLI toàn cục
python bin/skill_bridge.py export-to-cli --target claude --pack core-research
python bin/skill_bridge.py export-to-cli --target codex --pack core-research

# 4. Tra cứu & xác minh BibTeX + trích PDF
python bin/lit_fetch.py arxiv "vision transformer optimization" --limit 5 --append-bib literature/references.bib
python bin/lit_fetch.py verify-bib --check-tex paper/main.tex
python bin/pdf_extract.py literature/seed_paper.pdf

# 5. Khóa eval, chạy baseline & multi-seed experiment trên GPU
python bin/eval_guard.py lock src/eval.py
python bin/exp_runner.py --name baseline --baseline --metric-key val_map -- python experiments/baseline/train.py
python bin/exp_runner.py --name h1 --require-baseline --fair-budget --seeds 0,1,2 --hypothesis "H1" --metric-key val_map -- python experiments/h1/train.py

# 6. Vẽ biểu đồ, báo cáo HTML, cài template hội nghị, kiểm định paper & meta-learning
python bin/plot_results.py
python bin/plot_results.py --diagram-prompt method/proposal.md --style B
python bin/orchestrator.py report-html
python bin/skill_bridge.py use-template neurips2025
python bin/paper_audit.py
python bin/meta_learn.py extract
```

Dashboard đánh dấu riêng **tiến trình còn sống**, **có hoạt động gần đây** và **mất heartbeat/chưa xác nhận**. Nút kiểm tra kết nối đọc phiên bản CLI, cấu hình hook và sự kiện gần nhất; không tự xác nhận tài khoản đã đăng nhập. GPU/VRAM là số liệu toàn GPU trên máy đang phục vụ dashboard; máy không có `nvidia-smi` hiện trạng thái chưa có số liệu.

Nhấn tên thí nghiệm để xem chênh lệch với đối chứng, chi phí, seed, commit và bằng chứng. Các lần chạy mới lưu log/metrics riêng trong `experiments/<name>/runs/<run_id>/`; `run.log` ở thư mục thí nghiệm vẫn dùng cho việc theo dõi trực tiếp. Bản ghi lịch sử cũ chỉ có đường dẫn log cũ không tự được biến thành bằng chứng bất biến.
