# Checkpoints — Lab 19

**Bài cá nhân.** Thực hiện từ root repo; đi theo CP0 rồi CP1–CP5. Quỹ thời gian: 2 phút setup + 95 phút core + 13 phút tự kiểm = 110 phút. Chi tiết ở [hướng dẫn](student_guide.md).

## CP0 — Chuẩn bị môi trường (2 phút)

- **Mục tiêu:** chạy được starter trước khi sửa TODO.
- **Cần làm:** cài requirements, chạy `python lab/tools/check_frozen.py`, chạy `python lab/src/template.py`, đổi tên mẫu báo cáo.
- **Sản phẩm:** môi trường Python, thông tin học viên trong báo cáo.
- **Cần hiểu:** smoke chạy sạch không đồng nghĩa các hàm đã đúng.
- **Tự kiểm tra:** FROZEN OK; smoke không crash; pytest mặc định chọn bài học viên và báo các TODO chưa đạt.


## CP1 — Time Travel và Run Manifest (25 phút)

- **Mục tiêu:** Snapshot xác định một phiên bản dữ liệu. Run manifest ghim snapshot cùng model, dimension, prompt và index để truy lại đầu vào của một lượt chạy. Đọc snapshot cũ là time travel; thao tác đọc đó không thay đổi con trỏ snapshot hiện tại.
- **Cần làm:** sửa `build_run_manifest, run_time_travel_proof` trong `lab/src/template.py`. Nạp corpus v1, ghi manifest, cập nhật v2 rồi đọc lại snapshot đã ghim từ manifest trên đĩa.
- **Sản phẩm:** code và log kiểm tra M1; giải thích và đường dẫn bằng chứng trong báo cáo.
- **Cần hiểu:** Snapshot xác định một phiên bản dữ liệu. Run manifest ghim snapshot cùng model, dimension, prompt và index để truy lại đầu vào của một lượt chạy. Đọc snapshot cũ là time travel; thao tác đọc đó không thay đổi con trỏ snapshot hiện tại.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -k m1 -q`. Đọc được 1.5% ở snapshot cũ và 2.0% ở latest; current snapshot vẫn là v2.


## CP2 — Direct Path và Catalog (15 phút)

- **Mục tiêu:** DirectPathTableReader của lab chỉ đọc metadata. Catalog quản lý con trỏ đến metadata mới và kiểm phiên bản trước khi commit. Engine dùng file metadata riêng cho từng lần thử, khóa writer cục bộ và thay catalog bằng os.replace; đây là cơ chế mô phỏng trên filesystem cục bộ.
- **Cần làm:** sửa `run_direct_vs_catalog_drill` trong `lab/src/template.py`. Đọc trực tiếp, thử ghi trực tiếp và ghi thêm một chunk qua catalog.
- **Sản phẩm:** code và log kiểm tra M2; giải thích và đường dẫn bằng chứng trong báo cáo.
- **Cần hiểu:** DirectPathTableReader của lab chỉ đọc metadata. Catalog quản lý con trỏ đến metadata mới và kiểm phiên bản trước khi commit. Engine dùng file metadata riêng cho từng lần thử, khóa writer cục bộ và thay catalog bằng os.replace; đây là cơ chế mô phỏng trên filesystem cục bộ.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -k m2 -q`. Direct path đọc 8 dòng và từ chối ghi; catalog ghi được dòng thứ 9, snapshot tiến lên.


## CP3 — Delete-But-Still-There (20 phút)

- **Mục tiêu:** Xóa logic làm dòng biến mất khỏi snapshot mới nhưng snapshot cũ vẫn có thể tham chiếu file gốc. Expire loại snapshot khỏi metadata hiện hành; remove_orphan_files mới xóa file không còn được snapshot sống nào tham chiếu. Trong bài này, chunk thu hồi được ghi ở file riêng để quan sát ba bước.
- **Cần làm:** sửa `run_delete_but_still_there_drill` trong `lab/src/template.py`. Kiểm tra latest, snapshot cũ và file vật lý trước/sau logical delete, expire và cleanup.
- **Sản phẩm:** code và log kiểm tra M3; giải thích và đường dẫn bằng chứng trong báo cáo.
- **Cần hiểu:** Xóa logic làm dòng biến mất khỏi snapshot mới nhưng snapshot cũ vẫn có thể tham chiếu file gốc. Expire loại snapshot khỏi metadata hiện hành; remove_orphan_files mới xóa file không còn được snapshot sống nào tham chiếu. Trong bài này, chunk thu hồi được ghi ở file riêng để quan sát ba bước.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -k m3 -q`. Sau delete: latest không có chunk, snapshot cũ và file vẫn còn. Sau expire: API qua catalog không đọc snapshot cũ. Sau cleanup: file thu hồi không còn.


## CP4 — Hash-Keyed Incremental Re-Embed (25 phút)

- **Mục tiêu:** Khóa (chunk_hash, model_id, dimension) cho biết một vector đã được tính cho nội dung và cấu hình nào. Giữ các hàng vector cũ cho phép tồn tại song song hai dimension khi cutover. Embedder của bài tạo vector xác định từ hash để kiểm số lần gọi, không tải model Qwen hay tạo embedding ngữ nghĩa.
- **Cần làm:** sửa `reembed_incremental` trong `lab/src/template.py`. Nhúng corpus v1 ở 64d, cập nhật v2 ở 64d rồi chuyển sang 128d; giữ dữ liệu vector cũ.
- **Sản phẩm:** code và log kiểm tra M4; giải thích và đường dẫn bằng chứng trong báo cáo.
- **Cần hiểu:** Khóa (chunk_hash, model_id, dimension) cho biết một vector đã được tính cho nội dung và cấu hình nào. Giữ các hàng vector cũ cho phép tồn tại song song hai dimension khi cutover. Embedder của bài tạo vector xác định từ hash để kiểm số lần gọi, không tải model Qwen hay tạo embedding ngữ nghĩa.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -k m4 -q`. Số lần gọi lần lượt là 8, 2 và 8; tổng 18 hàng vector, đồng thời có 64d và 128d.


## CP5 — Partition Pruning (10 phút)

- **Mục tiêu:** Partition summary giúp bỏ qua file chắc chắn không phù hợp trước khi đọc dữ liệu. Trong lab, bucket dùng hash ổn định MD5 và truncate lấy tiền tố để quan sát cơ chế pruning. Đây không phải implementation bucket tương thích Iceberg production.
- **Cần làm:** sửa `run_partition_pruning_drill` trong `lab/src/template.py`. Tạo bốn file theo bưu cục; giải thích plan khi lọc HN-CG và vùng HN.
- **Sản phẩm:** code và log kiểm tra M5; giải thích và đường dẫn bằng chứng trong báo cáo.
- **Cần hiểu:** Partition summary giúp bỏ qua file chắc chắn không phù hợp trước khi đọc dữ liệu. Trong lab, bucket dùng hash ổn định MD5 và truncate lấy tiền tố để quan sát cơ chế pruning. Đây không phải implementation bucket tương thích Iceberg production.
- **Tự kiểm tra:** `python lab/tools/test_lab.py lab/tests/autograder -k m5 -q`. Plan có 4 file, bỏ qua ít nhất 2 file và trả đúng CHUNK-COD-01A, CHUNK-COD-01B.


## Tự kiểm và nộp (13 phút)

- **Mục tiêu:** giữ bằng chứng gắn với đúng code đã nộp.
- **Cần làm:** chạy lại `python lab/tools/check_frozen.py`, autograder và tests, lưu log trong lab/results, hoàn thiện báo cáo, commit và push.
- **Sản phẩm:** repo cá nhân và link LMS theo [docs/SUBMISSION.md](SUBMISSION.md).
- **Cần hiểu:** exit code, số test, điểm rubric và kết quả vấn đáp là các thông tin khác nhau.
- **Tự kiểm tra:** checklist nộp bài hoàn tất; các mục chưa đạt được khai rõ, không sửa log hoặc test để làm xanh.


## S1 — Stretch v2→v3 (tùy chọn, ngoài 110 phút)

- **Mục tiêu:** quan sát nâng phiên bản và sidecar xóa trong engine mô phỏng.
- **Cần làm:** hoàn thiện TODO7 `run_v2_to_v3_upgrade_drill` và chạy `python lab/tools/test_lab.py lab/tests/autograder -m stretch -q`.
- **Sản phẩm:** code, log S1 và giải thích trong báo cáo.
- **Cần hiểu:** file JSON sidecar mô phỏng vai trò của deletion vector; không phải file Puffin chuẩn.
- **Tự kiểm tra:** đọc snapshot cũ được 8 dòng, snapshot mới 7 dòng, có row ID và sidecar; hai test stretch đạt. Bonus +5 tách riêng, bỏ qua stretch không chặn 100 điểm core.
