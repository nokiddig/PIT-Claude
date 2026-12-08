# Quản lý Vulnerability

**Đường dẫn đề xuất** `/admin/vulnerabilities` · **Use case** ADM-05, ADM-08.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Liệt kê và mở báo cáo để quản lý, lọc và quản lý danh mục nhãn. |
| Lead | Màn hình dành cho Admin. Lead thao tác trên báo cáo từ [Chi tiết Vulnerability](vulnerability-details.md). |
| Pentester | Màn hình dành cho Admin. Pentester mở báo cáo từ Trang chủ, Tìm kiếm hoặc trang chi tiết liên quan. |
| Developer | Màn hình dành cho Admin. Developer dùng Tìm kiếm và các trang chi tiết thuộc application được cấp quyền. |

## Danh sách và thao tác

- Bảng hiển thị mã, tiêu đề, application, engagement nếu có, mức độ, trạng thái, tác giả, người phụ trách, hạn, thời điểm cập nhật và nhãn. Hỗ trợ phân trang và sắp xếp theo thời điểm cập nhật, mức độ hoặc hạn xử lý.
- Tìm theo mã hoặc tiêu đề. Lọc theo application, engagement, mức độ, trạng thái, nhãn, người phụ trách, chưa phân công và quá hạn. Có lựa chọn `draft` cho hàng chờ duyệt và `in_review` cho hàng chờ kiểm tra lại. Dùng định nghĩa quá hạn ở [Tìm kiếm](search.md#truy-vấn-và-hiển-thị).
- Chọn một dòng để đến Chi tiết Vulnerability và thực hiện chỉnh nội dung, công bố, giao việc hoặc đổi trạng thái theo quy tắc chung. Tạo bản nháp tại [Vulnerabilities](vulnerabilities.md) hoặc [Chi tiết engagement](engagement-details.md) trong workspace. Tạo trực tiếp qua Django Admin bị tắt.
- Danh mục tag dùng chung. Người đủ quyền tạo hoặc sửa báo cáo có thể chọn tag hiện có và nhập tên tag mới trong cùng biểu mẫu. Tag mới có tên tối đa 50 ký tự và dùng màu mặc định. Admin có thể quản lý danh mục trong Django Admin.
- Khi bộ lọc không có kết quả, cho phép đặt lại bộ lọc. MVP hỗ trợ cập nhật từng Vulnerability và giữ lại hồ sơ lịch sử.
