# Đăng nhập và đăng ký

**Đường dẫn** `/login` và `/register`.

- Người dùng đăng ký bằng họ tên, tên đăng nhập (`username`), email và mật khẩu. Tên đăng nhập dài 3–100 ký tự, gồm chữ cái, số, dấu chấm, gạch dưới hoặc gạch ngang và bắt đầu bằng chữ cái hoặc số. Tên đăng nhập duy nhất không phân biệt hoa thường và được giữ cố định sau khi tạo.
- Chuẩn hóa email trước khi kiểm tra trùng. Người dùng cần xác minh quyền sở hữu email trước khi vào workspace.
- Tài khoản tự đăng ký có global role `developer` và chưa có membership. Trang chủ và các danh sách hiển thị trạng thái trống. Lead hoặc Admin thêm tài khoản vào application bằng email đã đăng ký.
- Người dùng đăng nhập bằng tên đăng nhập hoặc email đã xác minh. Phiên đăng nhập xác định ID người dùng. Tài khoản bị vô hiệu hóa mất quyền khi gửi yêu cầu tiếp theo.
- Với mỗi yêu cầu, kiểm tra global role và membership hiện hành trước khi trả application, engagements và Vulnerability. Việc thêm hoặc thu hồi membership có hiệu lực từ yêu cầu tiếp theo.
