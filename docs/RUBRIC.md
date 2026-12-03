# Rubric — Lab 19

**100 điểm chính**, bonus stretch tối đa +5, tách riêng khỏi điểm chính. TA đối chiếu test, code, bằng chứng và giải thích tại lớp; số test xanh không được quy đổi thành các phần điểm bằng nhau. Báo cáo dẫn bằng chứng cho từng tiêu chí, không có điểm báo cáo cộng riêng.

| Tiêu chí | Điểm | Bằng chứng và điều kiện |
|---|---:|---|
| CP1 / M1 — Time Travel và Run Manifest | 25 | `build_run_manifest, run_time_travel_proof`; log test M1, code/commit và báo cáo. Đọc được 1.5% ở snapshot cũ và 2.0% ở latest; current snapshot vẫn là v2. |
| CP2 / M2 — Direct Path và Catalog | 10 | `run_direct_vs_catalog_drill`; log test M2, code/commit và báo cáo. Direct path đọc 8 dòng và từ chối ghi; catalog ghi được dòng thứ 9, snapshot tiến lên. |
| CP3 / M3 — Delete-But-Still-There | 25 | `run_delete_but_still_there_drill`; log test M3, code/commit và báo cáo. Sau delete: latest không có chunk, snapshot cũ và file vẫn còn. Sau expire: API qua catalog không đọc snapshot cũ. Sau cleanup: file thu hồi không còn. |
| CP4 / M4 — Hash-Keyed Incremental Re-Embed | 25 | `reembed_incremental`; log test M4, code/commit và báo cáo. Số lần gọi lần lượt là 8, 2 và 8; tổng 18 hàng vector, đồng thời có 64d và 128d. |
| CP5 / M5 — Partition Pruning | 15 | `run_partition_pruning_drill`; log test M5, code/commit và báo cáo. Plan có 4 file, bỏ qua ít nhất 2 file và trả đúng CHUNK-COD-01A, CHUNK-COD-01B. |
| **Tổng điểm chính** | **100** | Hoàn thành và giải thích đủ năm milestone. |

## Điều kiện đạt và mất điểm

Đạt bài khi ít nhất 75/100 điểm chính và M1, M3 và M4 đạt đầy đủ tiêu chí tương ứng. Bonus không thay thế điều kiện bắt buộc.
Thiếu hoặc sai hành vi/bằng chứng của tiêu chí nào thì không đạt phần điểm tương ứng; TA ghi rõ lý do. Log do chạy thật tạo ra; không hard-code output để qua test. Sửa engine, raw-data hoặc bộ test làm kết quả không còn hợp lệ để chấm; khôi phục bản được cấp và chạy lại, báo TA nếu phát hiện lỗi hạ tầng. Sao chép, làm thay và số liệu giả xử lý theo [docs/RULES.md](RULES.md) và quy định lớp.

## Stretch và điểm cộng

S1 v2→v3: +5 khi cả hai test stretch đạt và giải thích được snapshot, row ID, sidecar xóa; ghi riêng dạng điểm chính/100 + bonus/5. Điểm CP5 được chuẩn hóa thành 15 để core đủ 100; stretch không còn nằm trong tổng điểm chính như bản gốc.
Không tính phát biểu, giơ tay hay pitching thành điểm bonus của lab. Mức bonus của bài không vượt giới hạn +10 trong quy ước chung.

## Điều kiện FROZEN của Lab 19

Sửa file khóa trong lab/config/FROZEN.sha256 hoặc sửa manifest để làm thay đổi phép đo/kiểm/chấm bị **0 điểm toàn bài**. Trước khi nộp chạy `python lab/tools/check_frozen.py`; pytest tự dừng nếu phát hiện thay đổi. TA phải đối chiếu bản phát hành tin cậy theo [docs/RULES.md](RULES.md). Việc kiểm hash không cộng điểm và không thay đổi tổng 100 điểm hoặc phần bonus của bài.
