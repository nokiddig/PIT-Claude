# Đặc tả chức năng hệ thống theo dõi Vulnerability

Tài liệu mô tả ứng dụng Vulntrack và dùng [schema PostgreSQL](../database/db_ver1.0.sql) cùng [mô tả database](../database/db_description.md) làm tham chiếu. `Application` đại diện cho đối tượng được quản lý, có thể là web app, server hoặc mobile app. `Engagement` là một đợt kiểm thử của một application. Khi tạo Vulnerability mới, chọn engagement để hệ thống xác định application. Báo cáo cũ chưa gắn engagement vẫn xem được theo quyền application.

## Luồng làm việc

1. Admin tạo application, cấp quyền thành viên và quản lý tài khoản. Admin hoặc Lead tạo engagement khi cần theo dõi một đợt kiểm thử.
2. Người dùng đăng ký bằng username và email rồi được cấp quyền qua membership. Pentester lập báo cáo trong engagement thuộc application được phân công kiểm thử.
3. Developer có quyền trên application đọc báo cáo đã công bố và trao đổi trong bình luận. 
4. Admin, Lead hoặc Pentester được phân công kiểm thử xác nhận kết quả kiểm tra lại. Hệ thống lưu từng lần chuyển trạng thái để truy vết.

## Use case theo vai trò

| Vai trò | Tài liệu |
|---|---|
| Admin | [Quản trị danh mục, người dùng và Vulnerability](roles/admin.md) |
| Lead | [Điều phối engagement và theo dõi tình trạng các task và Vulnerability. ](roles/lead.md) |
| Pentester | [Lập báo cáo Vulnerability và kiểm tra lại sau khi dev fix.](roles/pentester.md) |
| Developer | [Theo dõi và trao đổi trong application được cấp quyền](roles/developer.md) |

## Chức năng theo trang

| Trang | Admin | Lead | Pentester | Developer |
|---|---|---|---|---|
| [Đăng nhập và đăng ký](pages/authentication.md) | Đăng nhập | Đăng nhập | Đăng nhập | Đăng ký bằng email và đăng nhập |
| [Quick Guide](pages/quick-guide.md) | Xem | Xem | Xem | Xem, kể cả trước khi đăng nhập |
| [Trang chủ](pages/home.md) | Xem tổng quan, tạo application | Xem tổng quan theo membership | Xem tổng quan theo membership | Xem application và Vulnerability đã công bố theo membership |
| [Tìm kiếm](pages/search.md) | Vulnerability, application, engagement | Vulnerability, application, engagement | Vulnerability, application, engagement | Application, engagement và Vulnerability đã công bố theo membership |
| [Vulnerabilities](pages/vulnerabilities.md) | Xem danh sách và tạo bản nháp theo engagement | Xem danh sách và tạo bản nháp theo membership | Xem danh sách và tạo bản nháp nếu được phân công kiểm thử | Xem báo cáo đã công bố theo membership |
| [Engagements](pages/engagements.md) | Danh sách engagement đang hoạt động | Danh sách theo membership | Danh sách theo membership | Danh sách thông tin cơ bản theo membership |
| [Chi tiết application](pages/application-details.md) | Xem, sửa application và tạo engagement | Xem, sửa thông tin application, mở engagement liên quan và tạo engagement | Xem application và mở engagement liên quan | Xem application, engagement và báo cáo đã công bố theo membership |
| [Chi tiết engagement](pages/engagement-details.md) | Xem, sửa và xuất Excel | Xem, sửa và xuất Excel | Xem và xuất Excel, tạo báo cáo liên kết khi được phân công trên application | Xem thông tin cơ bản và báo cáo đã công bố theo membership |
| [Chi tiết Vulnerability](pages/vulnerability-details.md) | Xem, sửa, phân công và bình luận | Xem, sửa và phân công theo membership | Xem theo membership. Sửa, phân công và retest theo quyền kiểm thử | Xem và bình luận báo cáo đã công bố theo membership. `dev_maintainer` chuyển trạng thái theo ma trận |
| [Hồ sơ cá nhân](pages/profile.md) | Hồ sơ của mình | Hồ sơ của mình | Hồ sơ của mình | Hồ sơ của mình |
| [Quản lý Vulnerability](pages/manage-vulnerabilities.md) | Có | — | — | — |
| [Quản lý applications](pages/manage-applications.md) | Có | — | — | — |
| [Quản lý engagements](pages/manage-engagements.md) | Có | — | — | — |
| [Quản lý users](pages/manage-users.md) | Có | — | — | — |

Thanh bên có **Applications**, **Engagements**, **Vulnerabilities** và các mục theo quyền. Nút **Tạo Vulnerability** có trên trang **Vulnerabilities** và **Chi tiết engagement**. Khu vực quản trị có [đường dẫn riêng](pages/admin.md) tại `/admin`.

[Quy tắc phân quyền và vòng đời Vulnerability](access-control.md) áp dụng chung cho các trang và API. Nội dung `description`, `technical_details`, `poc`, `impact` và `recommendation` dùng Markdown, bao gồm ảnh trực tuyến qua URL HTTPS và ảnh tải lên có kiểm tra quyền. [Đối chiếu database và tiêu chí nghiệm thu](database-and-acceptance.md) ghi các điểm cần triển khai hoặc kiểm tra thêm.
