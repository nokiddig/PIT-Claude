# Quản lý engagements

**Đường dẫn đề xuất** `/admin/engagements` · **Use case** ADM-03.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem danh sách toàn hệ thống, tìm/lọc, tạo, sửa engagement và mở trang chi tiết. |
| Lead | Tạo và sửa engagement từ [Trang chủ](home.md) hoặc [Chi tiết engagement](engagement-details.md) theo quyền trên từng thao tác. |
| Pentester | Xem engagements từ Trang chủ, Tìm kiếm và Chi tiết engagement. |
| Developer | Xem engagement trong workspace theo membership. Màn hình quản trị dành cho Admin. |

## Danh sách và thao tác

- Hiển thị tên, application, ngày bắt đầu, ngày kết thúc, thời điểm tạo và liên kết chi tiết. Tìm theo tên engagement, lọc theo application hoặc khoảng thời gian, sắp xếp theo ngày bắt đầu hoặc ngày tạo và phân trang.
- Tạo và sửa qua biểu mẫu dùng chung với [Chi tiết engagement](engagement-details.md). Khi sửa từ danh sách, hiển thị application ở chế độ chỉ đọc và giữ dữ liệu đã nhập nếu kiểm tra ngày thất bại. Admin có thể **Xóa mềm** hoặc **Khôi phục** từ danh sách quản trị. Trạng thái lưu trữ độc lập với ngày kết thúc. Khôi phục engagement chỉ làm đợt kiểm thử hiển thị lại ở workspace khi application cha đang hoạt động.
- Khi lưu thành công, cập nhật dòng tương ứng để Admin tiếp tục làm việc với bộ lọc hiện tại. Khi chưa có bản ghi phù hợp, hiển thị trạng thái trống và nút xóa bộ lọc.
- Màn hình và API danh sách quản trị chỉ dành cho Admin. Thao tác lưu engagement dùng cùng quyền nghiệp vụ Admin/Lead với Trang chủ và Chi tiết engagement.
