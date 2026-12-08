# Hồ sơ cá nhân

**Đường dẫn** `/profile/`, `/profile/{id}/` và `/profile/edit/` · **Use case** ADM-09, LEAD-07, PEN-07, DEV-06.

- Chọn **Hồ sơ cá nhân** từ menu tài khoản để mở trang chi tiết. Trang hiển thị tên, username, vai trò hệ thống và ngày tham gia.
- Người đã đăng nhập có thể mở hồ sơ của tài khoản đang hoạt động và đã xác minh email bằng đường dẫn hồ sơ hoặc qua tên người đó trong thành viên application, chi tiết Vulnerability và quản trị. Email hiện hành hiển thị cho chính chủ, Admin hoặc người có chung application đang hoạt động. Địa chỉ đang chờ xác minh chỉ hiển thị cho chính chủ.
- Chọn **Chỉnh sửa hồ sơ** trên hồ sơ của mình để đổi họ tên hoặc email. Biểu mẫu lấy ID tài khoản từ phiên đăng nhập. Username giữ cố định. Họ tên tối đa 150 ký tự. Email tối đa 254 ký tự và duy nhất không phân biệt hoa thường.
- Email mới có hiệu lực sau xác minh. Sau khi xác nhận, người dùng đăng nhập lại bằng username hoặc email mới. Chọn **Hủy** để quay về trang chi tiết.
