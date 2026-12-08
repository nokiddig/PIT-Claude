# Rà soát trước triển khai

Phạm vi gồm đặc tả theo trang và vai trò, phân quyền, schema và migration SQL, kiến trúc Django và prototype tĩnh. Kết quả dưới đây dựa trên mã và tài liệu trong repo. Backend và hạ tầng production chưa được dựng.

## Các điểm đã xử lý

| Vấn đề | Cách xử lý | Cần xác nhận khi xây dựng |
|---|---|---|
| Hai khóa ngoại cũ cho phép gắn Vulnerability với engagement của application khác. `affected_assets` chấp nhận cả JSON không phải mảng. | Thêm FK ghép và CHECK trong schema. Migration 003 nâng cấp database tham chiếu cũ. Tách rõ cách dựng mới và chạy migration còn thiếu. [Đối chiếu database](../function/database-and-acceptance.md) | Chạy trên PostgreSQL 17 với dữ liệu mới và bản sao dữ liệu cũ nếu có. Kiểm tra cả trường hợp engagement trống và xóa engagement. |
| Điều kiện Admin, Lead, Pentester và Developer khác nhau giữa một số mô tả trang và bảng chuyển trạng thái. | Đặt một quy tắc chuẩn. Lead cần membership. Pentester cần vai trò kiểm thử để sửa hoặc chuyển trạng thái. Developer có membership đọc phần đã công bố và cần `dev_maintainer` để chuyển trạng thái được phép. [Ma trận quyền](../function/access-control.md) | Test từng cặp vai trò và membership trên hai application, gồm URL trực tiếp, danh sách và tệp. |
| Phiên cũ của demo có thể hoạt động lại khi bật tài khoản. Luồng đổi email trong đặc tả chưa yêu cầu xác minh địa chỉ mới. | Demo kiểm tra số phiên của tài khoản. Kiến trúc yêu cầu thu hồi phiên khi vô hiệu hóa hoặc xác nhận đổi email. [Thiết kế xác thực](data-and-access-control.md#xác-thực-và-kiểm-tra-quyền) | Kiểm tra nhiều phiên, đổi email sai hoặc trùng, mở khóa tài khoản và bảo vệ Admin cuối cùng có thể đăng nhập. |
| Người soạn nháp chưa thấy rõ nội dung nào sẽ được chia sẻ khi công bố. | Prototype minh họa bước xác nhận. Ứng dụng Django hiển thị nhắc nhở trong khối trạng thái, cùng nút cập nhật. [Vòng đời báo cáo](../function/access-control.md#chuyển-trạng-thái) | Xác nhận có cần bình luận hoặc minh chứng nội bộ riêng trước khi dùng dữ liệu thật. |

## Các quyết định và việc cần làm tiếp

| Mức ưu tiên | Hạng mục | Hướng xử lý |
|---|---|---|
| Trước khi xây module quyền | **Lead tham gia application mà không làm owner.** Enum hiện tại chưa có app role riêng cho Lead. | MVP dùng Admin cấp membership `owner` cho Lead, nên Lead xuất hiện trong danh sách đầu mối. Nếu cần phân biệt người điều phối với người sở hữu, chốt app role riêng trước khi định nghĩa Django models và test phân quyền. |
| Trước khi mở cho cả đội | **Đăng ký và phạm vi nội dung chia sẻ.** Thiết kế có đăng ký email, nhưng chưa chốt ai được phép tự đăng ký. Mọi độc giả được cấp quyền của báo cáo đã công bố đọc được nội dung chia sẻ. | Chốt đăng ký theo miền email, thư mời hoặc tự đăng ký có xác minh. Dùng dữ liệu giả cho đến khi đã chốt chính sách chia sẻ, lưu giữ và cách xử lý ảnh ngoài có thể tạo kết nối tới bên thứ ba. |
| Trước khi nghiệm thu MVP | **Prototype có ít chức năng hơn đặc tả.** Ví dụ thiếu tạo nháp mới, chỉnh sửa engagement, thu hồi membership, sửa bình luận và phân trang. | Dùng prototype để duyệt bố cục và một số tương tác. Xây và nghiệm thu các luồng còn lại theo [đặc tả](../function/README.md) và [lộ trình](implementation-roadmap.md). |
| Trước khi đưa lên production | **Lưu tệp, xử lý nền và phục hồi mới là thiết kế.** | Chốt nơi chạy, SMTP, kho đối tượng, giới hạn upload, thời hạn lưu minh chứng và người chịu trách nhiệm vận hành. Kiểm tra job retry, sao lưu và phục hồi cả database lẫn minh chứng trên staging. [Hướng dẫn vận hành](deployment-and-operations.md) |
