# Quy định làm bài — Lab 19

## Cá nhân, hợp tác và dẫn nguồn

Thực hiện bài cá nhân. Có thể trao đổi khái niệm và cách đọc lỗi; code, kết quả và báo cáo phải phản ánh phần việc tự làm và tự giải thích được. Không sao chép bài, nhận bài làm thay hoặc sử dụng lời giải supporter làm bài nộp. Dẫn nguồn khi tham khảo tài liệu/code/dữ liệu bên ngoài và ghi công cụ AI đã dùng.

## AI và công cụ

Trong Lab 19, được dùng AI để hỏi khái niệm, lỗi và nhận gợi ý code; phải tự kiểm chứng bằng chương trình và test. Không dùng AI để tạo hoặc sửa kết quả kiểm thử, bịa bằng chứng hoặc viết báo cáo thay mình. Báo cáo phải nêu phần AI hỗ trợ và cách tự kiểm tra.

## Phạm vi sửa và bằng chứng

Làm bài ở `lab/src/template.py`; không sửa `lakehouse_engine.py`, raw-data, conftest hoặc test để thay đổi cách chấm. Commit theo milestone; giữ code, log và báo cáo gắn với nhau. Báo TA kèm cách tái hiện nếu phát hiện lỗi hạ tầng. Tự giải thích kết quả và các giới hạn mô phỏng; số test xanh không thay phần kiểm tra code/vấn đáp của TA.

## Secret và dữ liệu

Core dùng dữ liệu tổng hợp và không cần API key. Không commit token, password thực, .env, thông tin học viên khác hoặc dữ liệu nhạy cảm vào code, notebook hay log. Nếu làm phần tham khảo cần cấu hình dịch vụ, truyền secret qua môi trường; chỉ commit tên biến trong .env.example. Xóa output notebook chứa thông tin riêng trước khi push.

## Nộp muộn, lỗi kỹ thuật và sửa sau hạn

Deadline và nơi nộp theo [docs/SUBMISSION.md](SUBMISSION.md). Mức trừ điểm muộn theo thông báo coach/LMS; hai nguồn quy ước không đưa một mức phần trăm chung nên bài không tự đặt mức phạt. Nếu gặp lỗi kỹ thuật, báo coach/TA với thời điểm, thông báo lỗi, môi trường và commit liên quan; lỗi không tự động gia hạn.
Sau deadline, giữ commit đã nộp làm mốc. Khi sửa/bổ sung, ghi rõ commit mới và báo coach/TA để quyết định phiên bản được chấm. Không sửa lịch sử hoặc log để che thay đổi sau hạn. Các hành vi sao chép/làm thay/bịa bằng chứng được xử lý theo quy định lớp và phần bằng chứng liên quan không được công nhận.

## FROZEN: phạm vi khóa và xử lý thay đổi

[lab/config/FROZEN.sha256](../lab/config/FROZEN.sha256) khóa engine, dữ liệu đầu vào, test, cấu hình pytest/dependency, checker FROZEN, bộ dựng hướng dẫn và tài nguyên HTML được cấp. lab/src/template.py, báo cáo cá nhân và results được phép sửa khi làm bài. Repo dùng LF qua .gitattributes để SHA-256 giống nhau trên Windows và Linux; không tự chuyển line ending các file khóa.

Chạy `python lab/tools/check_frozen.py`; không sửa manifest hoặc cập nhật hash để hợp thức hóa thay đổi. Nếu checker báo lỗi, khôi phục file từ bản đề gốc tin cậy và chạy lại. Nếu phát hiện lỗi hạ tầng, báo coach/TA cùng cách tái hiện; chỉ coach mới phát hành bản sửa cùng manifest mới.

Sửa file FROZEN hoặc manifest để thay đổi phép kiểm/chấm bị **0 điểm toàn bài**. Coach/TA đối chiếu với manifest của bản đề đã phát hành, không lấy manifest do học viên tự tạo làm chuẩn. SHA-256 phát hiện thay đổi so với manifest; nó không xác thực tác giả và không ngăn người dùng sửa đồng thời checker/manifest. Không xem checker local là bằng chứng duy nhất cho chấm chính thức.
