# Dữ liệu và phân quyền

## Schema và migration

Dùng [schema hiện tại](../database/db_ver1.0.sql) và [lịch sử migration SQL](../database/migrations/) làm tham chiếu thiết kế. Từ lúc khởi tạo backend, **Django migrations là nguồn tạo và nâng cấp schema**. Môi trường mới chạy chuỗi migration Django trên database trống. File SQL khởi tạo dùng khi cần dựng riêng schema tham chiếu và đã bao gồm cấu trúc từ các migration SQL.

| Điểm cần giữ hoặc bổ sung | Thiết kế |
|---|---|
| Người dùng | Khai báo `AUTH_USER_MODEL` trong migration đầu tiên của accounts. Giữ UUID, họ tên, global role và `is_active`. Email và username duy nhất không phân biệt hoa thường. Username giữ cố định sau khi tạo và PostgreSQL từ chối thao tác sửa. Lưu email đang chờ cùng mã yêu cầu trên người dùng cho đến khi xác minh. |
| Membership | Giữ vai trò `owner` trong `application_members`. Khóa chính gồm application, user và app role. Unique index có điều kiện bảo đảm mỗi người có tối đa một vai trò nghiệp vụ ngoài owner trên cùng application. |
| Khóa ghép | Dùng `CompositePrimaryKey` cho `application_members` và `vulnerability_tags`. Truy vấn qua khóa thành phần. API và UI dùng ID của các đối tượng liên quan. [Giới hạn khóa ghép trong Django](https://docs.djangoproject.com/en/5.2/topics/composite-primary-key/) |
| Trạng thái và vai trò | Trong schema Django, dùng `TextChoices` cùng `CHECK` ở database để giữ tập giá trị từ SQL tham chiếu và quản lý thay đổi bằng migrations. |
| Application và engagement | Giữ `active/archived`. FK ghép `(engagement_id, application_id)` bảo vệ quan hệ. Khi tạo Vulnerability, service yêu cầu engagement đang hoạt động và suy ra application. Cột `engagement_id` vẫn cho phép `NULL` để giữ báo cáo cũ và quan hệ `ON DELETE SET NULL` khi engagement bị xóa cứng. |
| Vulnerability | Giữ Markdown trong năm cột `TEXT`, UUID làm khóa ngoại, mã Vulnerability duy nhất để hiển thị và ràng buộc `affected_assets` là mảng. Thêm `revision` cho cập nhật có kiểm soát đồng thời. Dùng bộ đếm theo application để cấp mã trong giao dịch. |
| Audit và export | Thêm `audit_events` và `export_jobs` qua migration. Audit ghi ID tác nhân, hành động, ID đối tượng, kết quả và thời gian. Dữ liệu trước và sau chỉ gồm trường cần truy vết như vai trò, trạng thái và ID người phụ trách. |
| Minh chứng | Dùng `storage_key` riêng tư, kích thước, loại tệp đã kiểm tra, checksum và trạng thái tệp. Nếu nhập bảng cũ, đối chiếu `file_url` với đối tượng có thật rồi chuyển sang storage key. |

Nếu đã có dữ liệu, tạo bản sao nguồn, xác định migration nào đã áp dụng rồi chạy thử quy trình nhập sang schema Django mới. Giữ UUID và lịch sử, dùng các giá trị chuỗi tương ứng cho enum, chuyển owner cũ sang membership nếu nguồn còn cột cũ. Kiểm tra số hàng, khóa ngoại, email trùng, quyền, trạng thái và đối chiếu tệp trước khi chuyển lưu lượng. Tài khoản nguồn chưa có thông tin xác thực phải thiết lập mật khẩu qua luồng của Django. Cửa sổ chuyển đổi cuối cùng tạm dừng ghi vào hệ cũ để có nguồn nhất quán.

## Xác thực và kiểm tra quyền

1. Đăng nhập bằng username hoặc email đã xác minh. Tài khoản tự đăng ký có global role `developer` và chưa có membership. Chỉ thao tác quản trị đã được cấp quyền mới thay đổi global role. Gắn người dùng với UUID vì email có thể thay đổi. Giữ email chính đã xác minh cho đến khi địa chỉ mới được xác minh. Áp dụng cùng luồng cho thay đổi từ hồ sơ và từ Django Admin.
2. Dùng session lưu ở server. Cookie qua HTTPS với `Secure`, `HttpOnly` và `SameSite=Lax` cho cookie phiên. Kiểm tra CSRF cho form và yêu cầu ghi bằng HTMX hoặc JavaScript. Giới hạn tần suất đăng nhập, đăng ký và gửi lại email.
3. Khi nhận request, tải lại trạng thái tài khoản và kiểm tra membership hiện hành trên application. Áp dụng cùng điều kiện cho trang chi tiết, tìm kiếm, số đếm, tệp, dữ liệu gợi ý và export. Lọc trước khi sắp xếp, đếm và phân trang. Dùng `session_epoch` trên người dùng và trong phiên để vô hiệu hóa mọi phiên cũ khi khóa tài khoản hoặc xác nhận đổi email. Tăng epoch trong cùng giao dịch với thay đổi. Sau khi mở khóa phải đăng nhập lại.
4. Developer xem báo cáo đã công bố và hình chiếu cơ bản của engagement. Chọn tập trường ở backend trước khi render HTML hoặc JSON. Owner là membership để truy cập trong phạm vi application, còn quyền thao tác theo global role và vai trò nghiệp vụ.
5. Admin cấp owner hoặc Developer. Lead chỉ cấp Developer trong application mình có membership. Tra đúng email đã chuẩn hóa của tài khoản hoạt động và đã xác minh. View, service và worker dùng chung quy tắc truy cập theo [ma trận phân quyền](../function/access-control.md).

Truy vấn danh sách và tìm kiếm bắt đầu bằng `QuerySet` đã lọc quyền. Truy vấn theo ID phải lấy từ tập này trước khi kiểm tra quyền ghi. Tìm kiếm MVP theo mã, tiêu đề, tên application, tên engagement và nhãn. Phân trang với thứ tự ổn định có ID phá hòa. Ưu tiên index membership theo user, engagement theo application và báo cáo theo application, engagement, trạng thái dựa trên kế hoạch truy vấn.

## Tính nhất quán khi ghi

- Khi tạo bản nháp, service đọc lại tài khoản, khóa application và engagement, kiểm tra trạng thái và phân công rồi cấp mã và ghi lịch sử trong cùng giao dịch. Giá trị application đến từ engagement đã kiểm tra.

- Phân công khóa người thao tác và người nhận theo ID, rồi khóa application và báo cáo. Service kiểm tra revision và cấp hoặc nâng membership `dev_maintainer` trong giao dịch lưu người phụ trách và hạn xử lý. Chuyển hoặc bỏ phân công giữ membership. Biểu mẫu tạo và sửa Vulnerability cũng ghi liên kết tag và tag mới trong giao dịch lưu báo cáo.
- Chuyển trạng thái dùng `transaction.atomic()`, kiểm tra lại tài khoản, membership và revision tại thời điểm ghi. Ghi `vuln_status_logs`, trạng thái, `final_comment`, `fixed_at` và revision cùng giao dịch. Chỉ trạng thái đích `fixed` hoặc `wont_fix` yêu cầu kết luận. Lịch sử giữ kết luận của mỗi lần đóng để có thể xem sau khi mở lại. Trả `409` khi form dựa trên revision cũ. [Giao dịch Django](https://docs.djangoproject.com/en/5.2/topics/db/transactions/)
- Cấp hoặc thu hồi membership, phân công và vô hiệu hóa tài khoản phải tuần tự hóa các lần ghi tranh chấp. Thứ tự khóa chung cho những bản ghi cần thay đổi là users theo ID, applications theo ID, engagements, rồi vulnerabilities. Sau khi khóa, kiểm tra lại quyền người thao tác và điều kiện của người nhận. Thu hồi hoặc vô hiệu hóa thì bỏ phân công mất hiệu lực trên báo cáo chưa đóng ngay trong giao dịch. Các thao tác thay đổi danh sách Admin hoạt động lấy cùng một khóa cấp giao dịch trước khi đếm để bảo vệ Admin cuối cùng.
- Xóa mềm cập nhật trạng thái của bản ghi được yêu cầu. Application lưu trữ ẩn cây dữ liệu khỏi workspace. Engagement lưu trữ ẩn liên kết của đợt, còn báo cáo vẫn đọc được qua application đang hoạt động. Ghi audit trong cùng giao dịch với thao tác ghi tương ứng. Tài khoản runtime chỉ có quyền thêm sự kiện audit. Công việc lưu giữ theo kỳ dùng tài khoản riêng.

## Markdown và minh chứng

Milkdown sửa năm trường theo tập cú pháp đã chốt gồm đoạn văn, tiêu đề, danh sách, định dạng chữ, liên kết, code block và ảnh. Server kiểm tra Markdown theo tập cú pháp đó, tắt HTML thô khi render và kiểm tra URL ảnh. Preview và trang chi tiết dùng cùng pipeline render. Các mẫu nghiệm thu cần kiểm tra vòng đọc, sửa, lưu và mở lại đối với cả năm trường.

- Ảnh tải lên dùng URL nội bộ theo ID attachment trong Markdown. Khi lưu báo cáo, kiểm tra attachment thuộc đúng Vulnerability và đã sẵn sàng. Với báo cáo mới, lưu nháp trước rồi tải ảnh lên để có đối tượng cha.
- Ảnh trực tuyến dùng HTTPS theo đặc tả. Trình duyệt tải ảnh mà không gửi referrer. Server không tải URL ảnh từ người dùng. UI có trạng thái thay thế khi ảnh ngoài không còn truy cập được.
- Nhận tệp theo giới hạn loại và dung lượng. Kiểm tra loại thực tế, sinh storage key và lưu ở kho riêng tư. Attachment chưa kiểm tra không được đọc. Tệp đính kèm tải qua endpoint xác thực với quyền Vulnerability cha. Backend stream tệp với giới hạn thời gian và tài nguyên. Tệp ngoài danh sách ảnh cho phép được phục vụ dưới dạng download.
- Database và kho đối tượng có vòng đời ghi riêng. Chỉ chuyển tệp sang trạng thái sẵn sàng sau khi ghi và kiểm tra xong. Tác vụ định kỳ dọn bản ghi tải dở và đối tượng mồ côi sau khoảng chờ. Đối chiếu lại trạng thái trước khi dọn để tránh xóa tệp đang được lưu.
