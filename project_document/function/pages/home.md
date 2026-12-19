# Trang chủ

**Đường dẫn đề xuất** `/` · **Use case** ADM-03, ADM-05, LEAD-01–03, PEN-01–02, DEV-01.

| Vai trò | Nội dung và thao tác |
|---|---|
| Admin | Xem tổng quan, mở chi tiết engagement và tạo application. |
| Lead | Xem tổng quan và mở chi tiết engagement theo membership. |
| Pentester | Xem tổng quan và mở chi tiết engagement theo membership. |
| Developer | Xem và mở các applications được cấp quyền, báo cáo đã công bố gần đây và báo cáo được giao cho mình. Mở danh sách kết quả theo application hoặc bộ lọc «Được giao cho tôi». |

## Bố cục cho nhóm nội bộ

- Trên cùng là tổng quan báo cáo đã công bố chưa đóng theo mức độ, kèm số báo cáo quá hạn.
- Bên dưới theo thứ tự: **Quá hạn**, **Chờ retest**, **Nháp gần đây**, **Engagement đang diễn ra** (DEC-30). Mỗi danh sách hiện tối đa 6 mục, có liên kết "Tất cả" tới danh sách đầy đủ; Quá hạn mở [Tìm kiếm](search.md) với bộ lọc quá hạn.

## Engagements cho nhóm nội bộ

- Danh sách tổng quan gồm tên engagement, mã application, ngày bắt đầu và liên kết vào chi tiết. Dùng [Engagements](engagements.md) trên thanh bên để mở danh sách đầy đủ.
- Tạo Vulnerability từ [trang Vulnerabilities](vulnerabilities.md) hoặc [chi tiết engagement](engagement-details.md).

## Công việc của Developer

- Danh sách applications hiển thị mã, tên và liên kết vào chi tiết. Báo cáo gần đây và báo cáo được giao hiển thị mã, tiêu đề, application, mức độ, trạng thái và hạn nếu có. Các mục dẫn đến [Chi tiết Vulnerability](vulnerability-details.md) hoặc [Tìm kiếm](search.md) với bộ lọc đã chọn.
- Nếu tài khoản chưa được cấp quyền trên application nào, hiển thị trạng thái trống và hướng dẫn liên hệ Admin. Nếu đã có quyền nhưng chưa có báo cáo phù hợp, hiển thị trạng thái trống cho từng danh sách.
