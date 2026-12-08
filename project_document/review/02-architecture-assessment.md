# Bước 2 · Đánh giá kiến trúc và công nghệ cho quy mô 5–10 người dùng đồng thời

## 1. Kết luận

**Giữ lõi, bỏ bớt phần phụ, chừa sẵn điểm nối để nâng cấp.**

- Lõi trong tài liệu kiến trúc là đúng hướng và nên giữ: **nguyên khối theo module trên Django 5.2 LTS + PostgreSQL**, render HTML phía server, quyền kiểm tra tập trung ở backend, giao dịch PostgreSQL cho phân công / đổi trạng thái / cấp quyền.
- Tài liệu đang thiết kế cho tải mục tiêu **50 người dùng đồng thời và 100.000 báo cáo**, kèm worker + hàng đợi, kho S3, xuất Excel bất đồng bộ, trình soạn thảo Milkdown (TypeScript + Node build), PITR với RPO 15 phút. Với 5–10 người, các thành phần này **tăng số thứ phải vận hành mà không giải quyết vấn đề nào đang có**.
- Đề xuất: còn **3 tiến trình chạy thường trực** (reverse proxy, Django, PostgreSQL) thay vì 6 tiến trình cộng Node toolchain. Mỗi thành phần bị bỏ có **điều kiện kích hoạt** rõ ràng để thêm lại (mục 5). Bản dựng ở `backend/` đã làm theo đề xuất này.

## 2. Ước lượng tải thực tế

| Đại lượng | Ước lượng | Cơ sở |
|---|---|---|
| Người dùng đồng thời | 5–10 | Yêu cầu |
| Request lúc cao điểm | < 5 req/s | 10 người × 1 thao tác mỗi 2–5 giây |
| Báo cáo mỗi năm | 1.000–5.000 | 5–20 application × 2–4 đợt/năm × 20–60 báo cáo |
| Minh chứng | 2–20 GB/năm | Ảnh chụp màn hình, video PoC ngắn |
| Xuất Excel | Vài trăm dòng/đợt | Một engagement |

Một máy ảo **2 vCPU / 4 GB RAM / 50 GB SSD** chạy Gunicorn 3 worker đồng bộ phục vụ được hàng chục request/giây cho trang danh sách có phân trang. PostgreSQL với vài chục nghìn dòng không cần tinh chỉnh. Nút thắt duy nhất có thể gặp là tải lên tệp lớn, đã giới hạn ở 20 MB.

## 3. Đánh giá từng thành phần

| Thành phần | Tài liệu gốc | Đánh giá cho 5–10 người | Khuyến nghị | Bản dựng |
|---|---|---|---|---|
| Ngôn ngữ, framework | Python 3.13, Django 5.2 LTS | Phù hợp. ORM, migration, session, CSRF, form validation có sẵn; LTS được hỗ trợ đến 04/2028. | **Giữ** | Python 3.13, Django 5.2 |
| Web server | Gunicorn | Phù hợp. | **Giữ**, 3 worker đồng bộ | Gunicorn |
| Kiến trúc | Nguyên khối theo module | Phù hợp nhất cho nhóm nhỏ: một codebase, một lần deploy, một giao dịch DB bao trọn nghiệp vụ liên module. | **Giữ** | 7 Django app: `core`, `accounts`, `applications`, `engagements`, `findings`, `attachments`, `audit` |
| Giao diện | Django Templates + HTMX | Render phía server đúng hướng. HTMX hữu ích nhưng không bắt buộc. | **Giữ templates**; HTMX tùy chọn. Bản dựng dùng form thường + JavaScript thuần nhỏ (hộp thoại, preview, tải ảnh) để không thêm phụ thuộc | Templates + `app.js` (~400 dòng, không build) |
| Trình soạn Markdown | Milkdown + TypeScript | **Không tương xứng.** Cần Node, bundler, ProseMirror; WYSIWYG chuyển đổi qua lại Markdown dễ làm biến dạng nội dung (code block, bảng). Pentester quen viết Markdown trực tiếp. | **Thay** bằng ô nhập Markdown + thanh công cụ + xem trước qua cùng pipeline render của server | Textarea + toolbar + preview + chèn ảnh |
| Render Markdown | Chưa chốt thư viện | — | `markdown-it-py` (tắt HTML thô) + `nh3` (sanitizer) + kiểm tra URL ảnh | Đã áp dụng |
| Xác thực | Django Auth + django-allauth + SMTP | allauth mạnh khi cần SSO/MFA, nhưng thêm bảng `EmailAddress` song song với `users.email`, nhiều template phải tùy biến. Với đăng ký email + xác minh + quên mật khẩu, Django built-in đủ dùng và dễ đọc hơn. | **Chấp nhận cả hai.** Bản dựng chọn Django built-in + token ký (`django.core.signing`). Chuyển sang allauth/OIDC khi cần SSO hoặc 2FA | Django auth, token ký, rate limit |
| Database | PostgreSQL 17, psycopg 3 | Phù hợp. Dùng luôn cho session và cache (rate limit) để không cần Redis. | **Giữ** | PostgreSQL 17 |
| Khóa ghép | `CompositePrimaryKey` cho `application_members`, `vulnerability_tags` | Django 5.2 chưa hỗ trợ khóa ghép trong Django Admin và một số API form/serializer. Gây khó khi mở rộng. | **Thay** bằng khóa UUID + `UniqueConstraint` (giữ nguyên ràng buộc nghiệp vụ) | UUID + unique |
| Xử lý nền | Procrastinate worker + `export_jobs` | **Không cần.** Một engagement vài trăm dòng tạo Excel dưới 1 giây bằng openpyxl write-only. Worker thêm tiến trình, heartbeat, retry, dọn job, kiểm tra tương thích phiên bản job. | **Bỏ ở MVP.** Xuất đồng bộ qua một hàm service; khi cần, chuyển hàm đó vào worker mà không đổi giao diện | `findings/exports.py` đồng bộ |
| Lưu tệp | Kho đối tượng tương thích S3 | **Không cần** với vài GB/năm và một máy web. | **Thay** bằng thư mục riêng tư trên volume qua Storage API của Django; đổi sang S3 chỉ bằng cấu hình (`django-storages`) | `PRIVATE_MEDIA_ROOT`, phục vụ qua view kiểm quyền |
| Static | Nginx phục vụ, hash tên tệp | Ổn nhưng thêm cấu hình. | WhiteNoise trong Django (vẫn hash tên tệp) | WhiteNoise |
| Reverse proxy | Nginx kết thúc TLS | Cần cho production. | **Giữ** Nginx hoặc Caddy (tự cấp chứng chỉ) | Mẫu cấu hình ở `deploy/` |
| Email | SMTP | Cần cho xác minh và đặt mật khẩu. | **Giữ**; dev dùng Mailpit | Mailpit trong Compose |
| Audit | `audit_events` + tài khoản DB chỉ được INSERT | Bảng audit nên có. Tách vai trò DB là tốt nhưng tốn công vận hành. | **Giữ bảng**, tách vai trò DB để sau | `audit_events` + màn hình xem |
| Mục tiêu vận hành | 50 user, p95 500 ms, RPO 15 phút, RTO 4 giờ, PITR | Quá mức. PITR cần lưu WAL liên tục và diễn tập phức tạp. | RPO 24 giờ: `pg_dump` hằng đêm + sao chép thư mục minh chứng, giữ 14 bản; RTO 4 giờ; diễn tập khôi phục mỗi quý | Script `deploy/backup.sh` |
| Tìm kiếm | PostgreSQL | Phù hợp. | `ILIKE` trên trường trong bảng; thêm `pg_trgm` khi dữ liệu lớn | `ILIKE` |
| Triển khai | Docker Compose | Phù hợp. | **Giữ** | `docker-compose.yml`: db, web, mailpit |

## 4. Kiến trúc đề xuất

```mermaid
flowchart LR
    U["Trình duyệt"] --> P["Nginx / Caddy · TLS"]
    P --> W["Django · Gunicorn<br/>web + WhiteNoise static"]
    W --> DB[("PostgreSQL 17<br/>dữ liệu · session · cache")]
    W --> F[("Volume riêng tư<br/>minh chứng")]
    W --> M["SMTP<br/>(Mailpit khi dev)"]
    C["cron: backup.sh"] --> DB
    C --> F
```

So sánh số thành phần phải vận hành:

| | Tài liệu gốc | Đề xuất |
|---|---|---|
| Tiến trình thường trực | Nginx, web, worker, PostgreSQL, kho S3, SMTP | Proxy, web, PostgreSQL (+ SMTP dịch vụ ngoài) |
| Toolchain build | Python + Node/TypeScript | Python |
| Bảng hạ tầng thêm | `export_jobs`, bảng hàng đợi Procrastinate | — |
| Quy trình sao lưu | PITR + versioning kho đối tượng, đồng bộ hai mốc | `pg_dump` + `rsync`/`tar` cùng một mốc |

## 5. Khả năng mở rộng và thay đổi tính năng

### 5.1. Nguyên tắc trong mã nguồn

1. **Một nơi quyết định quyền**: `core/permissions.py` chứa `visible_applications()`, `visible_engagements()`, `visible_vulnerabilities()` và lớp `AppAccess`. Mọi view, tìm kiếm, số đếm, tải tệp và xuất Excel bắt đầu từ các hàm này. Đổi quy tắc quyền chỉ sửa một file và chạy lại bộ test ma trận quyền.
2. **Service layer**: thao tác ghi có giao dịch nằm trong `services.py` của từng module (tạo báo cáo, đổi trạng thái, phân công, cấp quyền, vô hiệu hóa tài khoản). View chỉ xác thực đầu vào và gọi service. Khi cần JSON API hoặc tích hợp (Jira, Slack…), viết lớp API mỏng gọi cùng service.
3. **Ràng buộc ở hai lớp**: form/service báo lỗi thân thiện, database chặn dữ liệu sai (CHECK, unique, FK ghép, trigger username bất biến).
4. **Cấu hình qua biến môi trường**: đăng ký mở/đóng, tên miền email, giới hạn upload, SMTP, đường dẫn lưu tệp.
5. **Giao diện theo design token**: màu, khoảng cách, bo góc là biến CSS; thêm giao diện mới bằng một khối biến, không sửa template.

### 5.2. Khi nào nâng cấp

| Dấu hiệu đo được | Hành động | Ảnh hưởng mã nguồn |
|---|---|---|
| > 30 người đồng thời hoặc p95 > 500 ms | Đo truy vấn, thêm index; tăng worker Gunicorn; chạy 2 instance web sau proxy | Không đổi (session trong DB, tệp trên volume chung hoặc S3) |
| Xuất Excel > 10 giây hoặc cần tác vụ định kỳ (nhắc hạn SLA, email tổng hợp) | Thêm Procrastinate (hàng đợi trên PostgreSQL, không cần Redis) | Chuyển hàm `build_engagement_workbook()` vào task |
| Minh chứng > 50 GB hoặc nhiều máy web | Đổi storage sang S3/MinIO | Chỉ đổi `STORAGES` trong settings |
| Cần đăng nhập SSO (Google Workspace, Microsoft Entra) hoặc 2FA | django-allauth hoặc mozilla-django-oidc | Thay backend xác thực; dữ liệu nghiệp vụ vẫn gắn `users.id` |
| Cần tích hợp hệ thống khác | Django REST Framework trên service sẵn có | Thêm `api/` |
| Cần trình soạn WYSIWYG | Milkdown/Tiptap thay textarea | Chỉ phía template/JS; dữ liệu vẫn là Markdown |
| Dữ liệu tìm kiếm lớn | Extension `pg_trgm` hoặc full-text search | Thêm index và đổi lớp truy vấn |

## 6. Rủi ro còn lại của phương án đề xuất

| Rủi ro | Mức | Giảm thiểu |
|---|---|---|
| Một máy duy nhất: hỏng máy là dừng dịch vụ | Chấp nhận được với 5–10 người | Backup hằng đêm, RTO 4 giờ, có tài liệu khôi phục |
| Xuất Excel đồng bộ giữ một worker Gunicorn trong lúc tạo tệp | Thấp | Ghi theo dòng (write-only), timeout Gunicorn 60 giây |
| Tệp trên volume cục bộ không dùng chung được khi có nhiều máy web | Thấp ở quy mô hiện tại | Chuyển S3 khi chạy nhiều instance |
| Tự viết luồng xác minh email thay vì allauth | Trung bình | Dùng `signing.TimestampSigner` và `PasswordResetTokenGenerator` có sẵn của Django, có test cho token hết hạn/giả mạo |
