# CV & Optimization Research Lab (Antigravity & Codex CLI Rules)

Workspace này dùng chung theo kiến trúc **Tri-Brain**: **Antigravity** (web sâu, PDF gốc, boilerplate/baseline, soi hình ảnh), **Claude Code** (thiết kế method & code cốt lõi), và **Codex CLI** (phản biện toán & audit `D1–D6`) trên **Windows** và **Ubuntu GPU SSH**.

## Cách đọc trạng thái & Playbook khi vào phiên
1. Chạy `python bin/orchestrator.py status` (xem pha hiện tại, brain khuyến nghị, chế độ `--audit fast|strict`; hỗ trợ tách dự án qua `python bin/project.py init/switch <slug>` và tự động chạy bằng `python bin/orchestrator.py loop --backend auto`).
2. Đọc `findings.md` (bộ nhớ dài hạn của dự án hiện tại) và tra cứu **kho paper + tri thức + playbook dùng chung** trước khi đọc/làm lại từ đầu:
   - `python bin/knowledge.py lookup "<topic>"`
   - `python bin/meta_learn.py query "<topic>"`
   - Tìm related work bằng `python bin/knowledge.py verify-claim "<claim>" --online`; đây là retrieval, không xác nhận đúng/mới. Giữ ý tưởng chưa đo ở dạng hypothesis có tiêu chí bác bỏ trong `method/claims.json`; chạy `python bin/knowledge.py check-doc method/proposal.md`.
3. Đọc playbook đúng vai trò được giao trong `.agents/roles/` (đồng bộ 1-1 từ `.claude/agents/` qua `python bin/sync_agents.py`):
   - `antigravity-scout.md` · `lit-reviewer.md` · `paper-analyst.md` · `method-theorist.md` · `critic-gate.md` · `experiment-coder.md` · `paper-writer.md`
4. Tận dụng toàn bộ skill nội bộ (`.agents/skills/`: `run-research`, `research-ideation`, `cv-training-recipes`, `cv-sanity-check`, `autoresearch-loop`, `paper-writing-and-plotting`, `codex-handoff`) và kho Orchestra-Research toàn cục qua `python bin/skill_bridge.py route <stage|topic>` (hoặc đọc `.agents/skill_catalog.md`).
5. Kiểm tra môi trường nếu vừa chuyển từ Windows sang Ubuntu GPU: `python bin/env_doctor.py`.
6. Đọc phần liên quan trong [hợp đồng chung](docs/research_contract.md). Agent được dispatch chỉ trả artifact READY/BLOCKED; controller sở hữu chuyển pha và phán quyết GO, giữ checkpoint người dùng.

## Vai trò thế mạnh khi chạy Codex CLI
- **Phản biện toán & method (`method/proposal.md`, `method/math_proofs.md`):** kiểm tra đạo hàm, tính hội tụ, bất đẳng thức, điều kiện biên (zero division, degenerate bboxes, numerical stability) theo `.agents/roles/critic-gate.md`.
- **Code & Sanity check CV (`experiments/`, `src/`):**
  - Luôn thực hiện `/cv-sanity-check` và dùng helper trong `src/sanity.py` (shape check, gradient flow, AMP finite, 1-batch overfit) trước khi train lâu.
  - Khóa file eval bất biến: `python bin/eval_guard.py lock <eval_paths>`.
  - Cô lập thử nghiệm bằng worktree nếu chạy nhiều hướng: `python bin/git_lab.py spawn <exp>`.
  - Mọi lần chạy benchmark/train phải bọc qua:
    `python bin/exp_runner.py --name <exp_name> --require-baseline --fair-budget --metric-key <key> -- <command>`
- **Tra cứu & kiểm chứng BibTeX thật / PDF:**
  - `python bin/lit_fetch.py arxiv "<query>" --append-bib literature/references.bib`
  - `python bin/pdf_extract.py <paper.pdf>`
- **Bàn giao lại cho Claude / người dùng:**
  Cập nhật `findings.md`, `research_log.md` và chạy `status`. Chỉ controller gọi `advance` khi đúng nhiệm vụ và cổng đã đạt; agent có thể `state.py set notes=...`. Sửa harness/prompt không tự nâng pha nghiên cứu. Xác nhận kết quả cần protocol khai báo trước, baseline cùng seed và đúng best_run_id; xem hợp đồng chung.
