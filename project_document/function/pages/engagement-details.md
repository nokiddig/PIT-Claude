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

- Nút **Xuất báo cáo Excel** tải tệp `.xlsx` đối với Admin, Lead và Pentester có quyền xem đợt kiểm thử đang hoạt động. Tệp chứa tất cả Vulnerability đã công bố có `engagement_id` của đợt và cùng application, gồm báo cáo đã đóng, không gồm nháp (DEC-23). Bộ lọc và phân trang trên màn hình không làm thay đổi nội dung tệp.
- Các cột theo thứ tự: STT, ID (mã báo cáo), TÊN LỖ HỔNG, MÔ TẢ (mô tả kèm chi tiết kỹ thuật), MỨC ĐỘ ẢNH HƯỞNG (tác động), TÀI NGUYÊN BỊ ẢNH HƯỞNG, MINH CHỨNG (Proof of Concept, rồi danh sách tệp minh chứng), MỨC ĐỘ NGHIÊM TRỌNG và YÊU CẦU XỬ LÝ (khuyến nghị). Dòng sắp theo mức nghiêm trọng giảm dần rồi theo mã.
- Định dạng: Times New Roman cỡ 12, hàng tiêu đề in hoa trên nền hồng nhạt, mọi ô của bảng có viền. Chiều cao mỗi hàng được ghi sẵn theo nội dung dài nhất của hàng (Excel không tự giãn khi mở tệp), tối đa 409pt theo giới hạn của Excel. Ô mức độ nghiêm trọng tô màu theo mức (Critical, High, Medium, Low; Info màu nhạt). Nội dung Markdown được ghi như phần xem trước, không còn ký tự định dạng; ảnh thay bằng `[Ảnh: chú thích]`, liên kết kèm địa chỉ trong ngoặc.
- Cuối ô MINH CHỨNG có mục **Tệp minh chứng**: mỗi tệp trong phần Minh chứng của báo cáo (PoC, Bằng chứng retest, Tệp chung; không gồm tệp đã gỡ và ảnh chèn trong nội dung) một dòng `• tên tệp (mục): đường dẫn`. Đường dẫn là địa chỉ đầy đủ theo `SITE_URL`, trỏ tới trang tải tệp có kiểm quyền: người mở phải đăng nhập và xem được báo cáo, nếu không nhận trang đăng nhập hoặc `404`. Đường dẫn là văn bản (một ô Excel chỉ giữ được một liên kết bấm được), chép vào trình duyệt để mở.
- Ghi văn bản dưới dạng ô chuỗi. Ô dài hơn giới hạn của Excel (32.767 ký tự) bị cắt kèm ghi chú; với ô MINH CHỨNG, phần PoC bị cắt trước để giữ đủ đường dẫn tệp. Nếu chưa có Vulnerability, tệp vẫn có hàng tiêu đề. Backend kiểm tra lại quyền trước khi tạo tệp.

- Hiển thị tên engagement, application liên kết, ngày bắt đầu và ngày kết thúc nếu có. Nhóm nội bộ xem thêm phạm vi và nhận xét tổng kết. Liên kết application dẫn về trang chi tiết tương ứng.
- Liệt kê Vulnerability của engagement với liên kết đến [Chi tiết Vulnerability](vulnerability-details.md). Báo cáo cũ chưa gắn engagement vẫn xem được từ application tương ứng.
- Tạo engagement từ [chi tiết application](application-details.md). Khi tạo hoặc sửa engagement, tên và ngày bắt đầu là bắt buộc. Phạm vi, ngày kết thúc và nhận xét tổng kết là tùy chọn. Nếu có ngày kết thúc, giá trị phải bằng hoặc sau ngày bắt đầu. Application được cố định sau khi tạo.
- Admin, Lead có membership và Pentester có phân công kiểm thử chọn **Tạo Vulnerability** để mở hộp thoại với engagement hiện tại được chọn sẵn. Hộp thoại từ trang này chỉ nhận engagement đang xem. Backend xác định application từ engagement khi lưu. Luồng xác nhận khi đóng giống [trang Vulnerabilities](vulnerabilities.md).
