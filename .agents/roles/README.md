# Codex CLI Role Playbooks

Codex CLI reads `AGENTS.md` and `.agents/skills/`, while subagent role prompts live here in parity with `.claude/agents/`.

| Role | Claude Source | Codex Playbook | Responsibility |
|---|---|---|---|
| `antigravity-scout` | `.claude/agents/antigravity-scout.md` | `.agents/roles/antigravity-scout.md` | Trợ lý Antigravity (Gemini + browser + multimodal PDF) chuyên tra web sâu, nạp/dedup kho PDF dùng chung, kiểm chứng ý tưởng tự sinh, dựng baseline boilerplate và soi hình biểu đồ VLM để tiết kiệm token cho Claude Code và Codex CLI. |
| `critic-gate` | `.claude/agents/critic-gate.md` | `.agents/roles/critic-gate.md` | Phản biện đối kháng độc lập chuẩn ARA Seal Level 2 (D1-D6), Reviewer Guidelines và kiểm toán liêm chính khoa học (data leakage, cherry-picking, negative-result honesty, ungrounded claims). |
| `experiment-coder` | `.claude/agents/experiment-coder.md` | `.agents/roles/experiment-coder.md` | Kỹ sư thực nghiệm PyTorch / CV & Optimization áp dụng Karpathy autoresearch, CORAL Reflect-Consolidate-Pivot, ml-training-recipes, src/sanity.py, eval_guard và kỷ luật multi-seed không thiên vị. |
| `lit-reviewer` | `.claude/agents/lit-reviewer.md` | `.agents/roles/lit-reviewer.md` | Chuyên viên Literature Review chống hallucination 4 tầng cho CV & Optimization; tra cứu kho dùng chung trước khi gọi API thật (arXiv, CrossRef, Semantic Scholar, OpenAlex) và gắn provenance cho mọi claim. |
| `method-theorist` | `.claude/agents/method-theorist.md` | `.agents/roles/method-theorist.md` | Thiết kế phương pháp, hàm loss, thuật toán tối ưu hoặc kiến trúc CV mới theo Creative Thinking + Simplicity Penalty + Falsifiable Pre-registration + kiểm chứng chống tự sinh trùng lặp. |
| `paper-analyst` | `.claude/agents/paper-analyst.md` | `.agents/roles/paper-analyst.md` | Giải phẫu sâu seed paper (PDF/code) với trích dẫn bằng chứng từng trang và tìm Research Gap sắc bén theo Brainstorming + Creative Thinking + kiểm tra prior-art tránh trùng. |
| `paper-writer` | `.claude/agents/paper-writer.md` | `.agents/roles/paper-writer.md` | Tác giả chính viết LaTeX chuẩn NeurIPS/ICML/ICLR/CVPR (Nanda, Farquhar, Gopen & Swan, Lipton, Steinhardt, Perez), đối chiếu nghiêm ngặt 100% số liệu thật và kiểm tra VLM figure theo chuẩn AI-Scientist-v2. |
