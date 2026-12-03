# Hướng dẫn HTML offline — Lab 19

Mở [docs/guide/index.html](guide/index.html) từ bản repo đã tải về. GitHub hiển thị mã nguồn HTML; để xem giao diện hãy mở file trên máy. Giữ index.html, styles.css và app.js trong thư mục guide. Không cần chạy server hoặc cài package JavaScript, không tải font/CDN.

## Đọc và thao tác

- Chọn mục trong thanh bên hoặc dùng nút Mục trước/Mục tiếp; link có fragment để mở đúng chương.
- Tìm theo nội dung; tìm không dấu vẫn khớp chữ tiếng Việt. Trên điện thoại dùng nút Mục lục.
- Nút sáng/tối và ô checklist được lưu cục bộ nếu trình duyệt cho phép; chặn storage không làm hỏng hướng dẫn. Checklist không xác nhận điểm.
- Nút Sao chép lấy đúng nội dung lệnh. Nếu trình duyệt chặn clipboard, chọn văn bản trong khối code rồi copy thủ công.
- In tài liệu sẽ bao gồm tất cả chương, kể cả chương chưa mở. Không cần bật JavaScript để đọc toàn bộ văn bản; mô phỏng cần JavaScript.

## Minh họa theo bài

Các giai đoạn delete/expire/cleanup và slider re-embed giúp phân biệt trạng thái dữ liệu, snapshot, file và số lần gọi vector. Đây là minh họa, không phải một lượt chạy engine/model.

## Cập nhật dành cho coach

HTML được dựng từ README, checkpoint, hướng dẫn, bài tập, rubric, luật, submission, mẫu báo cáo và tài liệu giới hạn mô phỏng. Sau khi sửa tài liệu nguồn được phê duyệt, chạy `python lab/tools/build_guide.py`. Bộ dựng dùng thư viện chuẩn Python và dữ liệu local; chạy từ bất kỳ thư mục nào cũng tìm đúng root.
Tài nguyên guide và bộ dựng thuộc FROZEN. Chỉ coach cập nhật manifest khi phát hành bản đề mới; học viên không dựng lại guide hoặc tự cập nhật hash. Không đóng băng lab/src/template.py, báo cáo hoặc kết quả của học viên.
