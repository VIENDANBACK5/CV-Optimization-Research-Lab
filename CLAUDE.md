# CV & Optimization Research Lab (Claude Code Rules)

Đây là workspace nghiên cứu **Computer Vision & Optimization** thiết kế để chạy mượt trên **Windows** (lập kế hoạch, đọc paper, viết LaTeX) và kéo qua Git/SSH lên **Ubuntu GPU server** (chạy huấn luyện & thực nghiệm PyTorch/CUDA).

## Nguyên tắc bắt buộc (Hard Rules)

Đọc [hợp đồng chung](docs/research_contract.md) cho schema claim, review, protocol, bảng và hình. Agent được dispatch trả artifact READY/BLOCKED; controller tính GO và sở hữu chuyển pha/checkpoint.

1. **Không bịa trích dẫn (Zero Citation Hallucination):**
   - CẤM tự viết BibTeX từ trí nhớ. Tra cứu qua `python bin/lit_fetch.py arxiv|crossref|semantic|openalex "<query>" --append-bib literature/references.bib`.
   - Kiểm chứng lại toàn bộ `.bib` + ngữ cảnh trích dẫn bằng `python bin/lit_fetch.py verify-bib --check-tex paper/main.tex`.
2. **Chống Reward Hacking & Không bịa số liệu (Evidence-Gated Reporting):**
   - Khóa code/script đánh giá bất biến ngay từ baseline bằng `python bin/eval_guard.py lock <eval_paths>`.
   - Mọi thực nghiệm phải chạy qua `python bin/exp_runner.py --name <exp> ... -- <cmd>`.
   - CẤM chạy tối ưu nếu chưa có baseline: dùng `--baseline` trước, sau đó kèm `--require-baseline --fair-budget`. Xác nhận dùng `--protocol <json> --seeds 0,1,2 --require-eval-lock`, baseline ghép cặp cùng seed/dataset/split/eval. Báo đủ params_m/flops_g/epochs; fair-budget không tự kiểm toàn bộ config.
   - Dùng `python bin/git_lab.py spawn <exp>` khi cần worktree song song. Chỉ land/prune khi được giao quản lý nhánh và đã lưu bằng chứng mọi run.
3. **Điều phối State Machine, Tri-Brain Routing & Kỷ luật Git:**
   - Agent kiểm tra `python bin/orchestrator.py status`, không tự advance/pivot hoặc đổi stage/gate_decision. Controller chạy `advance`/`loop --backend auto` theo quyền đã được giao; giữ checkpoint.
   - Kiến trúc Tri-Brain (`--backend auto`): **Antigravity** (`.agents/roles/antigravity-scout.md`, `.agents/hooks.json`) đảm nhận web sâu, PDF gốc, dựng `baseline` boilerplate, soi hình ảnh; **Claude Code** lo `gap_analysis`, `method`, `experimenting` & viết lập luận paper; **Codex CLI** phản biện toán `D1–D6` (`critic_gate`).
   - **Chống tự sinh bừa & Đọc trùng:**
     - Trước khi đọc PDF hay tìm paper mới, tra kho dùng chung: `python bin/knowledge.py lookup "<topic>"` hoặc nạp qua `python bin/knowledge.py ingest-pdf <pdf>` (tự dedup theo SHA-256 / arXiv / DOI).
     - Cấm bịa kiến thức SOTA/công thức nền. `verify-claim --online` tìm tài liệu liên quan, không chứng minh đúng/mới. Giả thuyết mới được để unverified với tiêu chí bác bỏ; `add-fact` mặc định unverified, chỉ supported/refuted khi có attestation đoạn trích/hash/locator/reviewer.
   - **Tách nhiều dự án & 2 nấc Audit:** dùng `python bin/project.py init <slug>` để cô lập từng dự án trong `projects/<slug>/`; dùng `--audit fast` khi khám phá nhanh và `--audit strict` trước khi chạy GPU dài hoặc nộp paper.
   - Tận dụng kho skill Orchestra / autoresearch / ARA qua `python bin/skill_bridge.py route <stage|topic>` (cài template LaTeX bằng `use-template <venue>`).
   - Mọi helper nằm trong `bin/*.py` (Python thuần stdlib cho core harness, optional `pymupdf`/`matplotlib` cho PDF & vẽ hình).
   - Commit giả thuyết/protocol (`method/proposal.md`, code) **TRƯỚC** khi chạy thực nghiệm; không commit weights/datasets/checkpoints (`.gitignore` đã chặn).
   - Đọc `research_state.json`, `findings.md`, và tra `python bin/meta_learn.py query "<topic>"` ở đầu phiên mới hoặc sau compaction.
4. **Tiết kiệm tài nguyên & Phối hợp Codex:**
   - Backend và model là cấu hình riêng; không suy ra model/chi phí/quota từ frontmatter. Chọn model theo cấu hình người dùng và mức khó; không tự tạo subagent chỉ vì có nhiều vai trò.
   - Dừng ở **HITL Checkpoints** (sau Gap Analysis, sau Critic Gate, trước khi viết Paper) để người dùng duyệt hoặc chuyển sang **Codex CLI** (`/codex-handoff`) thực hiện bước kế tiếp nhằm chia tải quota.
5. **Cổng kiểm tra trước khi kết thúc (Audit Gate + Meta-Learning):**
   - Vẽ biểu đồ từ log thật bằng `python bin/plot_results.py`.
   - Trước khi báo hoàn thành paper, chạy `python bin/paper_audit.py --strict-rigor`: đúng run đã xác nhận, eval lock còn nguyên, review paper có đủ điểm và hash hiện tại, nguồn từng ô bảng và attestation hình đã xem. Emit VLM prompt không hoàn tất audit; thiếu compiler không được báo đã kiểm PDF.
   - Cuối dự án chạy `python bin/meta_learn.py extract` để lưu bài học liên phiên vào `meta/playbooks.jsonl`.
