# Codex CLI Role Playbooks

Codex CLI reads `AGENTS.md` and `.agents/skills/`, while subagent role prompts live here in parity with `.claude/agents/`.

| Role | Claude Source | Codex Playbook | Responsibility |
|---|---|---|---|
| `antigravity-scout` | `.claude/agents/antigravity-scout.md` | `.agents/roles/antigravity-scout.md` | Trợ lý Antigravity (Gemini + browser + multimodal PDF) chuyên cào web sâu, trích xuất PDF gốc, dựng boilerplate/baseline & soi biểu đồ trực quan, rồi nén gọn xuống ổ đĩa để tiết kiệm token cho Claude Code và Codex CLI. |
| `critic-gate` | `.claude/agents/critic-gate.md` | `.agents/roles/critic-gate.md` | Phản biện đối kháng chuẩn ARA Seal Level 2 (chấm 6 chiều D1-D6 thang 1-5) + NeurIPS/ICML/ICLR Reviewer Guidelines + kiểm toán toán học CV trước khi đốt GPU hoặc chốt paper. |
| `experiment-coder` | `.claude/agents/experiment-coder.md` | `.agents/roles/experiment-coder.md` | Kỹ sư thực nghiệm PyTorch / CV & Optimization áp dụng Karpathy autoresearch loop + ml-training-recipes (Vision, BF16/AMP, Muon/AdamW, EMA, OOM ladder) + src/sanity.py + eval_guard + exp_runner.py. |
| `lit-reviewer` | `.claude/agents/lit-reviewer.md` | `.agents/roles/lit-reviewer.md` | Chuyên viên Literature Review cho CV & Optimization theo quy trình chống hallucination 2+ nguồn của Orchestra ml-paper-writing + 0-autoresearch-skill. Dùng bin/lit_fetch.py tra cứu arXiv, CrossRef, Semantic Scholar, OpenAlex và kiểm chứng BibTeX. |
| `method-theorist` | `.claude/agents/method-theorist.md` | `.agents/roles/method-theorist.md` | Thiết kế phương pháp, hàm loss, thuật toán tối ưu hoặc kiến trúc CV mới theo Creative Thinking (Bisociation, Structure-Mapping, Janusian Synthesis) + Simplicity Test + Falsifiable Claims vào method/proposal.md và method/math_proofs.md. |
| `paper-analyst` | `.claude/agents/paper-analyst.md` | `.agents/roles/paper-analyst.md` | Giải phẫu sâu seed paper (PDF/code) và khai phá Research Gap theo khung Brainstorming (Tension Hunting, Boundary Probing, What Changed?) + Creative Thinking (Constraint Manipulation, Problem Reformulation, TRIZ Negation). |
| `paper-writer` | `.claude/agents/paper-writer.md` | `.agents/roles/paper-writer.md` | Viết bản thảo paper LaTeX chuẩn NeurIPS/ICML/ICLR/CVPR theo Orchestra ml-paper-writing (Nanda, Farquhar, Gopen & Swan, Lipton, Steinhardt, Perez) + academic-plotting + paper_audit.py. |
