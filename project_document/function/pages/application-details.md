# Chi tiết application

**Đường dẫn đề xuất** `/applications/{id}` · **Use case** ADM-05, ADM-09, LEAD-03, LEAD-06, LEAD-09, PEN-01–02, DEV-02.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem application, engagements, lọc báo cáo và quản lý thành viên. |
| Lead | Xem và sửa thông tin application, lọc báo cáo, mở chi tiết engagement để sửa và tạo engagement cho application đang xem. |
| Pentester | Xem application, engagements và báo cáo liên quan theo membership. |
| Developer | Theo membership, xem thông tin application, thông tin cơ bản của engagements và danh sách Vulnerability đã công bố. Lọc và mở báo cáo trong phạm vi được xem. |

## Nội dung trang

- **Tổng quan application** gồm mã, tên, mô tả, đội phụ trách, mức độ quan trọng và ngày tạo. Với Developer, hiển thị app role của chính mình. Hiển thị mô tả ở khối riêng và hiển thị tất cả project owners từ membership `owner`.
- **Vulnerability** cho phép lọc theo trạng thái và mức độ rồi mở [Chi tiết Vulnerability](vulnerability-details.md). Để tạo báo cáo cho application này, mở một [engagement đang hoạt động](engagement-details.md).
- **Engagements** nằm trong phạm vi của application. Hiển thị tên, ngày bắt đầu, ngày kết thúc và liên kết [Chi tiết engagement](engagement-details.md).
- Mỗi danh sách có trạng thái trống riêng. Nếu người dùng mở application ngoài phạm vi qua liên kết trực tiếp, trang trả về `404`.

## Thao tác theo quyền

- Admin và Lead có membership dùng **Sửa thông tin** (`/applications/{id}/edit/`) để cập nhật tên, mô tả, đội phụ trách và mức quan trọng. Mã application hiển thị nhưng không sửa được. Lưu xong quay về trang chi tiết; nhật ký audit ghi `application.update` với các trường đã đổi. Pentester và Developer không thấy nút, mở thẳng đường dẫn nhận `403`; người ngoài phạm vi nhận `404`.
- Admin và Lead có membership dùng **Tạo đợt kiểm thử** để mở biểu mẫu với application đã chọn. Lưu tên, phạm vi và mốc thời gian rồi chuyển đến chi tiết engagement.
- Nút **Thêm thành viên** nhận email đã đăng ký. Lead thêm Developer dưới dạng Maintainer hoặc Viewer. Admin cũng có thể thêm owner.
- Với mỗi Developer trong khung **Nhóm làm việc**, Admin và Lead có membership thấy ô chọn Maintainer/Viewer với nút **Đổi**, và nút **Thu hồi** (DEC-33). Rời Maintainer bỏ các phân công chưa đóng của người đó trên application; hộp xác nhận nêu số phân công sẽ bị bỏ. Hàng của owner, Lead, Pentester không có nút. Admin quản lý mọi vai trò ở khu quản trị.
