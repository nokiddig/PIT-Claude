# Developer · Chức năng và use case

Tài khoản đăng ký bằng email có vai trò Developer và bắt đầu với workspace trống. Lead hoặc Admin cấp quyền qua membership trên từng application. Membership cho phép xem application và thông tin engagement được chia sẻ, đọc báo cáo Vulnerability đã công bố cùng minh chứng được chia sẻ và thảo luận. Developer đang hoạt động có `dev_maintainer` có thể được Admin hoặc Lead chọn làm người phụ trách xử lý trên application đó.

## Use case

| Mã | Mục tiêu và trang thực hiện | Điều kiện và luồng xử lý | Kết quả |
|---|---|---|---|
| DEV-01 | Xem công việc tại [Trang chủ](../pages/home.md) | Đăng nhập bằng tài khoản hoạt động và xem applications được cấp quyền cùng báo cáo gần đây. Nếu được giao báo cáo, mở danh sách qua bộ lọc «Được giao cho tôi». Khi được giao việc hoặc báo cáo đang xử lý có bình luận mới, Developer nhận email có mã báo cáo và liên kết (DEC-35). | Thấy Vulnerability đã công bố đúng phạm vi, có thể theo dõi hạn xử lý và tiến độ. |
| DEV-02 | Xem application tại [Chi tiết application](../pages/application-details.md) | Mở application từ Trang chủ hoặc kết quả tìm kiếm, lọc báo cáo theo mức độ, trạng thái hoặc nhãn. | Thấy thông tin application và báo cáo đã công bố của application đó. |
| DEV-03 | Tra cứu báo cáo tại [Tìm kiếm](../pages/search.md) | Nhập mã hoặc tiêu đề Vulnerability, mã hoặc tên application. Áp dụng bộ lọc phù hợp và mở kết quả. | Danh sách và số đếm chỉ gồm applications được cấp quyền và Vulnerability đã công bố thuộc các applications đó. |
| DEV-04 | Đọc báo cáo và tải minh chứng tại [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Có membership trên application và báo cáo đã công bố. Xem mô tả, tác động, khuyến nghị, người phụ trách, hạn xử lý, lịch sử và tệp được chia sẻ. | Nắm thông tin cần xử lý và có thể tiếp tục trao đổi trong báo cáo. |
| DEV-05 | Trao đổi và cập nhật tiến độ tại [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Đăng hoặc sửa bình luận của mình. Maintainer được giao báo cáo có thể chuyển `new → in_progress` và `in_progress → in_review`. | Bình luận và lịch sử trạng thái được ghi cùng tác giả. |
| DEV-06 | Cập nhật thông tin tại [Hồ sơ cá nhân](../pages/profile.md) | Mở hồ sơ của mình, chỉnh email/tên hiển thị và xem danh sách applications được cấp quyền. | Thông tin cá nhân được lưu, quyền application hiện hành hiển thị ở chế độ chỉ đọc. |

Developer xem tên, application, ngày và báo cáo đã công bố của engagement thuộc phạm vi. Nháp, xuất Excel, sửa báo cáo, giao việc và tải tệp lên dành cho vai trò nội bộ có quyền. `dev_maintainer` chuyển trạng thái theo ma trận phân quyền. Khi membership bị thu hồi, liên kết cũ đến dữ liệu của application trả về `404` và bình luận đã gửi vẫn được giữ trong báo cáo.
