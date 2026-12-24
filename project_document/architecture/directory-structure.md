# Cấu trúc thư mục

Bản đồ repo Vulntrack: mỗi thư mục chứa gì và code mới nên đặt ở đâu. Cách các phần này chạy cùng nhau (container, database, request) nằm ở [current-architecture.md](current-architecture.md).

## Thư mục gốc

```text
.
├── AGENTS.md                Quy tắc bắt buộc khi sửa code (quy trình 6 bước, phân quyền, kiểm thử)
├── CLAUDE.md                Ghi chú thêm cho Claude Code, dẫn về AGENTS.md
├── README.md                Cách chạy, tài khoản mẫu, lệnh thường dùng, triển khai, sao lưu
├── UserGuide.md             Hướng dẫn sử dụng cho người dùng cuối
├── Makefile                 Lệnh tắt: up, down, logs, test, lint, check, migrations, seed, shell, psql, backup
├── docker-compose.yml       Ba dịch vụ db, web, mailpit và hai volume pgdata, private_media
├── requirements.txt         Thư viện khi chạy: Django, psycopg, gunicorn, whitenoise, markdown-it-py, nh3, openpyxl
├── requirements-dev.txt     Thêm Ruff cho máy phát triển
├── pyproject.toml           Cấu hình Ruff (độ dài dòng 120, bộ luật kiểm tra)
├── .env.example             Mẫu biến môi trường; `make up` tự chép thành .env nếu chưa có
├── .gitignore               Chặn commit bí mật, dump database, tệp Excel, tệp minh chứng
├── .dockerignore            Không đưa .env, tài liệu, môi trường ảo vào image
├── deploy/                  Đóng gói và vận hành
├── backend/                 Toàn bộ mã nguồn ứng dụng
├── project_document/        Đặc tả, rà soát, quyết định, kiến trúc, sơ đồ
└── private/                 Ghi chú riêng trên máy (tài khoản demo…), không commit
```

`.env`, `private/`, `backups/` và `.venv/` chỉ có trên máy, không nằm trong git. Dữ liệu database và tệp minh chứng nằm trong volume Docker, không nằm trong thư mục repo.

## `deploy/`

```text
deploy/
├── Dockerfile               Image web: python:3.13-slim, người dùng không phải root, mặc định chạy Gunicorn
├── entrypoint.sh            Mỗi lần khởi động: migrate, createcachetable, collectstatic, rồi chạy lệnh chính
├── nginx.conf.example       Mẫu reverse proxy HTTPS cho production, kèm các biến .env cần đặt
└── backup.sh                Sao lưu database (pg_dump) và thư mục tệp minh chứng vào ./backups
```

## `backend/`

```text
backend/
├── manage.py
├── config/
│   ├── settings.py          Mọi cấu hình, đọc từ biến môi trường
│   ├── urls.py              Gắn URL của từng app vào đường dẫn gốc
│   └── wsgi.py              Điểm vào cho Gunicorn
├── apps/                    Các module nghiệp vụ (mục dưới)
├── templates/               HTML render phía server (mục dưới)
└── static/vulntrack/        CSS, JavaScript, biểu tượng, font (mục dưới)
```

### `backend/apps/`

Mỗi app có cùng bố cục:

```text
apps/<app>/
├── models.py                Bảng và ràng buộc
├── services.py              Thao tác ghi: giao dịch, khóa bản ghi, kiểm lại quyền, ghi audit
├── forms.py                 Kiểm tra dữ liệu nhập từ form
├── views.py                 Trang trong workspace
├── admin_views.py           Trang trong khu quản trị /admin/ (nếu app có)
├── urls.py                  Đường dẫn của app
├── migrations/              Lịch sử schema; không sửa migration đã phát hành, tạo migration mới
└── tests/                   Test của app
```

Phần riêng của từng app:

```text
apps/
├── core/                    Dùng chung, không có bảng riêng
│   ├── permissions.py       NƠI DUY NHẤT quyết định quyền: visible_*(), get_*_or_404(), AppAccess
│   ├── markdown.py          Render Markdown an toàn; chuyển thành văn bản thuần cho Excel
│   ├── middleware.py        Content-Security-Policy, header bảo mật; hủy phiên khi tài khoản đổi trạng thái
│   ├── ratelimit.py         Giới hạn số lần thử đăng nhập, đăng ký, gửi lại email, quên mật khẩu
│   ├── http.py              login_required, admin_required, phân trang, lấy IP, kiểm tra đường dẫn chuyển tiếp
│   ├── exceptions.py        BusinessRuleError (vi phạm quy tắc), ConflictError (sửa chồng, trả 409)
│   ├── context_processors.py  Theme, mật độ, trạng thái thanh bên cho mọi template
│   ├── templatetags/vt.py   Thẻ và bộ lọc template dùng chung: icon, severity, status, person, vdate, markdown…
│   ├── views.py, urls.py    Trang chủ, tìm kiếm, Quick Guide, xem trước Markdown, /healthz
│   ├── admin_urls.py        Toàn bộ đường dẫn khu quản trị /admin/ (view nằm ở admin_views.py của từng app)
│   ├── management/commands/ seed_demo.py, _demo_data.py: nạp dữ liệu mẫu (`make seed`)
│   └── tests/factories.py   World và các hàm tạo dữ liệu test; test_permissions.py: ma trận quyền
├── accounts/                Tài khoản: model users, đăng ký, xác minh email, đăng nhập, hồ sơ, giao diện
│   ├── backends.py          Đăng nhập bằng tên đăng nhập hoặc email
│   ├── tokens.py, emails.py Liên kết xác minh, lời mời, đặt lại mật khẩu và nội dung email
│   └── signals.py           Ghi mốc phiên khi đăng nhập (để hủy phiên cũ khi cần)
├── applications/            Application, membership, thêm thành viên
├── engagements/             Engagement, tạo, sửa, xuất Excel
├── findings/                Vulnerability, tag, bình luận, lịch sử trạng thái, phân công
│   ├── filters.py           Bộ lọc danh sách và thứ tự mức độ
│   ├── notifications.py     Email thông báo cho người được giao (DEC-35)
│   └── exports.py           Tạo tệp Excel theo engagement và theo bộ lọc danh sách
├── attachments/             Tệp minh chứng: kiểm chữ ký tệp, lưu riêng tư, tải có kiểm quyền, gỡ mềm
└── audit/                   AuditEvent, hàm record(), EmailLog, email_backend.py (ghi nhật ký email), màn hình xem nhật ký audit và email
```

### `backend/templates/`

```text
templates/
├── base.html                Khung trang sau đăng nhập: thanh bên, ô tìm kiếm, menu tài khoản
├── auth_base.html           Khung trang đăng nhập, đăng ký, quên mật khẩu
├── 403.html, 403_csrf.html, 404.html, 500.html   Trang lỗi
├── components/              Mảnh dùng chung: field, form_errors, md_field, vuln_table, vuln_filters, pager, empty, messages
├── core/                    Trang chủ (nội bộ, Developer), tìm kiếm, Quick Guide
├── accounts/                Đăng nhập, đăng ký, xác minh, mật khẩu, hồ sơ, giao diện; email/ chứa nội dung email
├── applications/            Danh sách, chi tiết, sửa thông tin application (_form.html dùng chung với khu quản trị)
├── engagements/             Danh sách, chi tiết, form engagement
├── findings/                Danh sách, chi tiết, tạo, sửa Vulnerability, sửa bình luận, dòng lịch sử trạng thái
└── vtadmin/                 Khu quản trị: users/, applications/, engagements/, vulnerabilities/, tags/, audit/, emails/
```

Tệp bắt đầu bằng `_` là mảnh được `{% include %}` vào trang khác, không tự đứng thành trang.

### `backend/static/vulntrack/`

```text
static/vulntrack/
├── css/tokens.css           Biến màu, khoảng cách, bo góc; mỗi theme một khối [data-theme="…"]
├── css/app.css              Kiểu thành phần, chỉ dùng biến trong tokens.css
├── js/app.js                JavaScript duy nhất, gắn hành vi qua thuộc tính data-*
├── icons.svg                Bộ biểu tượng SVG, gọi bằng thẻ {% icon %}
├── favicon.svg
└── fonts/                   Be Vietnam Pro (woff2) và giấy phép OFL
```

## `project_document/`

```text
project_document/
├── function/                Đặc tả nghiệp vụ
│   ├── README.md            Mục lục và bảng trang theo vai trò
│   ├── access-control.md    Ma trận quyền và bảng chuyển trạng thái
│   ├── database-and-acceptance.md   Tiêu chí nghiệm thu AC-xx
│   ├── roles/               Use case theo vai trò (admin, lead, pentester, developer)
│   ├── pages/               Hành vi từng trang
│   ├── build_docs.py        Gộp roles/ và pages/ thành docs.html
│   └── docs.html            Một trang HTML tĩnh chứa toàn bộ đặc tả (tệp sinh ra, không sửa tay)
├── review/
│   ├── 01-functional-review.md      Điểm chưa hợp lý, use case còn thiếu
│   ├── 02-architecture-assessment.md  Đánh giá kiến trúc theo quy mô thật
│   └── 03-implementation-decisions.md Quyết định đã chốt (DEC-xx) và schema thật; ưu tiên cao nhất
├── architecture/            README.md (mục lục), current-architecture.md, directory-structure.md
├── database/
│   ├── db_ver1.0.sql        Schema tham chiếu ban đầu
│   ├── db_description.md    Mô tả bảng và cột của schema tham chiếu
│   └── migrations/          Ba tệp SQL chỉnh schema tham chiếu; chỉ để tham khảo, schema thật do Django migrations tạo
└── diagrams/                Sơ đồ SVG/PNG (use case, vòng đời, truy cập, ERD)
    └── source/              Script Python sinh sơ đồ (build.py, erd.py, vtdiagram.py)
```

Thứ tự ưu tiên khi các tài liệu mâu thuẫn được ghi ở `AGENTS.md`, mục 1.

## Đặt code mới ở đâu

| Việc cần làm | Đặt ở |
|---|---|
| Quy tắc quyền mới | `apps/core/permissions.py` (thuộc tính `AppAccess` hoặc hàm `visible_*`), kèm test ở `apps/core/tests/test_permissions.py` |
| Thao tác ghi mới | Hàm trong `services.py` của app sở hữu dữ liệu; view chỉ gọi hàm đó |
| Trang mới trong workspace | View trong `views.py`, đường dẫn trong `urls.py`, template trong `templates/<app>/` |
| Trang mới trong khu quản trị | View trong `admin_views.py`, đường dẫn trong `apps/core/admin_urls.py`, template trong `templates/vtadmin/` |
| Thay đổi bảng hoặc cột | `models.py`, rồi `make migrations` sinh tệp trong `migrations/`; ghi vào review 03, mục 6 |
| Thành phần giao diện dùng chung | `templates/components/`; kiểu trong `app.css` |
| Theme mới | Một khối `[data-theme="…"]` trong `tokens.css` và một lựa chọn trong `accounts.models.Theme` (cần migration) |
| Hành vi JavaScript | `static/vulntrack/js/app.js`, gắn qua thuộc tính `data-*`; không viết script trong template |
| Biểu tượng mới | Một `<symbol>` trong `static/vulntrack/icons.svg` |
| Dữ liệu mẫu | `apps/core/management/commands/_demo_data.py` và `seed_demo.py` |
| Dữ liệu cho test | Hàm trong `apps/core/tests/factories.py`; test không dựa vào dữ liệu mẫu |
