# Quản lý users

**Đường dẫn đề xuất** `/admin/users` · **Use case** ADM-04.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem và tìm tài khoản, tạo bản ghi người dùng, sửa email/họ tên, đổi vai trò toàn cục, kích hoạt lại hoặc vô hiệu hóa tài khoản. Xem quyền application và truy cập màn hình quản lý membership. |
| Lead | Quản lý tài khoản do Admin thực hiện. Lead cập nhật thông tin của mình ở [Hồ sơ cá nhân](profile.md). |
| Pentester | Quản lý tài khoản do Admin thực hiện. Pentester dùng Hồ sơ cá nhân để cập nhật thông tin của mình. |
| Developer | Quản lý tài khoản do Admin thực hiện. Developer dùng Hồ sơ cá nhân để cập nhật thông tin của mình. |

## Danh sách và chỉnh sửa

- Hiển thị tên đăng nhập, email, họ tên, vai trò toàn cục, trạng thái và ngày tạo. Tìm theo tên đăng nhập/email/họ tên, lọc theo vai trò/trạng thái và phân trang.
- Tạo bản ghi với tên đăng nhập duy nhất tối đa 100 ký tự, email hợp lệ và duy nhất không phân biệt hoa/thường (tối đa 254 ký tự), họ tên tối đa 150 ký tự và vai trò hợp lệ. Vai trò mặc định là `developer`.
- **Cách kích hoạt** (DEC-17, DEC-37):
  - **Gửi thư mời qua email** (mặc định): người dùng nhận liên kết đặt mật khẩu hiệu lực 72 giờ; đặt mật khẩu qua liên kết đồng thời xác minh email. Trước đó tài khoản chưa đăng nhập được. Trang sửa tài khoản có nút **Gửi lại lời mời**.
  - **Đặt mật khẩu ngay**: Admin nhập mật khẩu hai lần theo quy tắc mật khẩu chung. Tài khoản đăng nhập được ngay, email được coi là đã xác minh, không có email nào được gửi. Admin tự báo mật khẩu cho người dùng; hệ thống không bắt đổi ở lần đăng nhập đầu.
- Cho phép sửa email, họ tên, đổi vai trò toàn cục và bật/tắt trạng thái hoạt động. Tên đăng nhập được giữ cố định. Chuẩn hóa email về chữ thường khi lưu. Xem các app role ở chế độ chỉ đọc và mở [Quản lý applications](manage-applications.md) để điều chỉnh membership.

## Thay đổi quyền hoặc trạng thái tài khoản

- Nút **Sửa trạng thái** trên từng hàng mở hộp thoại xác nhận tài khoản đang chỉnh. Admin chọn **Đang hoạt động** hoặc **Vô hiệu hóa** và lưu vào `users.is_active`.

- Trước khi đổi vai trò hoặc vô hiệu hóa, hiển thị membership bị ảnh hưởng và số phân công Vulnerability chưa đóng sẽ bị bỏ. Khi đổi vai trò, thu hồi membership không tương thích. Khi chỉ vô hiệu hóa, giữ membership để Admin có thể rà soát trước khi kích hoạt lại.
- Khi vô hiệu hóa tài khoản hoặc khi đổi vai trò làm người được giao mất điều kiện, bỏ phân công hiện tại trên Vulnerability nháp/đang mở. Dữ liệu lịch sử, bình luận và minh chứng vẫn gắn với tài khoản gốc.
- Chặn vô hiệu hóa hoặc hạ quyền Admin có thể đăng nhập cuối cùng. Vô hiệu hóa thu hồi mọi phiên hiện tại. Kích hoạt lại yêu cầu đăng nhập mới và khôi phục quyền còn hợp lệ từ membership hiện có. Các phân công đã bỏ có thể được giao lại từ trang Vulnerability.
- Khi Admin yêu cầu đổi email, dùng cùng quy trình xác minh với hồ sơ cá nhân. Thay đổi họ tên hoặc trạng thái tài khoản không xác minh email thay người dùng.
