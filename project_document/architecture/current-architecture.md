# Kiến trúc đang chạy

Tài liệu này mô tả Vulntrack **như đang chạy trong repo**: các container, database, backend, frontend và cách chúng nối với nhau. Tài liệu mô tả lại những gì code đang làm; khi mâu thuẫn với quyết định đã chốt thì theo [quyết định triển khai](../review/03-implementation-decisions.md) (thứ tự ưu tiên ở `AGENTS.md`, mục 1). Cấu trúc thư mục mã nguồn nằm ở [directory-structure.md](directory-structure.md).

## Tóm tắt

- **Một ứng dụng Django** (Python 3.13, Django 5.2) vừa là backend vừa sinh giao diện. Không có ứng dụng frontend riêng, không có Node/npm, không có bước build: trình duyệt nhận HTML do server render, kèm một tệp CSS giao diện, một tệp CSS thành phần và một tệp JavaScript.
- **Một database PostgreSQL 17** giữ toàn bộ dữ liệu: nghiệp vụ, phiên đăng nhập, bộ đếm chống dò mật khẩu và nhật ký audit. Không có Redis, không có hàng đợi.
- **Tệp minh chứng** nằm trên một volume Docker (`/data/private`), chỉ tải được qua view có kiểm quyền.
- **Docker Compose** (project `vulntrack`) chạy ba dịch vụ: `db`, `web`, `mailpit`. Mailpit chỉ dùng khi phát triển để bắt email.
- Quy mô mục tiêu là 5–10 người dùng đồng thời ([review 02](../review/02-architecture-assessment.md)), nên mọi việc, kể cả xuất Excel, chạy đồng bộ trong request.

## Sơ đồ

### Máy phát triển

```mermaid
flowchart LR
    B["Trình duyệt<br/>HTML + CSS + app.js"]
    H["Máy chủ<br/>psql, DBeaver…"]
    subgraph compose["docker compose · project vulntrack"]
        W["web · Django 5.2<br/>runserver, tự nạp lại code"]
        D[("db · PostgreSQL 17")]
        M["mailpit<br/>SMTP giả + giao diện xem thư"]
        V1[("volume pgdata")]
        V2[("volume private_media<br/>/data/private")]
    end
    B -- "HTTP :8000" --> W
    B -. "xem thư :8025" .-> M
    W -- "db:5432" --> D
    D --- V1
    W -- "đọc, ghi tệp" --> V2
    W -- "SMTP mailpit:1025" --> M
    H -. "127.0.0.1:55433" .-> D
```

### Production (theo `deploy/nginx.conf.example`)

```mermaid
flowchart LR
    B["Trình duyệt"] -- "HTTPS :443" --> N["Nginx<br/>TLS, HSTS, body tối đa 25 MB"]
    N -- "HTTP 127.0.0.1:8000" --> W["web · Gunicorn 3 worker<br/>code nằm trong image"]
    W --> D[("PostgreSQL 17")]
    W --> V[("Tệp minh chứng<br/>/data/private")]
    W --> S["Máy chủ SMTP thật"]
```

## Các container

| Dịch vụ | Image | Cổng trên máy | Dữ liệu | Vai trò |
|---|---|---|---|---|
| `web` | `vulntrack-web`, build từ `deploy/Dockerfile` (`python:3.13-slim`) | `${WEB_BIND:-127.0.0.1}:8000` | Volume `private_media` gắn vào `/data/private` | Chạy Django: trang HTML, tệp tĩnh, tải tệp minh chứng, xuất Excel, gửi email |
| `db` | `postgres:17` | `127.0.0.1:55433` → 5432 | Volume `pgdata` | Database duy nhất `vulntrack`. Có healthcheck `pg_isready`; `web` chỉ khởi động khi `db` đã sẵn sàng |
| `mailpit` | `axllent/mailpit` | `127.0.0.1:8025` (giao diện); SMTP 1025 chỉ trong mạng compose | Không | Bắt mọi email (xác minh, lời mời, đặt lại mật khẩu, thông báo) khi phát triển |

- Tên volume thật trên máy: `vulntrack_pgdata`, `vulntrack_private_media`. `make down` (`docker compose down`) dừng container và **giữ** hai volume này; xóa volume là xóa dữ liệu.
- Mặc định mọi cổng chỉ mở cho chính máy (`127.0.0.1`). Muốn máy khác trong mạng vào được trang web, đặt `WEB_BIND=0.0.0.0` trong `.env`; khi đó trang chạy HTTP thường, không mã hóa, nên chỉ làm trong mạng tin cậy.
- Các container nói chuyện với nhau bằng tên dịch vụ: `web` gọi database ở `db:5432` và SMTP ở `mailpit:1025`.

### Khởi động container `web`

`deploy/entrypoint.sh` chạy mỗi lần container khởi động, rồi mới chạy lệnh chính:

1. `manage.py migrate`: áp migration còn thiếu (bỏ qua khi đặt `SKIP_MIGRATE=1`, dùng khi chạy nhiều bản `web` và tách migrate thành bước phát hành riêng).
2. `manage.py createcachetable`: tạo bảng `vulntrack_cache` nếu chưa có.
3. `manage.py collectstatic`: gom tệp tĩnh vào `/app/staticfiles`.
4. Lệnh chính: trên máy phát triển, `docker-compose.yml` thay bằng `runserver 0.0.0.0:8000`; image mặc định chạy `gunicorn config.wsgi:application` với 3 worker, timeout 60 giây.

Image chạy bằng người dùng `vulntrack` (uid 10001), không phải root.

## Backend

### Module

Ứng dụng là một **modular monolith**: một tiến trình, chia thành các app Django theo nghiệp vụ.

| App | Phụ trách | Bảng chính |
|---|---|---|
| `core` | **Phân quyền tập trung** (`permissions.py`), Markdown an toàn, middleware bảo mật, giới hạn số lần thử, trang chủ, tìm kiếm, Quick Guide, `/healthz`, URL khu quản trị `/admin/`, lệnh `seed_demo` | Không có bảng riêng |
| `accounts` | Tài khoản, đăng ký, xác minh email, đăng nhập bằng tên đăng nhập hoặc email, quên mật khẩu, hồ sơ, giao diện, quản trị tài khoản | `users` |
| `applications` | Application, membership, thêm thành viên | `applications`, `application_members` |
| `engagements` | Engagement, tạo và sửa, nút xuất Excel | `engagements` |
| `findings` | Vulnerability, tag, bình luận, lịch sử trạng thái, phân công, vòng đời, tạo tệp Excel (`exports.py`) | `vulnerabilities`, `tags`, `vulnerability_tags`, `vuln_comments`, `vuln_status_logs` |
| `attachments` | Tệp minh chứng: kiểm chữ ký tệp thật, lưu riêng tư, tải có kiểm quyền, gỡ mềm | `attachments` |
| `audit` | Ghi và xem nhật ký thao tác quản trị; email backend ghi nhật ký mọi email gửi đi và màn hình xem | `audit_events`, `email_logs` |

Trong mỗi app, code chia lớp theo cùng một thứ tự: `models.py` → `services.py` → `forms.py` → `views.py` (và `admin_views.py` cho khu quản trị) → `urls.py` → `tests/`.

- **Đọc** luôn bắt đầu từ `core/permissions.py`: `visible_*()` lọc theo quyền trước khi đếm, sắp xếp, phân trang hay xuất; `get_*_or_404()` trả `404` khi ngoài phạm vi; `AppAccess` trả lời "người này được làm gì trên application này".
- **Ghi** đi qua `services.py`, trong `transaction.atomic()`: khóa bản ghi theo thứ tự users → applications → engagements → vulnerabilities, kiểm lại quyền sau khi khóa, so `revision` khi sửa Vulnerability (lệch thì `409`), ghi lịch sử trạng thái và audit trong cùng giao dịch.

### Một request đi qua những gì

1. Trình duyệt gửi request tới `runserver` (phát triển) hoặc Nginx rồi Gunicorn (production).
2. Middleware, theo thứ tự trong `config/settings.py`:
   `SecurityMiddleware` → `WhiteNoiseMiddleware` (trả tệp tĩnh ngay tại đây) → session → `CommonMiddleware` → CSRF → xác thực → `SessionEpochMiddleware` (hủy phiên cũ khi tài khoản bị vô hiệu hóa hoặc đổi email) → messages → chống nhúng khung (`X-Frame-Options: DENY`) → `SecurityHeadersMiddleware` (gắn Content-Security-Policy).
3. `config/urls.py` chọn view theo đường dẫn.
4. View kiểm đăng nhập (`core.http.login_required`; trang HTML chuyển tới `/login/`, request JSON nhận `401`), lấy dữ liệu qua `permissions.py`, gọi service nếu là thao tác ghi.
5. Template render HTML; phản hồi mang các header bảo mật.

Mỗi request đọc lại trạng thái tài khoản và membership từ database; quyền không được lưu trong phiên.

### Cấu hình

Mọi giá trị phụ thuộc môi trường đọc từ biến môi trường (`.env`, mẫu ở `.env.example`):

| Nhóm | Biến | Ghi chú |
|---|---|---|
| Django | `DJANGO_DEBUG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` | Tắt debug thì bắt buộc có `DJANGO_SECRET_KEY` |
| Địa chỉ | `SITE_URL` | Dùng cho liên kết trong email và đường dẫn tệp trong Excel; production phải là tên miền thật |
| HTTPS | `SECURE_COOKIES`, `BEHIND_TLS_PROXY` | Bật sau Nginx: cookie chỉ gửi qua HTTPS, chuyển hướng sang HTTPS, HSTS |
| Database | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT` | Trong compose, `POSTGRES_HOST` luôn là `db` |
| Email | `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`, `EMAIL_BACKEND` (tùy chọn: backend gửi thật nằm sau backend ghi nhật ký, mặc định SMTP) | Trong compose, `EMAIL_HOST` mặc định là `mailpit`; đặt trong `.env` (ví dụ `smtp.gmail.com`) để gửi thật |
| Nghiệp vụ | `REGISTRATION_OPEN`, `REGISTRATION_ALLOWED_DOMAINS`, `ATTACHMENT_MAX_MB` | Mở đăng ký, giới hạn tên miền email, dung lượng tối đa một tệp (mặc định 20 MB) |
| Lưu trữ | `PRIVATE_MEDIA_ROOT`, `WEB_BIND` | Thư mục tệp minh chứng; địa chỉ mở cổng 8000 |

Ngôn ngữ `vi`, múi giờ `Asia/Ho_Chi_Minh`, thời gian lưu trong database theo UTC.

## Frontend

Frontend là **HTML render phía server** bằng Django Templates, cộng một lớp JavaScript thuần để tiện dùng hơn. Mọi chức năng vẫn chạy được bằng form thường khi JavaScript tắt.

| Thành phần | Nằm ở | Nội dung |
|---|---|---|
| Khung trang | `backend/templates/base.html`, `auth_base.html` | Khung có thanh bên, ô tìm kiếm, menu tài khoản; khung riêng cho đăng nhập, đăng ký, quên mật khẩu |
| Thành phần dùng chung | `backend/templates/components/` | Ô form, lỗi form, trình soạn Markdown, bảng và bộ lọc Vulnerability, phân trang, trạng thái trống, thông báo |
| Trang theo module | `backend/templates/<app>/`, `vtadmin/` | Mỗi app một thư mục; `vtadmin/` là khu quản trị |
| Thẻ và bộ lọc template | `backend/apps/core/templatetags/vt.py` | `icon`, `severity`, `status`, `person`, `vdate`, `vdatetime`, `markdown`… dùng trong mọi template mà không cần `{% load %}` |
| Theme | `backend/static/vulntrack/css/tokens.css` | Biến màu, khoảng cách, bo góc cho 5 theme và 2 mức mật độ. Server gắn `data-theme` lên thẻ `<html>` theo lựa chọn của tài khoản (khách: theo cookie) |
| Thành phần giao diện | `backend/static/vulntrack/css/app.css` | Kiểu của nút, form, bảng, thẻ, trang… chỉ dùng biến trong `tokens.css` |
| Hành vi | `backend/static/vulntrack/js/app.js` | Thu gọn thanh bên, hộp xác nhận, tự gửi bộ lọc, form đổi trạng thái, thanh công cụ Markdown và xem trước (gọi `POST /markdown/preview/`), hộp thoại tạo báo cáo. Gắn qua thuộc tính `data-*` |
| Biểu tượng, font | `icons.svg`, `fonts/` | Bộ biểu tượng SVG dùng chung; font Be Vietnam Pro đặt sẵn trong repo (giấy phép OFL) |

**Bảo mật phía trình duyệt.** Content-Security-Policy chỉ cho tải script, style, font, ảnh từ chính site (ảnh thêm `https:` và `data:`). Không có `<script>` inline, không có `onclick`, không có CDN. Ngoại lệ duy nhất: thuộc tính `style` chỉ để đặt biến CSS (`--tag`, `--n`) cho màu tag và độ dài đoạn biểu đồ. Markdown người dùng nhập được render ở server qua `core/markdown.py` (markdown-it-py tắt HTML, rồi lọc lại bằng nh3).

**Phục vụ tệp tĩnh.** WhiteNoise trả tệp tĩnh ngay trong tiến trình Django, không cần Nginx cho phần này. Khi `DJANGO_DEBUG=0`, tên tệp có thêm mã băm và được nén sẵn để trình duyệt cache lâu dài; vì vậy trong template luôn dùng `{% static %}`, không viết tay `/static/...`.

## Database

Một database PostgreSQL 17 tên `vulntrack`, 19 bảng:

| Nhóm | Bảng |
|---|---|
| Nghiệp vụ | `users`, `applications`, `application_members`, `engagements`, `vulnerabilities`, `tags`, `vulnerability_tags`, `vuln_comments`, `vuln_status_logs`, `attachments` |
| Audit | `audit_events`, `email_logs` |
| Hạ tầng của ứng dụng | `django_session` (phiên đăng nhập, tối đa 12 giờ), `vulntrack_cache` (cache của Django, dùng cho bộ đếm số lần thử đăng nhập, đăng ký, quên mật khẩu) |
| Nội bộ Django | `django_migrations`, `django_content_type`, `auth_permission`, `auth_group`, `auth_group_permissions` |

- **Migration của Django là nguồn schema duy nhất** (`backend/apps/<app>/migrations/`). Ràng buộc nghiệp vụ nằm ngay trong database: khóa ngoại, unique, CHECK; phần ORM không biểu diễn được viết bằng `RunSQL`, ví dụ trigger `trg_users_username_immutable` chặn đổi tên đăng nhập.
- `project_document/database/db_ver1.0.sql` là **schema tham chiếu ban đầu** (10 bảng nghiệp vụ). Schema thật đã mở rộng (thêm `password`, `revision`, `audit_events`…); danh sách khác biệt ở [review 03, mục 6](../review/03-implementation-decisions.md). Sơ đồ ERD `diagrams/06-database-erd.svg` vẽ theo bản tham chiếu.
- Kết nối: `web` giữ kết nối tối đa 60 giây và kiểm tra kết nối trước khi dùng lại. Trang `/healthz` chạy `SELECT 1` để kiểm tra web và database còn sống.
- Xem dữ liệu từ máy: `make psql`, hoặc kết nối `127.0.0.1:55433` bằng tài khoản trong `.env`. Sửa dữ liệu trực tiếp bỏ qua kiểm tra quyền, audit và `revision`; chỉ nên đọc.

## Tệp minh chứng, Excel và email

- **Tệp minh chứng**: lưu trong `PRIVATE_MEDIA_ROOT` (`/data/private`, volume `private_media`) với tên ngẫu nhiên, ngoài thư mục tệp tĩnh, không có URL công khai. Chỉ tải qua `/attachments/<uuid>/content`; view kiểm lại quyền xem báo cáo cha, trả kèm `nosniff`, CSP `sandbox`, không cache. Loại tệp được xác định bằng chữ ký nội dung thật, không tin đuôi tệp. Giới hạn `ATTACHMENT_MAX_MB` (mặc định 20 MB); Nginx cho body tối đa 25 MB.
- **Excel**: theo engagement (DEC-23) hoặc theo bộ lọc danh sách Vulnerabilities (DEC-34), cùng một mẫu tệp. Tạo trong bộ nhớ ngay trong request khi bấm xuất (openpyxl chế độ ghi tuần tự), trả về trình duyệt, không lưu lại trên server. Mỗi lần xuất ghi audit.
- **Email**: gửi qua SMTP theo biến `EMAIL_*`. Có hai nhóm: email tài khoản (xác minh, lời mời, đặt lại mật khẩu) và thông báo cho người được giao (được giao việc, có bình luận mới; `findings/notifications.py`, DEC-35). Thông báo gửi sau khi giao dịch ghi xong, chỉ có mã báo cáo và liên kết; lỗi SMTP chỉ ghi cảnh báo. Mọi email, kể cả lỗi, có một dòng trong `email_logs` để Admin xem ở `/admin/emails/`; chỉ email thông báo lưu nội dung (DEC-36). Mặc định mọi email rơi vào Mailpit tại http://localhost:8025; đặt Gmail trong `.env` để gửi thật (README).

## Phát triển và production khác nhau ở đâu

| Mục | Máy phát triển (`docker-compose.yml` hiện tại) | Production |
|---|---|---|
| Lệnh chạy web | `manage.py runserver`, tự nạp lại khi sửa code | Gunicorn 3 worker (lệnh mặc định của image) |
| Mã nguồn | `./backend` gắn thẳng vào container | Nằm trong image; bỏ hai dòng gắn `./backend` và `pyproject.toml` |
| `DJANGO_DEBUG` | `1` | `0`, kèm `DJANGO_SECRET_KEY` dài, ngẫu nhiên |
| HTTPS | Không | Nginx giữ chứng chỉ; `SECURE_COOKIES=1`, `BEHIND_TLS_PROXY=1` |
| `SITE_URL`, host được phép | `localhost` | Tên miền thật |
| Email | Mailpit | SMTP thật |
| Thư viện phát triển | Có Ruff (`INSTALL_DEV=1`) | Không |

Các bước chuyển sang production nằm ở README, mục "Triển khai", và ghi chú đầu tệp `deploy/nginx.conf.example`.

## Sao lưu

`make backup` (gọi `deploy/backup.sh`) tạo hai tệp trong `./backups`: bản dump database (`pg_dump --format=custom`) và bản nén thư mục tệp minh chứng. Hai tệp này chứa lỗ hổng chưa vá: lưu mã hóa, ngoài máy chủ. Cách khôi phục ở README, mục "Sao lưu và khôi phục". Sao lưu phải có **cả hai** tệp: database chỉ giữ thông tin tệp, nội dung tệp nằm trên volume.

## Khác với định hướng ban đầu

Thiết kế viết trước khi dựng (các tài liệu kiến trúc cũ, nay chỉ còn trong lịch sử git) dự kiến nhiều thành phần hơn. Bản đang chạy đã đơn giản hóa cho quy mô 5–10 người dùng:

| Định hướng ban đầu | Đang chạy | Quyết định |
|---|---|---|
| HTMX cập nhật từng phần trang | Trang render đầy đủ ở server, JavaScript thuần trong `app.js` | DEC-26 |
| Trình soạn Milkdown viết bằng TypeScript | Ô nhập Markdown + thanh công cụ + xem trước do server render | DEC-21 |
| django-allauth | Xác thực của Django, các màn hình đăng ký, xác minh, đặt lại mật khẩu tự viết | DEC-26 |
| Worker Procrastinate, hàng đợi trong PostgreSQL | Không có worker; xuất Excel chạy đồng bộ trong request | DEC-23, DEC-26 |
| Kho đối tượng tương thích S3 | Thư mục trên volume Docker | DEC-22 |
| Trang admin có sẵn của Django | Khu quản trị tự xây ở `/admin/`, đi qua cùng lớp phân quyền và audit | DEC-26 |
