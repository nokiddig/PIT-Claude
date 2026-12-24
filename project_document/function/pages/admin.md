# Khu vực Admin

**Đường dẫn** `/admin`.

Admin đang hoạt động mở khu vực quản trị từ thanh bên hoặc trực tiếp bằng URL. Đường dẫn mặc định mở [Quản lý users](manage-users.md). Menu nội bộ dẫn đến [Quản lý Vulnerability](manage-vulnerabilities.md), [Quản lý applications](manage-applications.md) và [Quản lý engagements](manage-engagements.md), cùng Tags, Nhật ký audit và Nhật ký email. Có liên kết trở về workspace.

Trang và API quản trị kiểm tra vai trò Admin trên từng yêu cầu. Trong Quản lý users, nút **Sửa trạng thái** trên từng hàng cho phép vô hiệu hóa hoặc kích hoạt lại tài khoản. Applications và engagements hỗ trợ xóa mềm và khôi phục.

## Nhật ký email

**Đường dẫn** `/admin/emails/` (DEC-36).

- Mỗi email hệ thống gửi đi hoặc gửi lỗi là một dòng: thời điểm, loại (Giao việc, Bình luận mới, Tài khoản), người nhận, tiêu đề và trạng thái **Đã gửi** hoặc **Lỗi** kèm tên lỗi (ví dụ `SMTPAuthenticationError 535` khi sai mật khẩu ứng dụng Gmail).
- Email giao việc và bình luận mới có nút **Xem nội dung** (mã báo cáo và liên kết). Email tài khoản (xác minh, lời mời, đặt lại mật khẩu) chỉ có tiêu đề, vì nội dung chứa liên kết đặt mật khẩu còn hiệu lực.
- Lọc theo người nhận hoặc tiêu đề, loại và trạng thái; mỗi trang 50 dòng, mới nhất trước. Không sửa hay xóa được.
