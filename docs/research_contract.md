# Hợp đồng nghiên cứu dùng chung

Đọc phần đúng với công việc hiện tại. Đây là hợp đồng phối hợp và kiểm tra cấu trúc; không thay thế người phản biện hiểu nội dung, sandbox hệ điều hành hay kiểm định thống kê.

## Phiên làm việc và quyền điều phối

- Đọc `orchestrator.py status`, `findings.md` và tra kinh nghiệm đúng chủ đề trước khi làm.
- Agent do controller gọi chỉ tạo artifact, trả `READY` hoặc `BLOCKED` cùng đường dẫn và điểm chưa biết. Không gọi `advance`, `pivot`, `state init`, hoặc sửa `stage`/`gate_decision`.
- Controller kiểm tra cổng và trạng thái lại trước mỗi lần chuyển pha. Các điểm duyệt người dùng vẫn do controller giữ. Chạy tay chỉ chuyển pha khi đang làm vai trò controller và được giao việc đó.
- Dùng công cụ thật; nếu thiếu, ghi công cụ, thao tác thất bại và cách tiếp tục. Không biến thiếu công cụ thành hoàn tất. Heartbeat tiến trình không chứng minh agent đang tiến bộ.
- Backend và model là hai cấu hình riêng. Frontmatter vai trò không xác nhận model thực tế, quota hay chi phí. Nếu chưa có thông tin runtime, ghi `unknown`.
- Với CLI native, có thể đặt `CV_LAB_MODEL_CLAUDE` hoặc `CV_LAB_MODEL_CODEX` để controller truyền `--model` thật. Không đặt thì kế thừa cấu hình CLI. Custom runner tự xử lý model; Antigravity kế thừa cấu hình riêng, không đoán flag của CLI chưa có trên máy.

## Claim và bằng chứng

- Tách `hypothesis`, `prior_fact`, `observation`, `result`, `definition`, `configuration`. Trạng thái: `unverified`, `supported`, `refuted`, `inconclusive`.
- `knowledge.py lookup` giúp chọn chỗ đọc; tuổi cache không chứng minh đúng. Mở lại trang gốc/đoạn trích khi kiểm tra claim. Nguồn thiếu ngày không được coi là mới.
- `verify-claim --online` là tìm kiếm từ khóa. `RELATED_WORK_FOUND` không chứng minh trùng ý tưởng; không tìm thấy không chứng minh mới. Không đòi nhiều API cho mọi câu hỏi: chọn nguồn độc lập phù hợp, ghi phạm vi và giới hạn tìm kiếm.
- `add-fact` mặc định lưu ứng viên `unverified`, kể cả khi có URL. Hàm Python cũ `add_verified_fact` giữ tên để tương thích, không còn tự xác nhận.
- Để dùng `--status supported|refuted --evidence evidence.json`, cung cấp mảng attestations như dưới. Reviewer chịu trách nhiệm đối chiếu nội dung; code chỉ kiểm đường dẫn, hash và đoạn trích tồn tại. Với PDF, lưu bản trích text và locator trang/phương trình.

```json
[{"artifact":"literature/papers/source.txt","sha256":"<SHA256 của tệp>","locator":"p.4, Eq.3","quote":"<đoạn trích nguyên văn>","reviewer":"<người/agent đã đối chiếu>"}]
```

Ghi registry `method/claims.json`; dùng `[CLAIM:C1]` cạnh đúng statement trong tài liệu:

```json
{"claims":[{"id":"C1","kind":"hypothesis","status":"unverified","statement":"Thay đổi X có thể cải thiện Y trong điều kiện Z.","falsification":{"metric":"val_score","comparison":"baseline, cùng seed và budget","failure_rule":"<ngưỡng bác bỏ đã chốt trước khi chạy>"}}]}
```

`supported/refuted` cần trường `evidence` chứa mảng attestations. `[SELF-GENERATED]`/`[HYPOTHESIS]` được giữ dưới dạng giả thuyết có tiêu chí bác bỏ; không cần giả một nguồn để hợp thức hóa. `[SOURCE:path]` phải trỏ tệp thật, `[VERIFIED-RUN:run_id]` phải trỏ run thành công. Các nhãn không tự chứng minh kết luận. `check-doc` là lint cấu trúc/heuristic, có thể bỏ sót claim diễn đạt khác; reviewer vẫn phải đọc toàn bộ.

## Phản biện

Review method đánh giá kế hoạch và tính hợp lệ; không đòi kết quả thực nghiệm trước baseline. Review paper đánh giá kết quả, phạm vi và bằng chứng thực tế. Critic không sửa hộ artifact đang chấm.

Gửi Markdown kèm một JSON fenced block có `scores`, `issues`, `recommendation`. D1: gap/bằng chứng; D2: khả năng bác bỏ; D3: phạm vi/giả thiết; D4: lập luận/toán; D5: khả thi/tái lập; D6: kế hoạch hoặc kết quả thực nghiệm theo pha.

```json
{"scores":{"D1":4,"D2":4,"D3":4,"D4":4,"D5":4,"D6":4},"issues":[],"recommendation":"GO"}
```

Điểm ví dụ không phải điểm mặc định. Mỗi issue có `severity` (`critical|major|minor|suggestion`), `evidence_span` (đường dẫn/mục và trích dẫn, hoặc nêu artifact thiếu), `fix`, `resolved`. Không tự đánh dấu đã sửa khi chưa kiểm lại. Strict cần đủ sáu điểm hữu hạn trong [1,5], mỗi điểm >=3, trung bình >=3.8; fast vẫn cần D4>=3. Cả hai chặn critical/major chưa giải quyết. Controller lưu `critic_review.json` với hash đầu vào và phán quyết tính lại. Sửa đầu vào làm review hết hiệu lực; dòng GO hoặc cờ state đơn lẻ không mở cổng.

Review thủ công: `orchestrator.py debate --target method|paper|gap --critic-backend prompt --proposer-backend prompt`; đọc prompt được xuất, điền đúng round file rồi chạy lại. Không sửa `critic_review.json` để vượt cổng.

## Thực nghiệm và xác nhận

- Trước train dài: sanity trên batch nhỏ, dữ liệu/split, gradient, dtype thực tế; khóa eval bằng `eval_guard.py lock <paths>`. Không tune trên test. Eval guard kiểm bytes các tệp đã liệt kê; cần đưa cả config/split quan trọng vào danh sách khóa.
- Chạy mọi train/benchmark thật qua `exp_runner.py`. `--fair-budget` yêu cầu đủ `params_m`, `flops_g`, `epochs` hữu hạn dương ở cả baseline/candidate và không quá 1.05 lần baseline (hoặc cap explicit cho lượt chạy). Đây là số đo do chương trình báo, chưa tự đo FLOPs, chưa tự đảm bảo cùng optimizer/backbone/augmentation. Reviewer đối chiếu config.
- Lượt khám phá mặc định là `exploratory`. Chọn seed, metric, direction, giả thuyết, dataset/split trước xác nhận. Dùng script có tệp nguồn, không chỉ lệnh inline, để lưu danh tính code.
- Xác nhận dùng `--protocol <json> --seeds 0,1,2 --require-eval-lock --fair-budget`. Protocol được sao chép và hash trước khi chạy. Candidate phải ghi ID baseline đã chạy với cùng metric/seed/dataset/split/eval. Ví dụ:

```json
{"purpose":"confirmatory","hypothesis_id":"C1","dataset":"dataset-v1","split":"validation-v1","metric_key":"val_score","direction":"maximize","seeds":[0,1,2],"baseline_run_id":"<run ID baseline>"}
```

Baseline dùng cùng protocol, bỏ `baseline_run_id`, chạy `--baseline`. Giữ thứ tự seed giống nhau. Ghi rõ config/budget/hardware ngoài các trường tối thiểu. Chốt phương pháp thống kê, practical threshold và xử lý multiple comparisons trong proposal; >=2 seed là điều kiện cấu trúc tối thiểu, không bảo đảm đủ lực thống kê.

`hypothesis_id` phải có trong claims registry. Runner lưu statement và falsification vào `hypothesis_snapshot` trước khi chạy; sửa các trường đó sau run làm xác nhận của winner hết hiệu lực. Tạo ID giả thuyết mới cho diễn giải khám phá sau kết quả.

- `best_run_id` trỏ chính xác kết quả đang báo cáo. `multi_seed_verified` chỉ là giá trị tương thích được tính từ run đó. Baseline nhiều seed không xác nhận candidate một seed. Winner mới chưa xác nhận làm trạng thái trở về false. Khi xác nhận cùng code của winner khám phá, dùng mean mới kể cả thấp hơn điểm khám phá.
- `KEEP` hiện chọn theo metric tốt hơn; hòa điểm là `DISCARD_NO_GAIN`. Đánh giá đơn giản/chi phí/noise là review khoa học riêng, không tuyên bố runner tự kiểm tương đương thống kê.
- Không xóa run thất bại, sửa metrics đã lưu, chọn seed sau kết quả hay chỉnh giả thuyết cũ thành “đã dự đoán”. Ghi quan sát, nguyên nhân giả định và phép thử phân biệt; nếu chưa biết nguyên nhân, ghi chưa biết. Chỉ land/prune nhánh khi đã lưu đầy đủ bằng chứng và được giao quản lý nhánh.

## Paper, bảng và hình

- Strict mặc định theo `audit_mode`: kiểm exact best run, eval lock, review paper còn hiệu lực, claim và từng ô bảng. Fast chỉ là kiểm sơ bộ, không đủ chốt paper.
- Trong `tabular`, đánh dấu mỗi hàng có số bằng comment `% labrow:<id>` trên dòng trước hàng. `paper/table_sources.json` ánh xạ nhãn hàng nguyên văn, experiment, dataset/split và từng số của từng cột (cột bắt đầu từ 0). Cả hàng có `\cite` vẫn phải có nguồn.

```json
{"rows":{"ours":{"label":"Ours","experiment":"method_x","dataset":"dataset-v1","split":"validation-v1","cells":[{"column":1,"values":[{"run_id":"<id>","metric_key":"val_score","scale":100,"decimals":1}]}]}}}
```

Ô mean ± std cần hai value sources, key mean và key `_std`. Giá trị so theo làm tròn và scale khai báo, không dò trùng một số bất kỳ trong kho. Số ngoài nghiên cứu dùng `{ "display":"42.0", "evidence":<attestation> }`; đối chiếu đúng bảng/dataset/protocol nguồn và reviewer chịu trách nhiệm entailment. Tránh numeric column index trong header nếu không có nguồn; parser hỗ trợ `tabular` đơn giản, cấu trúc LaTeX khác cần mở rộng checker và test trước khi chốt.

- `paper_audit.py --emit-vlm-prompt` chỉ xuất yêu cầu, không gọi VLM hoặc hoàn tất audit. Thực sự xem hình rồi lưu `paper/figure_review.json` với `figures` là mảng `{artifact,sha256,reviewer,status:"pass",issues:[]}`. Kiểm trục/đơn vị/error bars/legend/chồng chữ/caption/nguồn số. Sửa hình phải xem và xác nhận lại. Magic header chỉ kiểm dạng tệp, không chứng minh ảnh render đúng.
- Viết Limitations; tách confirmatory/exploratory và kết quả âm. Không chuyển tương quan thành nhân quả hay đo thực nghiệm thành định lý.

## Kết thúc phiên

Ghi `findings.md`, `research_log.md`: việc đã làm, artifact, checks, lỗi còn lại, bước tiếp theo. Chạy `status`; chỉ controller mới chuyển pha khi cổng và quyền duyệt phù hợp. Không nâng pha nghiên cứu chỉ vì vừa sửa harness/prompt. Dùng `report-html` khi cần bàn giao cho người đọc.
