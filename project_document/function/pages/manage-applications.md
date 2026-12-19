# Quản lý applications

**Đường dẫn đề xuất** `/admin/applications` · **Use case** ADM-01–02.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem danh sách, tạo và sửa application, cấp/đổi/thu hồi quyền application và mở trang chi tiết. |
| Lead | Màn hình dành cho Admin. Lead xem dữ liệu nghiệp vụ và sửa thông tin application có membership ở [Chi tiết application](application-details.md). |
| Pentester | Màn hình dành cho Admin. Pentester xem application và tạo báo cáo ở luồng nghiệp vụ theo phân công. |
| Developer | Màn hình dành cho Admin. Developer mở Chi tiết application theo quyền đã cấp. |

## Danh sách và thông tin application

- Hiển thị mã, tên, đội phụ trách, mức độ quan trọng và ngày tạo. Tìm theo mã/tên, lọc theo đội phụ trách và mức độ quan trọng, phân trang và mở trang chi tiết.
- Form tạo yêu cầu `app_code` duy nhất tối đa 20 ký tự và tên tối đa 200 ký tự. Có thể nhập mô tả, đội phụ trách và chọn `tier1`, `tier2` hoặc `tier3`, mặc định `tier2`.
- Khi sửa, cập nhật tên, mô tả, đội phụ trách và mức độ quan trọng. Mã application được giữ cố định sau khi tạo để các báo cáo và liên kết tham chiếu nhất quán. Mã bị trùng được báo tại trường mã khi tạo. Admin có thể **Xóa mềm** hoặc **Khôi phục** từ danh sách quản trị. Hành động đặt `status` thành `archived` hoặc `active` và giữ nguyên dữ liệu liên quan.

## Quản lý thành viên theo application

- Liệt kê người dùng, vai trò toàn cục, app role, trạng thái tài khoản và ngày được cấp quyền. Tìm người dùng để cấp quyền và kiểm tra mỗi cặp tài khoản và application chỉ có một vai trò nghiệp vụ. Membership owner có thể cùng tồn tại.
- Cấp `pentester` cho tài khoản có global role `pentester`. Cấp `dev_maintainer` hoặc `dev_viewer` cho tài khoản có global role `developer`. Khi cấp hoặc đổi quyền, tài khoản phải đang hoạt động. Admin có thể cấp membership `owner` cho nhiều tài khoản đang hoạt động trong cùng một application.
- Khi đổi hoặc thu hồi quyền, hiển thị số Vulnerability nháp và đang mở bị mất người phụ trách. Cập nhật membership và dọn phân công mất hiệu lực trong cùng giao dịch. Các tài khoản mất quyền ứng dụng bị chặn khi gửi yêu cầu tiếp theo.

## Đầu mối liên hệ

Admin thêm một hoặc nhiều tài khoản đang hoạt động làm project owner qua `application_members`. Khối liên hệ hiển thị tất cả owner của application.
