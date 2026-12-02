# Phân tích 3 Cấp độ Kỹ thuật Agent: Prompt → Context → Harness Engineering

> Nguồn tổng hợp trực tiếp từ 4 bài báo arXiv 2026 đã tải và trích xuất trong `shared/papers/`:
> 1. **Barbaste et al. (2026)** — *Harness Engineering: Anatomy, Architecture, and Evolution of Coding Agents: A Source-Code Study of Eleven Systems* (`arXiv:2609.00006`, 83 trang)
> 2. **Zhou et al. (2026)** — *Externalization in LLM Agents: A Unified Review of Memory, Skills, Protocols and Harness Engineering* (`arXiv:2604.08224`, 54 trang)
> 3. **Ahn & Kim (2026)** — *From Prompts to Contracts: Harness Engineering for Auditable Enterprise LLM Agents* (`arXiv:2607.08028`, 32 trang)
> 4. **Galster et al. (2026)** — *Harness Engineering for Agentic AI Coding Tools: An Exploratory Study* (`arXiv:2602.14690`, 10 trang)

## 1. Quá trình dịch chuyển Weights → Context → Harness
- `arXiv:2604.08224` (§2) mô tả quá trình dịch chuyển từ **Weights** (pretraining/SFT/DPO) ra ngoài mô hình qua ba tầng: **Weights → Context (Prompts & Retrieval) → Harness (Infrastructure)**.
- Mỗi bước ngoại hóa (Norman, 1991/1993) chuyển gánh nặng nhận thức từ bên trong trọng số sang cấu trúc bên ngoài:
  - Tri thức biến động chuyển từ **Weights → Context/Memory** (*recall → recognition*).
  - Quy trình nhiều bước chuyển từ thói quen ngầm định → **Skills** (tái sử dụng).
  - Luật phối hợp và biên an toàn chuyển từ văn xuôi prompt → **Protocols & Code-Owned Harness**.

## 2. So sánh 3 cấp độ kỹ thuật

| Cấp độ | Trọng tâm & Câu hỏi chính | Cơ chế tiêu biểu trong thực tế | Bằng chứng giới hạn từ paper |
|---|---|---|---|
| **1. Prompt Engineering** | Tối ưu cách diễn đạt từng lượt (*nói gì & định dạng gì*) | Role, Few-shot, CoT, ReAct; 18-block/three-tier/model-family system prompt templates (`arXiv:2609.00006` §7.2, Table 6). | `arXiv:2607.08028` Table 8 (`n=120`): prompt-only giữ utility 120/120 nhưng lọt **15/15** vi phạm khuyến nghị và **15/15** rò trace (`p < 0.001`). `arXiv:2609.00006` (§14.5 Obs. 3): các CLI đầu bảng đang **rút policy ra khỏi prompt văn xuôi chuyển sang config**. |
| **2. Context Engineering** | Quản trị thông tin đưa vào context window hữu hạn & xuyên phiên | JIT retrieval (`grep`/`glob`/`tree-sitter`), threshold compaction (`Claude Code` ở buffer 13K token; `Gemini CLI` ở 50% giữ 30%; `Aider` recursive halving), deferred tool loading (~40% giảm prompt đầu ở `Claude Code`), file ngữ cảnh phân tầng `AGENTS.md` / `CLAUDE.md` (`arXiv:2609.00006` §9, §16.3–16.5; `arXiv:2602.14690` khảo sát **2,853** repo GitHub). | Cửa sổ ngữ cảnh lớn vẫn dính *lost-in-the-middle*; **0/11** harness dùng embedding RAG cho code (`arXiv:2609.00006` Obs. 9). `arXiv:2602.14690`: phần lớn repo OSS mới dùng static `Context Files` → *"harness engineering in open source today is therefore mostly context engineering"*. |
| **3. Harness Engineering** | Hạ tầng runtime bao quanh model: vòng lặp, công cụ, bộ nhớ, sandbox, điều phối & hợp đồng code | `Agent = Model + Harness` (`arXiv:2609.00006` §2.1). Gồm **7 phân hệ chuẩn** (Table 1): (1) Agent loop, (2) LLM integration & prompt caching, (3) Tools & edit formats (ACI), (4) Memory & context rationing, (5) Safety/Permissions/OS Sandbox, (6) Multi-agent orchestration (7/11 hệ dùng coordinator-worker), (7) Extensibility (`SKILL.md` 9/11 > MCP 8/11). `arXiv:2607.08028` chứng minh code-owned enforcement giữ **0/0** vi phạm & **120/120** utility (hơn external guardrail bị over-refusal tụt xuống 88/120). | Cần tách biệt **harness** với **evaluation harness**, **agentic framework** (**0/11** hệ dùng LangChain/CrewAI/AutoGen ở runtime — Obs. 9), và **meta-harness/orchestrator** (`arXiv:2609.00006` §2.2). Multi-agent tiêu ~15× token so với chat đơn nên chỉ bật khi exploration song song thắng tìm tuần tự (Rec. 12). |

## 3. Liên hệ thực hành trong `cv-opt-research-lab`
- **Tầng Prompt**: `.claude/agents/*.md`, `.agents/roles/*.md`, template đóng gói kèm quy tắc chống bịa nguồn trong `bin/composer.py`.
- **Tầng Context**: `findings.md`, `AGENTS.md`/`CLAUDE.md`, kho paper trích xuất `shared/papers/` + `bin/knowledge.py lookup` (JIT, không vector RAG), `build_composer_prompt` chọn lọc đúng artifact theo pha.
- **Tầng Harness**: `bin/orchestrator.py` (state machine + deterministic gates), `bin/eval_guard.py` (SHA-256 lock), `bin/exp_runner.py` & `bin/research_contracts.py` (cưỡng chế bằng code: protocol, fair budget, paired baseline, `check-doc`), hooks `.claude/settings.json` / `.agents/hooks.json` & dashboard Agent Inspector.
