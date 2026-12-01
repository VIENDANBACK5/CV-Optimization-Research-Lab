# Codex CLI Role Playbooks

Codex CLI reads `AGENTS.md` and `.agents/skills/`, while subagent role prompts live here in parity with `.claude/agents/`.

| Role | Claude Source | Codex Playbook | Responsibility |
|---|---|---|---|
| `critic-gate` | `.claude/agents/critic-gate.md` | `.agents/roles/critic-gate.md` | Phản biện đối kháng (Adversarial Gate GO/NO-GO) học theo senior-gate-reviewer của shipyard và rigor-reviewer của Orchestra. Kiểm tra tính đúng đắn toán học, tiêu chí bác bỏ (falsifiability) và kế hoạch ablation trước khi chạy thực nghiệm hoặc chốt paper. |
| `experiment-coder` | `.claude/agents/experiment-coder.md` | `.agents/roles/experiment-coder.md` | Kỹ sư thực nghiệm CV & Optimization. Bắt buộc chạy sanity check (/cv-sanity-check) và tái lập baseline trước khi chạy tối ưu thông qua python bin/exp_runner.py. |
| `lit-reviewer` | `.claude/agents/lit-reviewer.md` | `.agents/roles/lit-reviewer.md` | Chuyên viên Literature Review cho CV & Optimization. Dùng bin/lit_fetch.py tra cứu arXiv, Semantic Scholar, CrossRef và tổng hợp literature/survey.md + literature/references.bib. |
| `method-theorist` | `.claude/agents/method-theorist.md` | `.agents/roles/method-theorist.md` | Thiết kế phương pháp cải tiến, hàm loss, thuật toán tối ưu hoặc kiến trúc CV mới cùng phân tích toán học (gradient, độ hội tụ, độ phức tạp) vào method/proposal.md và method/math_proofs.md. |
| `paper-analyst` | `.claude/agents/paper-analyst.md` | `.agents/roles/paper-analyst.md` | Giải phẫu paper gốc / bài toán / baseline repo để xác định giả thiết ẩn, bottleneck toán học hoặc tính toán, và rút ra Research Gap rõ ràng vào literature/gap_analysis.md. |
| `paper-writer` | `.claude/agents/paper-writer.md` | `.agents/roles/paper-writer.md` | Viết bản thảo paper LaTeX (CVPR/ICCV/NeurIPS) dựa trên bằng chứng thực nghiệm đã kiểm chứng, vẽ biểu đồ vào paper/figures/, và bắt buộc chạy python bin/paper_audit.py đạt PASS. |
