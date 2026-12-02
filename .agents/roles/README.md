# Codex CLI Role Playbooks

Codex CLI reads `AGENTS.md` and `.agents/skills/`, while subagent role prompts live here in parity with `.claude/agents/`.

| Role | Claude Source | Codex Playbook | Responsibility |
|---|---|---|---|
| `antigravity-scout` | `.claude/agents/antigravity-scout.md` | `.agents/roles/antigravity-scout.md` | Khảo sát web/PDF gốc, chuẩn bị baseline và xem hình khi được giao. |
| `critic-gate` | `.claude/agents/critic-gate.md` | `.agents/roles/critic-gate.md` | Phản biện độc lập; chỉ đọc artifact đang chấm, không sửa code/proposal thay tác giả. |
| `experiment-coder` | `.claude/agents/experiment-coder.md` | `.agents/roles/experiment-coder.md` | Cài đặt và chạy thử nghiệm tái lập từ proposal, giữ nguyên lịch sử thật. |
| `lit-reviewer` | `.claude/agents/lit-reviewer.md` | `.agents/roles/lit-reviewer.md` | Tổng hợp tài liệu liên quan và so sánh có nguồn kiểm tra được. |
| `method-theorist` | `.claude/agents/method-theorist.md` | `.agents/roles/method-theorist.md` | Thiết kế method và lập luận toán có thể kiểm tra, không làm nhiệm vụ critic thay mình. |
| `paper-analyst` | `.claude/agents/paper-analyst.md` | `.agents/roles/paper-analyst.md` | Phân tích bài gốc để đề xuất gap có căn cứ. |
| `paper-writer` | `.claude/agents/paper-writer.md` | `.agents/roles/paper-writer.md` | Viết bài dựa trên artifact thật và giới hạn suy luận rõ ràng. |
