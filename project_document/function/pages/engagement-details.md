# Chi tiết engagement

**Đường dẫn** `/engagements/{id}/` · **Use case** ADM-03, ADM-05, LEAD-02–03, PEN-01–02.

Mở từ [Engagements](engagements.md), tổng quan, chi tiết application hoặc kết quả tìm kiếm.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem thông tin và báo cáo của engagement, sửa engagement, xuất Excel và tạo bản nháp. |
| Lead | Xem thông tin và báo cáo, sửa engagement, xuất Excel và tạo bản nháp theo membership. |
| Pentester | Xem thông tin và báo cáo, xuất Excel theo membership. Có thể tạo bản nháp nếu có `app_role = pentester` trên application của engagement. |
| Developer | Theo membership, xem tên, application, ngày và danh sách Vulnerability đã công bố. |

## Thông tin và thao tác

- Nút **Xuất báo cáo Excel** tải tệp `.xlsx` đối với Admin, Lead và Pentester có quyền xem đợt kiểm thử đang hoạt động. Tệp chứa tất cả Vulnerability có `engagement_id` của đợt và cùng application, gồm nháp và báo cáo đã đóng. Bộ lọc và phân trang trên màn hình không làm thay đổi nội dung tệp.
- Các cột gồm mã, tiêu đề, application, mức độ, trạng thái, reporter, người xử lý, hạn và kết luận. Ghi văn bản dưới dạng ô chuỗi. Nếu chưa có Vulnerability, tệp vẫn có hàng tiêu đề. Backend kiểm tra lại quyền trước khi tạo tệp.

- Hiển thị tên engagement, application liên kết, ngày bắt đầu và ngày kết thúc nếu có. Nhóm nội bộ xem thêm phạm vi và nhận xét tổng kết. Liên kết application dẫn về trang chi tiết tương ứng.
- Liệt kê Vulnerability của engagement với liên kết đến [Chi tiết Vulnerability](vulnerability-details.md). Báo cáo cũ chưa gắn engagement vẫn xem được từ application tương ứng.
- Tạo engagement từ [chi tiết application](application-details.md). Khi tạo hoặc sửa engagement, tên và ngày bắt đầu là bắt buộc. Phạm vi, ngày kết thúc và nhận xét tổng kết là tùy chọn. Nếu có ngày kết thúc, giá trị phải bằng hoặc sau ngày bắt đầu. Application được cố định sau khi tạo.
- Admin, Lead có membership và Pentester có phân công kiểm thử chọn **Tạo Vulnerability** để mở hộp thoại với engagement hiện tại được chọn sẵn. Hộp thoại từ trang này chỉ nhận engagement đang xem. Backend xác định application từ engagement khi lưu. Luồng xác nhận khi đóng giống [trang Vulnerabilities](vulnerabilities.md).
