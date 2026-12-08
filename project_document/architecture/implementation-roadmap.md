# Lộ trình xây dựng

Mỗi giai đoạn tạo một luồng có thể chạy trên môi trường phát triển. Dùng [tiêu chí nghiệm thu nghiệp vụ](../function/database-and-acceptance.md) để kiểm tra chi tiết.

| Giai đoạn | Hạng mục triển khai | Điều kiện hoàn thành |
|---|---|---|
| 1. Nền tảng | Khởi tạo Django project, custom user, PostgreSQL migrations, Docker Compose và CI. Tạo layout chung theo prototype. | Dựng được trên database trống. CI chạy trên PostgreSQL. Admin đầu tiên được tạo bằng lệnh quản trị có ghi nhận vận hành. |
| 2. Tài khoản và membership | Đăng ký bằng email, xác minh, đăng nhập, hồ sơ, trạng thái tài khoản và thêm thành viên theo quyền. | Tài khoản mới thấy workspace trống. Lead chỉ thêm Developer đúng phạm vi. Admin thêm được nhiều owner. Thử mở URL trực tiếp và thao tác với phiên cũ sau khi thu hồi quyền. |
| 3. Application và engagement | Danh sách, mô tả, trang chi tiết, tạo đợt kiểm thử, xóa mềm, khôi phục và tìm kiếm theo quyền. | Khôi phục application giữ nguyên trạng thái từng engagement. Developer chỉ nhận thông tin engagement được chia sẻ. Số đếm và kết quả đúng phạm vi. |
| 4. Báo cáo và minh chứng | Danh sách Vulnerability, Markdown, ảnh, bình luận, phân công, quy trình trạng thái và lịch sử. | Kiểm tra trọn luồng nháp → công bố → xử lý → retest. Thử ghi tranh chấp giữa phân công và thu hồi membership. Kiểm tra quyền tải ảnh và khả năng lưu lại nội dung sau chỉnh sửa. |
| 5. Excel và vận hành | Worker, xuất báo cáo, audit, cảnh báo, sao lưu và quy trình phát hành. | Tệp Excel khớp đợt và đủ dòng. Worker khôi phục sau lỗi tạm thời. Quyền tải bị thu hồi có hiệu lực. Diễn tập phục hồi và đo mục tiêu vận hành trước khi mở production. |

## Phạm vi kiểm thử

- Unit test cho ma trận vai trò, trạng thái Vulnerability và quy tắc hiển thị các trường.
- Test tích hợp bằng PostgreSQL cho ràng buộc database, khóa đồng thời, rollback và job được tạo cùng giao dịch.
- Test trình duyệt cho đăng ký, xác minh, cấp membership, tạo engagement, phân công, chỉnh Markdown và tải Excel.
- Test vận hành cho tệp mồ côi, SMTP lỗi, worker bị dừng, nâng cấp phiên bản và phục hồi hai kho dữ liệu.
