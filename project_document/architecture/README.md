# Kiến trúc Vulntrack

Vulntrack dùng **kiến trúc nguyên khối theo module**. Một codebase Django chứa ứng dụng web và tiến trình xử lý nền. PostgreSQL giữ dữ liệu nghiệp vụ, phiên đăng nhập và hàng đợi. Tệp minh chứng và tệp Excel nằm trong kho đối tượng riêng tư.

Thiết kế dành cho một workspace nội bộ có nhiều application. Membership tại application là ranh giới truy cập của Lead, Pentester và Developer. Admin có phạm vi toàn hệ thống. [Đặc tả phân quyền](../function/access-control.md) và [đặc tả chức năng](../function/README.md) là nguồn chuẩn về nghiệp vụ. [Prototype](../ui-demo/index.html) là tham chiếu bố cục và tương tác.

## Công nghệ

| Thành phần | Lựa chọn | Lý do |
|---|---|---|
| Web | Python 3.13, Django 5.2 LTS, Gunicorn | Dùng chung ORM, giao dịch, phiên đăng nhập và migration. Chọn bản vá mới nhất trong nhánh được hỗ trợ khi khóa phụ thuộc. [Vòng đời Django](https://www.djangoproject.com/download/#supported-versions) |
| Giao diện | Django Templates, HTMX, TypeScript cho trình soạn thảo Milkdown | Danh sách, biểu mẫu và quản trị render phía server. HTMX cập nhật từng phần của trang. Milkdown cho phép chỉnh sửa trực quan với Markdown là dữ liệu lưu trữ. [HTMX](https://htmx.org/docs/), [Milkdown](https://github.com/Milkdown/milkdown) |
| Xác thực | Django Auth, django-allauth, SMTP | Đăng ký, xác minh email và đặt lại mật khẩu qua các luồng chuẩn. Dữ liệu nghiệp vụ tiếp tục gắn với ID người dùng. [django-allauth](https://docs.allauth.org/en/latest/account/configuration.html) |
| Dữ liệu | PostgreSQL 17, psycopg 3 | Dùng một database cho giao dịch liên module. Lọc và tìm kiếm ban đầu trong PostgreSQL. [Vòng đời PostgreSQL](https://www.postgresql.org/support/versioning/) |
| Xử lý nền | Procrastinate, openpyxl | Worker dùng hàng đợi PostgreSQL. Tạo Excel theo từng hàng để giữ mức dùng bộ nhớ ổn định. [Procrastinate với Django](https://procrastinate.readthedocs.io/en/stable/howto/django/basic_usage.html), [openpyxl write-only](https://openpyxl.readthedocs.io/en/stable/optimized.html) |
| Triển khai | Nginx, Docker Compose, PostgreSQL và kho riêng tư tương thích S3 | Môi trường phát triển dựng được tại máy. Production có thể dùng dịch vụ PostgreSQL và kho đối tượng được quản lý. |

```mermaid
flowchart LR
    U["Trình duyệt"] --> N["Nginx · HTTPS"]
    N --> W["Django web · Gunicorn"]
    W --> P[("PostgreSQL")]
    W --> S[("Kho đối tượng riêng tư")]
    W --> E["SMTP"]
    B["Worker · cùng image Django"] --> P
    B --> S
```

## Vì sao phù hợp

- Cấp quyền, phân công và đổi trạng thái thường cần đọc nhiều bảng rồi ghi nhất quán. Một giao dịch PostgreSQL bao trọn các bước này.
- Module có chủ sở hữu dữ liệu và điểm gọi rõ ràng. Nhóm có thể sửa biểu mẫu, quy tắc hoặc cách xuất báo cáo mà không nhân bản phân quyền ở nhiều nơi.
- Web và worker có thể tăng số tiến trình độc lập. PostgreSQL và kho đối tượng nằm ngoài tiến trình web nên việc thay web không xóa dữ liệu.
- Một máy chạy web và worker là cấu hình khởi đầu. Mô hình này chấp nhận gián đoạn khi máy chủ web hỏng hoặc khi thay tiến trình duy nhất, và có lộ trình nhân bản web nếu cần mức sẵn sàng cao hơn.

## Tài liệu xây dựng

| Tài liệu | Nội dung |
|---|---|
| [Module và giao diện](modules-and-interfaces.md) | Ranh giới nghiệp vụ, cấu trúc code và hợp đồng HTTP |
| [Dữ liệu và phân quyền](data-and-access-control.md) | Schema, migration, quyền, đồng thời và quản lý minh chứng |
| [Triển khai và vận hành](deployment-and-operations.md) | Hạ tầng, xuất Excel, sao lưu, giám sát, phát hành và tăng tải |
| [Lộ trình xây dựng](implementation-roadmap.md) | Thứ tự triển khai và tiêu chí chấp nhận từng giai đoạn |
| [Rà soát trước triển khai](pre-implementation-review.md) | Các điểm đã sửa và quyết định cần chốt trước khi dựng backend hoặc mở production |
