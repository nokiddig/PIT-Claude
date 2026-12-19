# Lead · Chức năng và use case

Lead theo dõi applications, engagements và Vulnerability theo membership. Lead có thể sửa thông tin và thêm Developer bằng email vào application của mình. Lead tạo và sửa engagement từ luồng nghiệp vụ, quản lý việc công bố và xử lý Vulnerability tại trang chi tiết. Admin phụ trách tài khoản, danh mục, quyền application và bốn màn hình quản trị.

## Use case

| Mã | Mục tiêu và trang thực hiện | Điều kiện và luồng xử lý | Kết quả |
|---|---|---|---|
| LEAD-01 | Lên kế hoạch đợt kiểm thử tại [Chi tiết application](../pages/application-details.md) | Mở application được cấp quyền, nhập tên, ngày bắt đầu, phạm vi và ngày kết thúc nếu đã xác định. Lưu engagement. | Đợt kiểm thử có trang chi tiết và xuất hiện trên trang chủ cho nhóm nội bộ. |
| LEAD-02 | Cập nhật đợt kiểm thử tại [Trang chủ](../pages/home.md) hoặc [Chi tiết engagement](../pages/engagement-details.md) | Mở engagement, chỉnh phạm vi, mốc thời gian hoặc nhận xét tổng kết. Xem Vulnerability theo engagement, lọc theo trạng thái hoặc mức độ và xuất Excel toàn bộ Vulnerability của engagement. | Nhóm nội bộ thấy thông tin mới và tình trạng các báo cáo liên quan. |
| LEAD-03 | Tạo, rà soát và công bố báo cáo tại [Vulnerabilities](../pages/vulnerabilities.md) và [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Mở hộp thoại từ Vulnerabilities hoặc chi tiết engagement thuộc application có membership, hoặc tìm bản `draft` đã có. Rà soát nội dung, mức độ và minh chứng. Khi đạt yêu cầu, chuyển `draft` sang `new`. | Bản báo cáo xuất hiện cho Developer đủ quyền và có lịch sử công bố. |
| LEAD-04 | Điều phối xử lý tại [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Chọn Developer đang hoạt động đã xác minh email và đặt hạn nếu cần. Khi lưu phân công, Developer nhận `dev_maintainer` trên application. Dựa trên trao đổi thực tế, chuyển `new` sang `in_progress`, rồi sang `in_review` khi có bản sửa cần kiểm tra lại. | Người phụ trách, hạn, tiến độ và thông tin bàn giao được phản ánh trên báo cáo. |
| LEAD-05 | Xử lý ngoại lệ và kết quả kiểm tra lại tại [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Trong application có membership, chọn bất kỳ trạng thái khác. Nhập Final comment khi chuyển sang `fixed` hoặc `wont_fix`. | Kết luận và lịch sử trạng thái cập nhật theo [quy tắc chung](../access-control.md#chuyển-trạng-thái). |
| LEAD-06 | Theo dõi danh mục và báo cáo tại [Tìm kiếm](../pages/search.md) và [Chi tiết application](../pages/application-details.md) | Tìm application hoặc engagement, lọc Vulnerability theo trạng thái, mức độ, nhãn hay quá hạn. Mở kết quả cần xử lý hoặc bình luận. | Có thể rà tiến độ từ application, engagement đến từng báo cáo. |
| LEAD-07 | Cập nhật thông tin cá nhân tại [Hồ sơ cá nhân](../pages/profile.md) | Mở hồ sơ của mình và thay đổi email hoặc tên hiển thị. | Thông tin mới được sử dụng trên giao diện. |
| LEAD-08 | Sửa báo cáo tại [Chi tiết Vulnerability](../pages/vulnerability-details.md) | Mở **Sửa báo cáo** trong application đang hoạt động có membership và lưu các trường nội dung cần cập nhật, kể cả với báo cáo đã đóng. | Báo cáo hiển thị nội dung mới cùng trạng thái và kết luận hiện hành. |
| LEAD-09 | Sửa thông tin application tại [Chi tiết application](../pages/application-details.md) | Mở application đang hoạt động có membership, chọn **Sửa thông tin**, cập nhật tên, mô tả, đội phụ trách hoặc mức quan trọng rồi lưu. Mã application giữ cố định; lưu trữ application và đầu mối liên hệ vẫn do Admin quản lý. | Trang application hiển thị thông tin mới; nhật ký audit ghi người sửa và các trường đã đổi. |

Lead có thể để trống người xử lý. Khi đổi hoặc bỏ người xử lý, membership của người cũ vẫn có hiệu lực.
