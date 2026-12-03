# Bài tập — Lab 19

**Bài cá nhân.** Điểm, bonus và điều kiện đạt chỉ quy định tại [docs/RUBRIC.md](RUBRIC.md). Hướng dẫn triển khai ở [student_guide.md](student_guide.md); checkpoint ở [docs/CHECKPOINTS.md](CHECKPOINTS.md). Thực hiện từ root repo, không tạo thêm tầng 02-lab.

## Bài 1 — Time Travel và Run Manifest

**Đầu ra:** `build_run_manifest, run_time_travel_proof` trong lab/src/template.py.

Snapshot xác định một phiên bản dữ liệu. Run manifest ghim snapshot cùng model, dimension, prompt và index để truy lại đầu vào của một lượt chạy. Đọc snapshot cũ là time travel; thao tác đọc đó không thay đổi con trỏ snapshot hiện tại.

1. Đọc dữ liệu và contract hàm trong template trước khi sửa.
2. Nạp corpus v1, ghi manifest, cập nhật v2 rồi đọc lại snapshot đã ghim từ manifest trên đĩa.
3. Chạy `python lab/tools/test_lab.py lab/tests/autograder -k m1 -q`, ghi kết quả và giải thích vào báo cáo.

**Hoàn thành khi:** Đọc được 1.5% ở snapshot cũ và 2.0% ở latest; current snapshot vẫn là v2.


## Bài 2 — Direct Path và Catalog

**Đầu ra:** `run_direct_vs_catalog_drill` trong lab/src/template.py.

DirectPathTableReader của lab chỉ đọc metadata. Catalog quản lý con trỏ đến metadata mới và kiểm phiên bản trước khi commit. Engine dùng file metadata riêng cho từng lần thử, khóa writer cục bộ và thay catalog bằng os.replace; đây là cơ chế mô phỏng trên filesystem cục bộ.

1. Đọc dữ liệu và contract hàm trong template trước khi sửa.
2. Đọc trực tiếp, thử ghi trực tiếp và ghi thêm một chunk qua catalog.
3. Chạy `python lab/tools/test_lab.py lab/tests/autograder -k m2 -q`, ghi kết quả và giải thích vào báo cáo.

**Hoàn thành khi:** Direct path đọc 8 dòng và từ chối ghi; catalog ghi được dòng thứ 9, snapshot tiến lên.


## Bài 3 — Delete-But-Still-There

**Đầu ra:** `run_delete_but_still_there_drill` trong lab/src/template.py.

Xóa logic làm dòng biến mất khỏi snapshot mới nhưng snapshot cũ vẫn có thể tham chiếu file gốc. Expire loại snapshot khỏi metadata hiện hành; remove_orphan_files mới xóa file không còn được snapshot sống nào tham chiếu. Trong bài này, chunk thu hồi được ghi ở file riêng để quan sát ba bước.

1. Đọc dữ liệu và contract hàm trong template trước khi sửa.
2. Kiểm tra latest, snapshot cũ và file vật lý trước/sau logical delete, expire và cleanup.
3. Chạy `python lab/tools/test_lab.py lab/tests/autograder -k m3 -q`, ghi kết quả và giải thích vào báo cáo.

**Hoàn thành khi:** Sau delete: latest không có chunk, snapshot cũ và file vẫn còn. Sau expire: API qua catalog không đọc snapshot cũ. Sau cleanup: file thu hồi không còn.


## Bài 4 — Hash-Keyed Incremental Re-Embed

**Đầu ra:** `reembed_incremental` trong lab/src/template.py.

Khóa (chunk_hash, model_id, dimension) cho biết một vector đã được tính cho nội dung và cấu hình nào. Giữ các hàng vector cũ cho phép tồn tại song song hai dimension khi cutover. Embedder của bài tạo vector xác định từ hash để kiểm số lần gọi, không tải model Qwen hay tạo embedding ngữ nghĩa.

1. Đọc dữ liệu và contract hàm trong template trước khi sửa.
2. Nhúng corpus v1 ở 64d, cập nhật v2 ở 64d rồi chuyển sang 128d; giữ dữ liệu vector cũ.
3. Chạy `python lab/tools/test_lab.py lab/tests/autograder -k m4 -q`, ghi kết quả và giải thích vào báo cáo.

**Hoàn thành khi:** Số lần gọi lần lượt là 8, 2 và 8; tổng 18 hàng vector, đồng thời có 64d và 128d.


## Bài 5 — Partition Pruning

**Đầu ra:** `run_partition_pruning_drill` trong lab/src/template.py.

Partition summary giúp bỏ qua file chắc chắn không phù hợp trước khi đọc dữ liệu. Trong lab, bucket dùng hash ổn định MD5 và truncate lấy tiền tố để quan sát cơ chế pruning. Đây không phải implementation bucket tương thích Iceberg production.

1. Đọc dữ liệu và contract hàm trong template trước khi sửa.
2. Tạo bốn file theo bưu cục; giải thích plan khi lọc HN-CG và vùng HN.
3. Chạy `python lab/tools/test_lab.py lab/tests/autograder -k m5 -q`, ghi kết quả và giải thích vào báo cáo.

**Hoàn thành khi:** Plan có 4 file, bỏ qua ít nhất 2 file và trả đúng CHUNK-COD-01A, CHUNK-COD-01B.

## Stretch S1 — Tùy chọn

Hoàn thiện TODO7 để mô phỏng nâng v2→v3, xóa một chunk và đọc được snapshot 8/7 dòng. Chạy `python lab/tools/test_lab.py lab/tests/autograder -m stretch -q`. Bonus +5 nằm ngoài 100 điểm core.
