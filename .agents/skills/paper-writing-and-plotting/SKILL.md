---
name: paper-writing-and-plotting
description: Chuẩn viết paper Top ML Venues (NeurIPS/ICML/ICLR/CVPR) và vẽ biểu đồ học thuật từ Orchestra ml-paper-writing + academic-plotting + ara-rigor-reviewer.
---

# Academic Paper Writing & Plotting

Rút gọn thực chiến từ **`ml-paper-writing`**, **`academic-plotting`** và **`ara-rigor-reviewer`** (`python bin/skill_bridge.py route paper_writing`).

## 1. Cấu trúc & Triết lý Viết (Nanda · Farquhar · Gopen & Swan · Lipton)
- **What / Why / So What (Neel Nanda):** Cả paper xoay quanh 1–3 claim cốt lõi rõ ràng. Dành thời gian ngang nhau cho **Abstract – Introduction – Figures – phần còn lại** (đa số reviewer quyết định trước khi đọc hết Methods).
- **Abstract 5 câu (Sebastian Farquhar):**
  1. Đạt được gì (*We introduce / prove / demonstrate...*)
  2. Tại sao bài toán khó & quan trọng
  3. Giải pháp cốt lõi (kèm keyword chuyên ngành)
  4. Bằng chứng đối chứng chính
  5. Con số ấn tượng nhất (khớp `metrics.json`)
  *(Xóa ngay câu mở sáo rỗng kiểu "In recent years, deep learning has achieved remarkable success...")*
- **Câu văn rõ ràng (Gopen & Swan + Perez + Lipton):**
  - Đặt chủ ngữ và động từ sát nhau; đặt ý quan trọng ở cuối câu (*stress position*).
  - Dùng động từ chủ động thay danh từ hóa (*"We analyzed"* thay vì *"We performed an analysis"*).
  - Xóa từ đệm (*actually, very, basically, essentially*); tránh nói nước đôi (*may, can*) khi đã có thực nghiệm; thống nhất 1 thuật ngữ cho 1 khái niệm (Steinhardt).
- **Related Work theo phương pháp:** So sánh giả thiết & cơ chế theo từng trường phái, không liệt kê từng bài rời rạc.
- **Limitations (Bắt buộc):** Thừa nhận trung thực giới hạn giả thiết, compute overhead và trường hợp thất bại.

## 2. Biểu đồ Chuẩn Xuất Bản (`academic-plotting`)
- **Data Charts (matplotlib):** Dùng `python bin/plot_results.py` để xuất đồng thời vector **PDF** + **PNG 300 DPI** với bảng màu thân thiện mù màu (`Ocean Dusk` / `Okabe-Ito`), bỏ top/right spines, kèm `paper/figures/manifest.json`.
- **Architecture Diagram (Figure 1):** Chạy `python bin/plot_results.py --diagram-prompt method/proposal.md` để sinh prompt 6 phần (Framing, Visual Style A/B/C/D, Color Palette, Layout, Connections, Constraints) tạo ảnh kiến trúc.

## 3. Template Hội nghị & Kiểm định Pre-Submission
- Cài template chính thức (`neurips2025`, `icml2026`, `iclr2026`, `aaai2026`, `acl`, `colm2025`):
  `python bin/skill_bridge.py use-template <venue>`
- Kiểm định đầy đủ 6 chiều epistemic (`D1–D6` của `ara-rigor-reviewer`) + xác minh code:
  1. `python bin/lit_fetch.py verify-bib --check-tex paper/main.tex`
  2. `python bin/paper_audit.py --emit-vlm-prompt` (thêm `--compile` nếu có `pdflatex`/`tectonic`).
