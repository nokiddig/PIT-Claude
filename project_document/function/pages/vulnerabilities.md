# Danh sách Vulnerability

**Đường dẫn** `/vulnerabilities`.

Mục **Vulnerabilities** trên thanh bên mở danh sách với mã báo cáo, tiêu đề, tên application, mức độ, trạng thái, người xử lý và thời điểm cập nhật. Chọn một báo cáo để mở [Chi tiết Vulnerability](vulnerability-details.md) tại `/vulnerabilities/{id}`.

- Admin thấy báo cáo của mọi application đang hoạt động. Lead và Pentester thấy báo cáo của application có membership, gồm cả bản nháp.
- Developer chỉ thấy báo cáo đã công bố trong application đang hoạt động mà họ có membership.
- Lọc theo application, trạng thái và mức độ. Trang giữ lựa chọn trong URL và hiển thị lại các giá trị đã chọn, kể cả khi bộ lọc không có kết quả. Tra cứu theo mã, tiêu đề và các tiêu chí khác ở [Tìm kiếm](search.md). Khi mở chi tiết, backend kiểm tra lại quyền và trạng thái của application.
- Nếu có engagement được phép tạo báo cáo, chọn **Tạo Vulnerability** để mở hộp thoại. Chọn engagement đang hoạt động, nhập tiêu đề và mô tả rồi lưu bản nháp. Application được xác định từ engagement.
- Trong hộp thoại tạo, chọn một hoặc nhiều **Tags** có sẵn. Điền **Tên tag mới** để tạo và gắn tag khi lưu bản nháp. Tên tối đa 50 ký tự và tag trùng chính xác tên được dùng lại.
- Bấm nút đóng hoặc nhấn Esc để mở xác nhận. Chọn **Lưu bản nháp**, **Hủy bản nháp** hoặc **Tiếp tục chỉnh sửa**. Hủy sẽ bỏ nội dung chưa lưu và giữ nguyên trang danh sách. Lỗi khi lưu hiển thị trong hộp thoại để người dùng sửa tiếp.
