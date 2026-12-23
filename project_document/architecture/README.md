# Kiến trúc Vulntrack

Vulntrack là **một ứng dụng Django theo module** (modular monolith) chạy bằng Docker Compose. Cùng một tiến trình vừa xử lý nghiệp vụ vừa render giao diện HTML; PostgreSQL 17 giữ toàn bộ dữ liệu; tệp minh chứng nằm trên volume riêng và chỉ tải được qua view có kiểm quyền. Thiết kế nhắm tới một workspace nội bộ 5–10 người dùng đồng thời, nên không có ứng dụng frontend riêng, worker hay hàng đợi.

Membership trên application là ranh giới truy cập của Lead, Pentester và Developer; Admin có phạm vi toàn hệ thống. Nghiệp vụ và quyền theo [đặc tả chức năng](../function/README.md), [đặc tả phân quyền](../function/access-control.md) và [quyết định triển khai](../review/03-implementation-decisions.md).

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [Kiến trúc đang chạy](current-architecture.md) | Sơ đồ, ba container (`db`, `web`, `mailpit`), backend, frontend, PostgreSQL, tệp minh chứng, Excel, email, cấu hình, khác biệt giữa máy phát triển và production, sao lưu |
| [Cấu trúc thư mục](directory-structure.md) | Mỗi thư mục trong repo chứa gì và code mới đặt ở đâu |

## Công nghệ

| Thành phần | Dùng |
|---|---|
| Backend | Python 3.13, Django 5.2; Gunicorn khi chạy production |
| Giao diện | Django Templates render phía server, CSS theo biến theme, một tệp JavaScript thuần; không Node, không bước build |
| Database | PostgreSQL 17 (psycopg 3); cũng giữ phiên đăng nhập và cache |
| Tệp | Thư mục riêng tư trên volume Docker (`/data/private`) |
| Markdown | markdown-it-py tắt HTML, lọc lại bằng nh3 |
| Excel | openpyxl, tạo ngay trong request |
| Tệp tĩnh | WhiteNoise |
| Đóng gói, triển khai | Docker Compose; Nginx giữ HTTPS ở production; Mailpit bắt email khi phát triển |

Lý do chọn mức kiến trúc này nằm ở [đánh giá kiến trúc](../review/02-architecture-assessment.md); các điểm đã đơn giản hóa so với thiết kế trước khi dựng (HTMX, Milkdown, allauth, Procrastinate, S3) được liệt kê ở cuối [Kiến trúc đang chạy](current-architecture.md#khác-với-định-hướng-ban-đầu).
