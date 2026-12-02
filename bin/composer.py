#!/usr/bin/env python3
"""Web Prompt Composer, ChatGPT Web context packer, and verified artifact importer."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from _common import atomic_write_text, find_lab_root, read_jsonl
from knowledge import check_doc_grounding, parse_bibtex_entries
from live_events import emit_event
from orchestrator import STAGE_ROLE_MAP, advance_stage, build_stage_prompt, check_stage_exit_gate, resolve_audit_mode
from project import init_project, list_projects, switch_project
from research_contracts import assess_review, parse_review
from state import load_state, update_state

IMPORT_TARGETS: tuple[dict[str, str], ...] = (
    {"path": "literature/survey.md", "label": "Tổng quan tài liệu (literature/survey.md)", "group": "literature"},
    {"path": "literature/gap_analysis.md", "label": "Khoảng trống nghiên cứu (literature/gap_analysis.md)", "group": "literature"},
    {"path": "method/proposal.md", "label": "Đề xuất phương pháp (method/proposal.md)", "group": "method"},
    {"path": "method/math_proofs.md", "label": "Chứng minh toán học (method/math_proofs.md)", "group": "method"},
    {"path": "method/critic_review.md", "label": "Phản biện phương pháp (method/critic_review.md)", "group": "critic"},
    {"path": "method/debate/round_1_critic.md", "label": "Tranh luận vòng 1 — Phản biện (round_1_critic.md)", "group": "debate"},
    {"path": "method/debate/round_1_rebuttal.md", "label": "Tranh luận vòng 1 — Phản hồi (round_1_rebuttal.md)", "group": "debate"},
    {"path": "method/debate/round_2_critic.md", "label": "Tranh luận vòng 2 — Phản biện (round_2_critic.md)", "group": "debate"},
    {"path": "method/debate/round_2_rebuttal.md", "label": "Tranh luận vòng 2 — Phản hồi (round_2_rebuttal.md)", "group": "debate"},
    {"path": "findings.md", "label": "Bộ nhớ dài hạn dự án (findings.md)", "group": "memory"},
    {"path": ".locks/next_prompt.md", "label": "Prompt bàn giao Antigravity/CLI (.locks/next_prompt.md)", "group": "handoff"},
)
ALLOWED_IMPORT_PATHS: frozenset[str] = frozenset(item["path"] for item in IMPORT_TARGETS)
EDITABLE_BRIEF_KEYS: frozenset[str] = frozenset({"topic", "seed_paper", "target_metric", "direction", "active_hypothesis", "audit_mode"})
STAGE_DEFAULT_TARGET: dict[str, str] = {
    "intake": "findings.md",
    "lit_review": "literature/survey.md",
    "gap_analysis": "literature/gap_analysis.md",
    "method": "method/proposal.md",
    "critic_gate": "method/critic_review.md",
    "baseline": "findings.md",
    "experimenting": "findings.md",
    "paper_writing": "findings.md",
    "done": "findings.md",
}
STAGE_CONTEXT_FILES: dict[str, tuple[str, ...]] = {
    "intake": ("findings.md",),
    "lit_review": ("findings.md", "literature/survey.md"),
    "gap_analysis": ("findings.md", "literature/survey.md", "literature/gap_analysis.md"),
    "method": ("findings.md", "literature/gap_analysis.md", "method/proposal.md", "method/math_proofs.md"),
    "critic_gate": ("findings.md", "literature/gap_analysis.md", "method/proposal.md", "method/math_proofs.md"),
    "baseline": ("findings.md", "method/proposal.md"),
    "experimenting": ("findings.md", "method/proposal.md"),
    "paper_writing": ("findings.md", "method/proposal.md", "paper/main.tex"),
    "done": ("findings.md", "method/proposal.md"),
}


def _read_trimmed(path: Path, max_chars: int = 2800) -> str:
    if not path.is_file():
        return ""
    text = path.read_text(encoding="utf-8", errors="replace").strip()
    if len(text) <= max_chars:
        return text
    return text[: max_chars - 34] + "\n...[đã rút gọn cho vừa ngữ cảnh]"


def _verified_bib_summary(root: Path, *, limit: int = 20) -> str:
    entries = parse_bibtex_entries(root / "literature" / "references.bib")
    if not entries:
        return "(Chưa có trích dẫn BibTeX đã xác minh trong literature/references.bib)"
    lines = [
        f"- `{e.get('key', '?')}`: {e.get('title', '?')} ({e.get('year', '?')})"
        for e in entries[:limit]
    ]
    if len(entries) > limit:
        lines.append(f"... (+{len(entries) - limit} mục khác)")
    return "\n".join(lines)


def _trajectory_summary(root: Path, *, limit: int = 10) -> str:
    rows = read_jsonl(root / "experiments" / "trajectory.jsonl")
    if not rows:
        return "(Chưa có lần chạy thí nghiệm nào trong experiments/trajectory.jsonl)"
    tail = rows[-limit:]
    return "\n".join(
        f"- `{r.get('experiment', '?')}` | {r.get('metric_key', '?')}={r.get('metric_value')} | decision={r.get('decision', '?')} | {r.get('hypothesis', '')}"
        for r in tail
    )


def _output_contract_hint(stage: str) -> str:
    if stage == "gap_analysis":
        return (
            "Đầu ra yêu cầu: trình bày rõ các khoảng trống (`Gap G1`, `Gap G2`, ...) kèm dẫn chứng từ các paper đã cho, "
            "giả thuyết cải tiến tương ứng, và điều kiện bác bỏ nếu thất bại."
        )
    if stage in ("method",):
        return (
            "Đầu ra yêu cầu: viết Markdown sạch cho `method/proposal.md` hoặc `method/math_proofs.md` gồm: "
            "giả thuyết dạng `[HYPOTHESIS]`, công thức toán học rõ ký hiệu, chứng minh/kiểm tra điều kiện biên "
            "(chia cho 0, bất đẳng thức, độ phức tạp), và tiêu chí bác bỏ cụ thể."
        )
    if stage == "critic_gate":
        return (
            "Đầu ra yêu cầu (Phản biện D1–D6): đánh giá điểm 1–5 theo 6 chiều D1..D6, "
            "liệt kê mọi lỗ hổng kèm trích dẫn nguyên văn từ proposal/proofs và cách sửa, "
            'kết thúc bằng block JSON chuẩn `{"scores":{"D1":..,"D2":..,"D3":..,"D4":..,"D5":..,"D6":..},"issues":[],"recommendation":"GO"|"NO-GO"}` '
            "và dòng cuối `VERDICT: GO` hoặc `VERDICT: NO-GO`."
        )
    return "Đầu ra yêu cầu: viết Markdown súc tích, rõ nguồn, không bịa số liệu hay trích dẫn ngoài ngữ cảnh được cung cấp."


def build_composer_prompt(
    root: Path,
    lab_root: Path | None = None,
    *,
    target_brain: str = "chatgpt",
    user_request: str = "",
    include_artifacts: bool = True,
) -> dict[str, Any]:
    """Pack current project state + relevant artifacts into a copy-ready prompt for Web/CLI brains."""
    lab = (lab_root or find_lab_root(root)).resolve()
    brain = (target_brain or "chatgpt").strip().lower()
    if brain not in ("chatgpt", "claude", "codex", "antigravity"):
        raise ValueError(f"Unsupported prompt target: {target_brain}")

    state = load_state(root)
    stage = str(state.get("stage") or "intake")
    mode = resolve_audit_mode(state)
    role = STAGE_ROLE_MAP.get(stage, "coordinator")
    gate_ok, missing = check_stage_exit_gate(root, stage, audit_mode=mode)
    clean_req = user_request.strip()
    included_files: list[str] = []

    if brain in ("claude", "codex", "antigravity"):
        base_prompt = build_stage_prompt(root, stage, backend=brain, audit_mode=mode)
        parts = [base_prompt]
        if clean_req:
            parts.extend(["", "## Yêu cầu cụ thể từ người dùng", clean_req])
        cmd_hint = (
            "claude" if brain == "claude"
            else "codex" if brain == "codex"
            else "python bin/orchestrator.py dispatch --backend antigravity"
        )
        prompt_text = "\n".join(parts)
        return {
            "target_brain": brain,
            "role": role,
            "stage": stage,
            "audit_mode": mode,
            "prompt": prompt_text,
            "cli_command": cmd_hint,
            "char_count": len(prompt_text),
            "included_files": included_files,
            "gate_ready": gate_ok,
            "missing_gates": missing,
        }

    blocks = [
        "# NHIỆM VỤ NGHIÊN CỨU (CHẾ ĐỘ CHATGPT WEB — SUY LUẬN ĐỘC LẬP)",
        f"- **Dự án:** `{state.get('project_slug') or root.name}` | **Pha:** `{stage}` (vai trò `{role}`) | **Chế độ kiểm duyệt:** `{mode}`",
        f"- **Chủ đề:** {state.get('topic') or '(chưa đặt)'}",
        f"- **Seed paper:** {state.get('seed_paper') or '(chưa đặt)'}",
        f"- **Chỉ số mục tiêu:** {state.get('target_metric') or '(chưa đặt)'} ({state.get('direction', 'maximize')})",
        f"- **Baseline:** {state.get('baseline_value')} | **Best hiện tại:** {state.get('best_value')} ({state.get('best_experiment') or 'chưa có'})",
        f"- **Giả thuyết đang theo:** {state.get('active_hypothesis') or '(chưa có)'}",
        f"- **Điều kiện chuyển pha còn thiếu:** {'; '.join(missing) if missing else 'Đã đạt điều kiện pha hiện tại'}",
        "",
        "## QUY TẮC LIÊM CHÍNH KHOA HỌC (BẮT BUỘC)",
        "1. ChatGPT Web không thấy ổ đĩa cục bộ: **CHỈ** sử dụng số liệu, tên hàm và BibTeX keys được liệt kê trong phần Ngữ cảnh bên dưới.",
        "2. **TUYỆT ĐỐI KHÔNG tự bịa** arXiv ID, DOI, tiêu đề paper, hay con số metric/ablation chưa từng chạy.",
        "3. Mọi ý tưởng/giả thuyết mới phải đánh dấu rõ `[HYPOTHESIS]` kèm tiêu chí bác bỏ (khi nào coi là thất bại); nếu cần kiểm chứng tài liệu mới, hãy liệt kê từ khóa để bước sau tra trên arXiv/Google.",
        f"4. {_output_contract_hint(stage)}",
    ]
    if clean_req:
        blocks.extend(["", "## YÊU CẦU CỤ THỂ CỦA NGƯỜI DÙNG", clean_req])

    if include_artifacts:
        blocks.extend(["", "## BIBTEX ĐÃ XÁC MINH (`literature/references.bib`)", _verified_bib_summary(root)])
        if (root / "literature" / "references.bib").is_file():
            included_files.append("literature/references.bib")
        for rel in STAGE_CONTEXT_FILES.get(stage, ("findings.md",)):
            snippet = _read_trimmed(root / rel, max_chars=2600)
            if snippet:
                blocks.extend(["", f"## NỘI DUNG HIỆN CÓ: `{rel}`", snippet])
                included_files.append(rel)
        if stage in ("baseline", "experimenting", "paper_writing"):
            blocks.extend(["", "## LỊCH SỬ THÍ NGHIỆM (`experiments/trajectory.jsonl`)", _trajectory_summary(root)])
            if (root / "experiments" / "trajectory.jsonl").is_file():
                included_files.append("experiments/trajectory.jsonl")

    prompt_text = "\n".join(blocks)
    return {
        "target_brain": "chatgpt",
        "role": role,
        "stage": stage,
        "audit_mode": mode,
        "prompt": prompt_text,
        "cli_command": "Dán trực tiếp prompt trên vào chatgpt.com (0 tốn token CLI), sau đó dán kết quả vào ô Nạp kết quả bên cạnh.",
        "char_count": len(prompt_text),
        "included_files": included_files,
        "gate_ready": gate_ok,
        "missing_gates": missing,
    }


def _check_eval_not_locked(root: Path, rel_target: str) -> None:
    manifest_p = root / ".locks" / "eval_manifest.json"
    if not manifest_p.is_file():
        return
    try:
        manifest = json.loads(manifest_p.read_text(encoding="utf-8"))
        locked_files = manifest.get("files") or {}
        if rel_target in locked_files:
            raise ValueError(f"Tệp đang bị khóa bởi eval_guard: {rel_target}")
    except ValueError:
        raise
    except OSError:
        return


def import_external_result(
    root: Path,
    *,
    target: str,
    content: str,
    mode: str = "replace",
    source_label: str = "chatgpt-web",
) -> dict[str, Any]:
    """Safely save pasted external reasoning/draft into project artifact and run verification checks."""
    clean_target = target.strip().replace("\\", "/")
    if clean_target not in ALLOWED_IMPORT_PATHS:
        raise ValueError(f"Đích lưu không được phép: {clean_target}")
    write_mode = (mode or "replace").strip().lower()
    if write_mode not in ("replace", "append"):
        raise ValueError(f"Chế độ ghi không hợp lệ: {write_mode}")
    body = str(content or "").strip()
    if not body:
        raise ValueError("Nội dung cần nạp không được để trống.")
    if len(body) > 400_000:
        raise ValueError("Nội dung nạp vượt quá giới hạn 400.000 ký tự.")

    _check_eval_not_locked(root, clean_target)
    resolved_root = root.resolve()
    dest = (resolved_root / clean_target).resolve()
    if not dest.is_relative_to(resolved_root):
        raise ValueError("Đường dẫn đích nằm ngoài dự án.")

    if write_mode == "append" and dest.is_file():
        existing = dest.read_text(encoding="utf-8", errors="replace").rstrip()
        final_text = f"{existing}\n\n{body}\n" if existing else f"{body}\n"
    else:
        final_text = f"{body}\n"

    atomic_write_text(dest, final_text)

    grounding: dict[str, Any] | None = None
    if clean_target != ".locks/next_prompt.md":
        grounding = check_doc_grounding(dest, root)

    review_check: dict[str, Any] | None = None
    state = load_state(root)
    audit_mode = resolve_audit_mode(state)
    if clean_target.endswith("_critic.md") or clean_target == "method/critic_review.md":
        parsed = parse_review(final_text)
        if parsed is None:
            review_check = {"structured": False, "verdict": "NO-GO", "errors": ["Chưa có block JSON scores D1-D6 hợp lệ (chỉ văn bản thô không tự mở khóa critic_gate)."]}
        else:
            verdict, errors = assess_review(parsed, mode=audit_mode)
            review_check = {"structured": True, "verdict": verdict, "errors": errors}

    stage = str(state.get("stage") or "intake")
    gate_ready, missing_gates = check_stage_exit_gate(root, stage, audit_mode=audit_mode)
    emit_event(
        root,
        agent=STAGE_ROLE_MAP.get(stage, "coordinator"),
        event_type="ExternalImport",
        status="DONE",
        task=f"Nạp kết quả -> {clean_target}",
        tool="WebComposer",
        detail=f"mode={write_mode}, grounded_flags={grounding['flagged_count'] if grounding else 0}",
        source="composer",
        trace={
            "kind": "comm",
            "ev": "ExternalImport",
            "direction": "import",
            "from_agent": source_label[:48] or "chatgpt-web",
            "to_agent": STAGE_ROLE_MAP.get(stage, "coordinator"),
            "tool": "WebComposer",
            "title": f"Nạp kết quả ({write_mode}) -> {clean_target}",
            "body": body[:2400],
        },
    )
    return {
        "ok": True,
        "target": clean_target,
        "mode": write_mode,
        "bytes_written": len(final_text.encode("utf-8")),
        "grounding": grounding,
        "review_check": review_check,
        "stage": stage,
        "audit_mode": audit_mode,
        "gate_ready": gate_ready,
        "missing_gates": missing_gates,
        "message": f"Đã lưu vào {clean_target}.",
    }


def update_project_brief(root: Path, updates: dict[str, Any]) -> dict[str, Any]:
    """Update editable project intake fields & audit mode safely without bypassing stage gates."""
    filtered: dict[str, Any] = {}
    for k, v in updates.items():
        if k not in EDITABLE_BRIEF_KEYS or v is None:
            continue
        val = str(v).strip()
        if k == "direction" and val not in ("maximize", "minimize"):
            raise ValueError("direction phải là maximize hoặc minimize.")
        if k == "audit_mode" and val not in ("fast", "strict"):
            raise ValueError("audit_mode phải là fast hoặc strict.")
        filtered[k] = val
    if not filtered:
        raise ValueError("Không có trường đề bài hợp lệ để cập nhật.")
    new_state = update_state(root, filtered)
    emit_event(
        root,
        agent="coordinator",
        event_type="BriefUpdate",
        status="IDLE",
        task=f"Cập nhật cấu hình ({', '.join(sorted(filtered))})",
        detail=f"audit={new_state.get('audit_mode')} metric={new_state.get('target_metric')}",
        source="composer",
    )
    return new_state


def composer_overview(
    active_root: Path,
    lab_root: Path,
    *,
    target_brain: str = "chatgpt",
    user_request: str = "",
) -> dict[str, Any]:
    """Return project list, editable state, prompt packet, and allowed import targets for the dashboard."""
    state = load_state(active_root)
    stage = str(state.get("stage") or "intake")
    mode = resolve_audit_mode(state)
    gate_ready, missing_gates = check_stage_exit_gate(active_root, stage, audit_mode=mode)
    packet = build_composer_prompt(active_root, lab_root, target_brain=target_brain, user_request=user_request)
    projects = list_projects(lab_root)
    active_slug = next((p["slug"] for p in projects if p.get("active")), "default")
    return {
        "active_slug": active_slug,
        "active_root": str(active_root),
        "lab_root": str(lab_root),
        "projects": projects,
        "state": state,
        "gate_ready": gate_ready,
        "missing_gates": missing_gates,
        "import_targets": list(IMPORT_TARGETS),
        "suggested_import_target": STAGE_DEFAULT_TARGET.get(stage, "findings.md"),
        "prompt_packet": packet,
    }


def handle_composer_post(active_root: Path, lab_root: Path, body: dict[str, Any]) -> dict[str, Any]:
    """Dispatch POST /api/composer operations cleanly with explicit validation."""
    op = str(body.get("op") or "").strip()
    if op == "create_project":
        slug = str(body.get("slug") or "").strip()
        proj_dir = init_project(
            lab_root,
            slug,
            topic=str(body.get("topic") or "").strip(),
            seed_paper=str(body.get("seed_paper") or "").strip(),
            target_metric=str(body.get("target_metric") or "").strip(),
            direction=str(body.get("direction") or "maximize").strip() or "maximize",
            audit_mode=str(body.get("audit_mode") or "strict").strip() or "strict",
            switch=True,
        )
        return {
            "ok": True,
            "op": op,
            "active_slug": proj_dir.name,
            "message": f"Đã tạo và chuyển sang dự án projects/{proj_dir.name}.",
        }
    if op == "switch_project":
        slug = str(body.get("slug") or "default").strip()
        target_dir = switch_project(lab_root, slug)
        resolved_slug = "default" if target_dir.resolve() == lab_root.resolve() else target_dir.name
        return {
            "ok": True,
            "op": op,
            "active_slug": resolved_slug,
            "message": f"Đã chuyển dự án đang làm việc sang {resolved_slug}.",
        }
    if op == "update_brief":
        new_state = update_project_brief(active_root, body)
        ok, missing = check_stage_exit_gate(active_root, str(new_state.get("stage") or "intake"), audit_mode=new_state.get("audit_mode"))
        return {
            "ok": True,
            "op": op,
            "state": new_state,
            "gate_ready": ok,
            "missing_gates": missing,
            "message": "Đã lưu đề bài và cấu hình nghiên cứu.",
        }
    if op == "pack_prompt":
        brain = str(body.get("target_brain") or "chatgpt").strip().lower()
        req = str(body.get("user_request") or "")
        packet = build_composer_prompt(
            active_root,
            lab_root,
            target_brain=brain,
            user_request=req,
            include_artifacts=bool(body.get("include_artifacts", True)),
        )
        saved_handoff = False
        if body.get("save_to_handoff"):
            atomic_write_text(active_root / ".locks" / "next_prompt.md", packet["prompt"] + "\n")
            saved_handoff = True
            emit_event(
                active_root,
                agent=packet["role"],
                event_type="StageDispatch",
                status="RUNNING",
                task=f"Đóng gói prompt -> {brain}",
                tool="WebComposer",
                detail=f"{packet['char_count']} ký tự",
                source="composer",
                trace={
                    "kind": "comm",
                    "ev": "StageDispatch",
                    "direction": "dispatch",
                    "from_agent": "coordinator",
                    "to_agent": packet["role"] if brain != "antigravity" else "antigravity",
                    "tool": "WebComposer",
                    "title": f"Đóng gói bàn giao -> {brain}",
                    "body": packet["prompt"][:2400],
                },
            )
        return {"ok": True, "op": op, "packet": packet, "saved_handoff": saved_handoff}
    if op == "import_result":
        return import_external_result(
            active_root,
            target=str(body.get("target") or ""),
            content=str(body.get("content") or ""),
            mode=str(body.get("mode") or "replace"),
            source_label=str(body.get("source_label") or "chatgpt-web"),
        )
    if op == "advance_stage":
        passed, stage_after, missing = advance_stage(active_root)
        return {
            "ok": passed,
            "op": op,
            "stage": stage_after,
            "missing_gates": missing,
            "message": (
                f"Đã chuyển sang pha {stage_after}."
                if passed
                else "Chưa thể chuyển pha vì còn thiếu điều kiện kiểm chứng: " + "; ".join(missing)
            ),
        }
    raise ValueError(f"Thao tác Composer không hỗ trợ: {op}")
