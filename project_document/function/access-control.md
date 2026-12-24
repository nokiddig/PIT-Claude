# Phân quyền và vòng đời Vulnerability

## Phạm vi truy cập

Mọi trang nghiệp vụ yêu cầu đăng nhập bằng tài khoản đang hoạt động (`users.is_active = true`). Quyền đi từ `users.global_role`, sau đó xét `application_members` cho từng application theo bảng dưới đây.

Admin có phạm vi toàn hệ thống. Các vai trò còn lại chỉ thấy dữ liệu của application đang hoạt động mà họ có membership. Tài khoản tự đăng ký có vai trò Developer và bắt đầu với workspace trống.

| Tài nguyên hoặc thao tác | Admin | Lead | Pentester | Developer |
|---|---|---|---|---|
| Màn hình quản lý Vulnerability, applications, engagements, users | Có | — | — | — |
| Xem nhật ký audit và nhật ký email (email tài khoản không có nội dung) | Có | — | — | — |
| Xem application | Tất cả | Theo membership | Theo membership | Theo membership |
| Tạo application, quản lý membership | Tất cả | — | — | — |
| Sửa thông tin application (tên, mô tả, đội phụ trách, mức quan trọng; mã giữ cố định) | Tất cả | Application đang hoạt động có membership | — | — |
| Thêm Developer bằng email | Tất cả | Application có membership | — | — |
| Đổi Maintainer ↔ Viewer, thu hồi membership Developer | Tất cả | Application đang hoạt động có membership | — | — |
| Thêm owner bằng email | Tất cả | — | — | — |
| Xóa mềm và khôi phục application hoặc engagement | Tất cả | — | — | — |
| Xem engagement | Tất cả | Theo membership | Theo membership | Tên, application, ngày và báo cáo đã công bố của application có membership |
| Xuất Excel Vulnerability của engagement đang hoạt động | Có | Theo membership | Theo membership | — |
| Xuất Excel danh sách Vulnerability theo bộ lọc đang chọn (không gồm nháp) | Có | Báo cáo của application có membership | Báo cáo của application có membership | — |
| Tạo, sửa engagement | Tất cả | Theo membership | — | — |
| Xem và bình luận trên báo cáo đã công bố | Tất cả | Theo membership | Theo membership | Theo membership |
| Xem báo cáo nháp nội bộ | Tất cả | Theo membership | Theo membership | — |
| Tạo nháp Vulnerability trong engagement đang hoạt động | Application đang hoạt động | Application đang hoạt động có membership | Application đang hoạt động có `app_role = pentester` | — |
| Sửa nội dung, mức độ, CVSS, tài sản và engagement liên kết của Vulnerability | Application đang hoạt động, kể cả báo cáo đã đóng | Theo membership của application đang hoạt động, kể cả báo cáo đã đóng | Báo cáo chưa đóng trong application có `app_role = pentester` | — |
| Chọn tag và thêm tag mới trong biểu mẫu tạo hoặc sửa Vulnerability | Theo quyền tạo hoặc sửa | Theo quyền tạo hoặc sửa | Theo quyền tạo hoặc sửa | — |
| Giao việc và cập nhật hạn xử lý của Vulnerability chưa đóng | Tất cả | Theo membership | Application có `app_role = pentester` | — |
| Tải lên minh chứng cho báo cáo chưa đóng | Tất cả | Theo membership | Application có `app_role = pentester` | — |
| Đổi trạng thái Vulnerability | Sang bất kỳ trạng thái khác | Sang bất kỳ trạng thái khác theo membership | Sang bất kỳ trạng thái khác nếu có `app_role = pentester` tại application | Chỉ Maintainer được giao báo cáo và chỉ theo bảng bên dưới |
| Xem hồ sơ tài khoản đang hoạt động đã xác minh email | Có | Có | Có | Có |
| Sửa hồ sơ | Hồ sơ của mình | Hồ sơ của mình | Hồ sơ của mình | Hồ sơ của mình |

- Vulnerability đã công bố là Vulnerability ở bất kỳ trạng thái nào sau `draft`. `fixed` và `wont_fix` là hai trạng thái đã đóng. Bình luận vẫn mở cho người có quyền xem.
- Chỉ tác giả được sửa bình luận của mình khi vẫn có quyền xem Vulnerability. Hệ thống gắn `is_edit` khi sửa. Mỗi người có quyền đọc bản báo cáo cũng có quyền đọc bình luận, lịch sử hiển thị và tải minh chứng của bản báo cáo đó.
- Khi giao Vulnerability cho Developer đang hoạt động và đã xác minh email, hệ thống cấp `dev_maintainer` cùng giao dịch. Chuyển hoặc bỏ phân công giữ membership. Maintainer được chuyển trạng thái theo quyền Developer trên báo cáo đang được giao cho mình. Việc thu hồi membership hoặc vô hiệu hóa tài khoản vẫn dọn phân công trên báo cáo chưa đóng.
- Mỗi application có thể có nhiều owner qua `application_members.app_role = owner`. Một người có thể đồng thời là owner và có một app role nghiệp vụ. Membership owner cho phép người đó vào application theo quyền của global role hiện có. Quyền của Admin, Lead và `dev_maintainer` vẫn theo bảng trên.
- Với tập app role hiện tại, Admin thêm Lead vào application bằng membership `owner`. Các app role `pentester`, `dev_maintainer` và `dev_viewer` dùng cho các global role tương ứng.
- Nút **Thêm thành viên** có trên danh sách và trang chi tiết Vulnerability, Applications và Engagements. Từ trang chi tiết, application được chọn sẵn. Admin thêm owner hoặc Developer đang hoạt động. Lead thêm Developer đang hoạt động trong application của mình. Tra tài khoản theo email đầy đủ và chuẩn hóa. Từ chối membership trùng hoặc xung đột. Thông báo lỗi cho biết email chưa đăng ký hay chưa xác minh, nên người dùng ô này dò được ai đã có tài khoản; rủi ro được chấp nhận vì chỉ Admin và Lead dùng được ô này (review B-06).
- Lead đổi Maintainer ↔ Viewer hoặc thu hồi membership Developer ngay tại khung Nhóm làm việc của trang chi tiết application mình có membership (DEC-33). Lead không chạm owner, Lead, Pentester. Rời `dev_maintainer` (đổi sang Viewer hoặc thu hồi) bỏ các phân công chưa đóng của người đó trên application; hộp xác nhận nêu số phân công sẽ bị bỏ.
- Email thông báo (DEC-35) chỉ gửi cho người được giao báo cáo: khi được giao, khi bản nháp đã giao cho họ được công bố, và khi có bình luận không nội bộ của người khác. Không gửi về bản nháp, bình luận nội bộ hay báo cáo họ không còn quyền xem. Email chỉ có mã báo cáo và liên kết; mở liên kết vẫn cần đăng nhập và quyền xem.
- Người được đọc báo cáo thấy tên và email liên hệ của reporter, các owner và các Developer đang hoạt động của application đó. Với đầu mối đã vô hiệu hóa, hiển thị tên lịch sử và trạng thái tài khoản.
- Trang workspace và API chỉ công bố các application có `status = active`. Khi application bị xóa mềm, engagements và Vulnerability con cũng bị ẩn khỏi workspace, tìm kiếm, tải tệp và xuất báo cáo. Việc này giữ nguyên trạng thái và các quan hệ ở bản ghi con. Khi khôi phục application, các engagement còn ở `archived` tiếp tục bị ẩn.
- Xóa mềm riêng engagement giữ nguyên Vulnerability và khóa liên kết. Vulnerability vẫn đọc được theo quyền của application đang hoạt động. Trang chi tiết và API Vulnerability bỏ liên kết engagement đã xóa mềm khỏi phản hồi thông thường. Admin xem và khôi phục bản ghi đã xóa mềm trong khu vực `/admin`.
- Năm trường nội dung báo cáo `description`, `technical_details`, `poc`, `impact`, `recommendation` lưu Markdown trong cột `TEXT`. Ảnh trực tuyến chỉ nhận URL `https`; ảnh offline được lưu thành attachment riêng tư và tham chiếu bằng ID trong nội dung. Endpoint phục vụ attachment phải kiểm tra lại quyền xem vulnerability cha. Bộ render lọc HTML nguy hiểm, vô hiệu hóa scheme như `javascript:`, và không tải URL ngoài từ server.
- Với Developer, chỉ trả tên, application và mốc thời gian của engagement trong phạm vi membership. Danh sách trong engagement chỉ có Vulnerability đã công bố. Phạm vi kiểm thử, kết luận nội bộ và Excel chỉ dành cho vai trò nội bộ đủ quyền.
- Khi đưa báo cáo ra khỏi `draft`, Developer đủ quyền có thể xem báo cáo, bình luận, lịch sử và minh chứng hiện có. Đưa báo cáo về `draft` sẽ ẩn các nội dung đó khỏi Developer. Hệ thống hiển thị nhắc nhở về phạm vi chia sẻ tại bản nháp.

## Chuyển trạng thái

Trong bảng này, **nhóm xử lý** gồm Admin, Lead có membership trên application và Pentester có `app_role = pentester` trên application. **Maintainer** là Developer đang hoạt động có `app_role = dev_maintainer` và được giao Vulnerability.

| Từ | Sang | Ai thực hiện | Điều kiện và kết quả |
|---|---|---|---|
| Tạo mới | `draft` | Nhóm xử lý | Lưu tác giả và bản ghi trạng thái đầu tiên với `old_status = NULL`. |
| Bất kỳ trạng thái khác đích | `draft`, `new`, `in_progress`, `in_review` | Nhóm xử lý | Chọn trạng thái và bấm **Cập nhật trạng thái**. Khi mở lại từ `fixed` hoặc `wont_fix`, kết luận và mốc đóng hiện hành được xóa. Kết luận của lần đóng xem trong lịch sử. |
| Bất kỳ trạng thái khác đích | `fixed` hoặc `wont_fix` | Nhóm xử lý | Bắt buộc nhập **Ghi chú**; ghi chú này là kết luận (Final comment), được lưu vào `final_comment` và lịch sử. Chỉ `fixed` đặt `fixed_at`. |
| `new` | `in_progress` | Maintainer | Bắt đầu xử lý báo cáo được giao. |
| `in_progress` | `in_review` | Maintainer | Đưa báo cáo được giao sang chờ kiểm tra lại. |

Backend kiểm tra membership theo application, trạng thái hiện hành, quyền và điều kiện trước khi ghi. Form có một ô Ghi chú và một nút cập nhật; ô Ghi chú chỉ bắt buộc khi đóng báo cáo và khi đó trở thành Final comment. Backend lưu trạng thái, dấu thời gian, kết luận và `vuln_status_logs` trong cùng giao dịch. Nếu revision đã thay đổi, hệ thống trả `409` và hiển thị trạng thái mới nhất.

## Kiểm tra quyền ở API

- Dùng cùng một quy tắc cho trang chi tiết, danh sách, tìm kiếm, đếm kết quả, gợi ý, liên kết và tải tệp. Lọc quyền trước khi phân trang, tổng hợp hoặc dựng dữ liệu trả về.
- Dùng `404` cho tài nguyên ngoài phạm vi hiển thị. Dùng `403` cho màn hình quản trị hoặc thao tác ghi mà người dùng thiếu quyền. Yêu cầu chưa xác thực nhận `401` từ API hoặc được chuyển đến luồng đăng nhập ở giao diện.
- Kiểm tra lại vai trò, trạng thái tài khoản và membership khi xử lý yêu cầu, kể cả khi người dùng đã mở trang hoặc giữ liên kết từ trước. Tệp lấy qua endpoint kiểm tra quyền trên Vulnerability cha, trong kho lưu trữ riêng tư.
