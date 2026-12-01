---
name: paper-writing-and-plotting
description: Chuẩn viết paper Top ML Venues (NeurIPS/ICML/ICLR/CVPR), chống bịa số/anti-HARKing, vẽ biểu đồ matplotlib chuẩn xuất bản và kiểm tra hình VLM (AI-Scientist-v2) + ara-rigor-reviewer.
---

# Academic Paper Writing & Visual Audit

Rút gọn thực chiến từ **`ml-paper-writing`**, **`academic-plotting`**, **`ara-rigor-reviewer`** (`python bin/skill_bridge.py route paper_writing`) và quy trình VLM Figure Review của **`AI-Scientist-v2`**.

## 1. Liêm Chính Khoa Học & Chống Biến Tấu Hậu Kiểm
- **100% Grounded Numbers:** Mọi con số trong text, bảng LaTeX và biểu đồ PHẢI trích trực tiếp từ `experiments/trajectory.jsonl` và `experiments/*/metrics.json` (kèm `mean ± std` khi có multi-seed). Tuyệt đối không làm tròn thiên vị hay bỏ sót ablation âm.
- **Anti-HARKing & Scope Calibration (`D3`):** Phân biệt rõ kết quả xác minh **Confirmatory** với quan sát **Exploratory**; không phóng đại phạm vi vượt quá dataset/compute đã chạy.
- **Zero Citation & Claim Hallucination:** Chỉ dùng `\cite{key}` có trong `literature/references.bib` (đã qua `verify-bib`) và phát biểu nền đã kiểm chứng nguồn qua `knowledge.py`.
- **Limitations (Bắt buộc):** Trình bày trung thực giới hạn giả thiết, chi phí compute/latency và trường hợp phương pháp thất bại.

## 2. Cấu Trúc & Văn Phong Chuẩn Top Venues (`Nanda · Farquhar · Gopen & Swan · Lipton`)
- **What / Why / So What (Neel Nanda):** Toàn bài xoay quanh 1–3 claim cốt lõi có isolating ablation chứng minh. Dành công sức ngang nhau cho **Abstract – Introduction – Figures – phần còn lại**.
- **Abstract 5 câu (Sebastian Farquhar):** (1) Đạt được gì → (2) Tại sao khó & quan trọng → (3) Cơ chế cốt lõi → (4) Bằng chứng đối chứng → (5) Con số ấn tượng nhất. **Xóa ngay** câu mở đầu sáo rỗng (*"In recent years..."*) và từ ngữ AI sáo (*delve, groundbreaking, remarkable*).
- **Rõ ràng chuẩn xác (Gopen & Swan + Perez + Steinhardt):** Chủ ngữ–động từ sát nhau; ý chính ở cuối câu (*stress position*); động từ chủ động; bỏ từ đệm (*actually, very, basically*); thống nhất 1 ký hiệu toán học toàn bài; Related Work viết theo trường phái phương pháp.

## 3. Biểu Đồ & VLM Figure Audit (`academic-plotting` + `AI-Scientist-v2`)
- **Data Charts:** Chạy `python bin/plot_results.py` để xuất vector **PDF** + **PNG 300 DPI** (màu thân thiện mù màu `Ocean Dusk` / `Okabe-Ito`, bỏ top/right spines, kèm `paper/figures/manifest.json`).
- **Architecture Diagram (Figure 1):** `python bin/plot_results.py --diagram-prompt method/proposal.md` sinh prompt 6 phần chuẩn.
- **VLM Visual Review Checklist (`AI-Scientist-v2`):** Chạy `python bin/paper_audit.py --emit-vlm-prompt` rồi để **Antigravity** soi từng file `paper/figures/*.png` kiểm:
  1. Đủ nhãn trục X/Y, đơn vị, tiêu đề và kích thước chữ dễ đọc ở cỡ in 2 cột.
  2. Không có chữ bị cắt viền, chồng chéo, hay hộp legend che đường cong dữ liệu.
  3. Đường cong, cột và error bars (`± std`) khớp đúng với `metrics.json` và caption tự giải thích được hình.

## 4. Template & Cổng Kiểm Định Pre-Submission (`strict` mode)
- Cài template chính thức (`neurips2025`, `icml2026`, `iclr2026`, `aaai2026`, `acl`, `colm2025`):
  `python bin/skill_bridge.py use-template <venue>`
- Chạy lần lượt 3 cổng tới khi sạch hoàn toàn:
  1. `python bin/lit_fetch.py verify-bib --check-tex paper/main.tex`
  2. `python bin/knowledge.py check-doc paper/main.tex`
  3. `python bin/paper_audit.py` (thêm `--compile` nếu máy có `pdflatex`/`tectonic`) → bắt buộc `Verdict: PASS`.
