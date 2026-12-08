# Tìm kiếm

**Đường dẫn** `/search/` · **Use case** ADM-09, LEAD-06, PEN-06, DEV-03.

Mở **Tìm kiếm** từ thanh điều hướng workspace. Mục **Tất cả** xem trước tối đa năm kết quả mỗi loại. Chọn một loại kết quả để mở bộ lọc tương ứng và xem danh sách đầy đủ.

| Vai trò | Kết quả và thao tác |
|---|---|
| Admin | Tìm tất cả Vulnerability, applications và engagements. Mở trang chi tiết và sử dụng các liên kết quản trị từ đó. |
| Lead | Tìm Vulnerability, applications và engagements theo membership. Mở trang chi tiết để thực hiện các thao tác nghiệp vụ đã được cấp. |
| Pentester | Tìm Vulnerability, applications và engagements theo membership, kể cả nháp nội bộ. Mở chi tiết để xem, bình luận hoặc xử lý theo phân công kiểm thử. |
| Developer | Tìm applications theo membership, engagement được chia sẻ và các Vulnerability đã công bố. Dùng bộ lọc «Được giao cho tôi» và mở chi tiết được phép. |

## Truy vấn và hiển thị

| Loại | Tìm theo | Bộ lọc | Kết quả hiển thị |
|---|---|---|---|
| Vulnerability | `vuln_code`, tiêu đề, tên nhãn | Application, engagement đối với nhóm nội bộ, trạng thái, mức độ, nhãn, quá hạn và «Được giao cho tôi» với Developer | Mã, tiêu đề, application, mức độ, trạng thái, hạn và liên kết chi tiết |
| Application | `app_code`, tên, đội phụ trách | Mức độ quan trọng, đội phụ trách | Mã, tên, đội phụ trách, mức độ quan trọng và liên kết chi tiết |
| Engagement | Tên engagement, mã hoặc tên application | Application, khoảng thời gian | Tên, application, ngày bắt đầu/kết thúc và liên kết chi tiết |

- Cho phép chọn loại kết quả, tìm bằng từ khóa hoặc lọc khi từ khóa trống, đặt lại bộ lọc, sắp xếp và phân trang. Ưu tiên mã khớp chính xác khi có từ khóa. Lưu lựa chọn trong URL và kiểm tra quyền theo tài khoản đang mở liên kết.
- Bộ lọc thời gian tìm engagement có thời gian giao với khoảng đã chọn. Engagement chưa có ngày kết thúc được tính là chưa kết thúc.
- Quá hạn nghĩa là có `due_date` nhỏ hơn thời điểm hiện tại và đang ở `new`, `in_progress` hoặc `in_review`. Báo cáo chưa đặt hạn, nháp và báo cáo đã đóng không được tính quá hạn.
- MVP giới hạn tìm kiếm bằng các trường trong bảng. Phạm vi kiểm thử, chi tiết kỹ thuật, nội dung bình luận và nội dung tệp không tham gia kết quả hoặc gợi ý.
- Lọc quyền trước khi đếm và phân trang. Bộ lọc `draft` dành cho nhóm nội bộ. Developer tìm thấy engagements và báo cáo đã công bố trong phạm vi membership. Bộ chọn application chỉ lấy dữ liệu trong phạm vi xem.
- Nếu không có bản ghi phù hợp, hiển thị thông báo không có kết quả và nút xóa bộ lọc. Liên kết đến trang chi tiết áp dụng lại quyền khi mở.
