# CV & Optimization Research Lab (Claude Code Rules)

Đây là workspace nghiên cứu **Computer Vision & Optimization** thiết kế để chạy mượt trên **Windows** (lập kế hoạch, đọc paper, viết LaTeX) và kéo qua Git/SSH lên **Ubuntu GPU server** (chạy huấn luyện & thực nghiệm PyTorch/CUDA).

## Nguyên tắc bắt buộc (Hard Rules)

1. **Không bịa trích dẫn (Zero Citation Hallucination):**
   - CẤM tự viết BibTeX từ trí nhớ. Tra cứu qua `python bin/lit_fetch.py arxiv|crossref|semantic|openalex "<query>" --append-bib literature/references.bib`.
   - Kiểm chứng lại toàn bộ `.bib` + ngữ cảnh trích dẫn bằng `python bin/lit_fetch.py verify-bib --check-tex paper/main.tex`.
2. **Chống Reward Hacking & Không bịa số liệu (Evidence-Gated Reporting):**
   - Khóa code/script đánh giá bất biến ngay từ baseline bằng `python bin/eval_guard.py lock <eval_paths>`.
   - Mọi thực nghiệm phải chạy qua `python bin/exp_runner.py --name <exp> ... -- <cmd>`.
   - CẤM chạy tối ưu nếu chưa có baseline: dùng `--baseline` trước, sau đó luôn kèm `--require-baseline --fair-budget` (và `--seeds 0,1,2` trước khi chốt viết paper).
   - Dùng `python bin/git_lab.py spawn <exp>` để tách worktree song song, `land` nhánh thắng và `prune` nhánh thua.
3. **Điều phối State Machine, Tri-Brain Routing & Kỷ luật Git:**
   - Kiểm tra/chuyển pha qua `python bin/orchestrator.py status` và `python bin/orchestrator.py advance` (hoặc `python bin/orchestrator.py loop --backend auto`).
   - Kiến trúc Tri-Brain (`--backend auto`): **Antigravity** (`.agents/roles/antigravity-scout.md`, `.agents/hooks.json`) đảm nhận web sâu, PDF gốc, dựng `baseline` boilerplate, soi hình ảnh; **Claude Code** lo `gap_analysis`, `method`, `experimenting` & viết lập luận paper; **Codex CLI** phản biện toán `D1–D6` (`critic_gate`).
   - **Chống tự sinh bừa & Đọc trùng:**
     - Trước khi đọc PDF hay tìm paper mới, tra kho dùng chung: `python bin/knowledge.py lookup "<topic>"` hoặc nạp qua `python bin/knowledge.py ingest-pdf <pdf>` (tự dedup theo SHA-256 / arXiv / DOI).
     - Cấm tự bịa kiến thức SOTA/công thức nền; mọi ý tưởng tự sinh phải kiểm qua `python bin/knowledge.py verify-claim "<claim>" --online` (Antigravity tra Google/arXiv → não Claude/Codex duyệt lại) và lưu fact có nguồn bằng `add-fact`.
   - **Tách nhiều dự án & 2 nấc Audit:** dùng `python bin/project.py init <slug>` để cô lập từng dự án trong `projects/<slug>/`; dùng `--audit fast` khi khám phá nhanh và `--audit strict` trước khi chạy GPU dài hoặc nộp paper.
   - Tận dụng kho skill Orchestra / autoresearch / ARA qua `python bin/skill_bridge.py route <stage|topic>` (cài template LaTeX bằng `use-template <venue>`).
   - Mọi helper nằm trong `bin/*.py` (Python thuần stdlib cho core harness, optional `pymupdf`/`matplotlib` cho PDF & vẽ hình).
   - Commit giả thuyết/protocol (`method/proposal.md`, code) **TRƯỚC** khi chạy thực nghiệm; không commit weights/datasets/checkpoints (`.gitignore` đã chặn).
   - Đọc `research_state.json`, `findings.md`, và tra `python bin/meta_learn.py query "<topic>"` ở đầu phiên mới hoặc sau compaction.
4. **Tiết kiệm Quota Claude Pro ($20/tháng) & Phối hợp Codex:**
   - Không bật `opus` cho các tác vụ tìm kiếm/tóm tắt/log; chỉ chạy tối đa **1–2 subagents** mỗi pha.
   - Dừng ở **HITL Checkpoints** (sau Gap Analysis, sau Critic Gate, trước khi viết Paper) để người dùng duyệt hoặc chuyển sang **Codex CLI** (`/codex-handoff`) thực hiện bước kế tiếp nhằm chia tải quota.
5. **Cổng kiểm tra trước khi kết thúc (Audit Gate + Meta-Learning):**
   - Vẽ biểu đồ từ log thật bằng `python bin/plot_results.py`.
   - Trước khi báo hoàn thành draft paper, bắt buộc chạy `python bin/paper_audit.py` (kiểm tra cả BibTeX, bảng số liệu LaTeX, `gate_decision == GO`, figures) và đạt `Verdict: PASS`.
   - Cuối dự án chạy `python bin/meta_learn.py extract` để lưu bài học liên phiên vào `meta/playbooks.jsonl`.
