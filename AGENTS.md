# AGENTS.md · Quy tắc bắt buộc cho AI Agent làm việc trên Vulntrack

Vulntrack là hệ thống nội bộ quản lý Vulnerability theo application: tạo báo cáo, lưu minh chứng, phân công sửa lỗi, kiểm tra lại (retest) và xuất Excel theo engagement. Dữ liệu là **lỗ hổng chưa vá của hệ thống thật**, nên mọi lỗi phân quyền đều là sự cố bảo mật. Tài liệu này là hợp đồng làm việc: agent đọc hết trước khi sửa bất kỳ file nào, và làm đủ 6 bước ở mục 3 cho mọi thay đổi.

---

## 1. Nguồn sự thật (đọc theo thứ tự ưu tiên)

| Ưu tiên | Tài liệu | Dùng để |
|---|---|---|
| 1 | `project_document/review/03-implementation-decisions.md` | Quyết định đã chốt, **ghi đè** đặc tả gốc ở các điểm mâu thuẫn (mã `DEC-xx`) |
| 2 | `project_document/function/access-control.md` | Ma trận quyền và bảng chuyển trạng thái |
| 3 | `project_document/function/pages/*.md`, `roles/*.md`, `database-and-acceptance.md` | Hành vi từng trang, use case, tiêu chí nghiệm thu (AC-xx) |
| 4 | `project_document/review/01-functional-review.md`, `02-architecture-assessment.md` | Lý do của các quyết định, các điểm còn "Cần chốt" |
| 5 | `project_document/architecture/*.md` | Kiến trúc đang chạy (Docker, PostgreSQL, backend, frontend) và cấu trúc thư mục |
| 6 | Mã nguồn và test hiện có | Cách làm đã thống nhất |

Khi hai nguồn mâu thuẫn mà mục 1 chưa giải quyết: **dừng, nêu rõ mâu thuẫn và hỏi người dùng**. Không tự chọn một bên rồi im lặng.

---

## 2. Bản đồ mã nguồn

```text
backend/
  config/            settings.py (đọc biến môi trường), urls.py, wsgi.py
  apps/
    core/            permissions.py (QUYỀN TẬP TRUNG), markdown.py, middleware.py, ratelimit.py,
                     views home + search, templatetags, management/commands/seed_demo.py
    accounts/        User (bảng users), đăng ký, xác minh email, đăng nhập, hồ sơ, giao diện, admin users
    applications/    Application, ApplicationMember, quản lý thành viên
    engagements/     Engagement, danh sách/chi tiết/tạo/sửa, xuất Excel
    findings/        Vulnerability, Tag, VulnComment, VulnStatusLog, vòng đời, phân công, exports.py
    attachments/     Attachment, kiểm tra chữ ký tệp, lưu riêng tư, endpoint tải có kiểm quyền
    audit/           AuditEvent, record(), màn hình xem audit
  templates/         base.html + thư mục theo module; components/ dùng chung
  static/vulntrack/  css/tokens.css (theme), css/app.css, js/app.js, icons.svg
deploy/              Dockerfile, entrypoint.sh, nginx.conf.example, backup.sh
docker-compose.yml   db (PostgreSQL 17), web, mailpit
Makefile             lệnh thường dùng (mục 7)
```

Mỗi module theo cùng bố cục: `models.py` → `services.py` (ghi, có giao dịch) → `forms.py` → `views.py` → `urls.py` → `tests/`. Truy vấn đọc theo quyền luôn đi qua `apps/core/permissions.py`.

---

## 3. Quy trình bắt buộc cho mọi thay đổi

### Bước 1 · Phân tích (chưa sửa code)

1. Nhắc lại yêu cầu bằng một câu. Xác định đây là sửa lỗi, tính năng mới, hay đổi quy tắc.
2. Tìm **quy tắc liên quan** trong nguồn sự thật (ghi mã: `DEC-07`, `AC-08`, `B-01`…; lưu ý `D-xx` trong `review/01` là *use case còn thiếu*, không phải quyết định). Nếu yêu cầu đi ngược một quy tắc đã chốt, nêu ra trước khi làm.
3. Đọc code đang có ở các điểm sẽ chạm: model, service, `permissions.py`, view, template, test liên quan. Không đoán tên hàm hoặc trường; mở file ra xem.
4. Lập **bảng tác động quyền** nếu thay đổi chạm tới dữ liệu hoặc thao tác:

   | Vai trò | Ngoài phạm vi | Có membership | Vai trò nghiệp vụ cần |
   |---|---|---|---|
   | Admin / Lead / Pentester / Developer (`dev_viewer`, `dev_maintainer`) | kết quả mong đợi | kết quả mong đợi | … |

5. Xác định có đổi schema không. Có thì ghi rõ cột/ràng buộc mới, giá trị mặc định cho dữ liệu cũ, và có cần `RunSQL` không.
6. Ghi các **giả định**. Giả định ảnh hưởng tới quyền hoặc dữ liệu thì hỏi người dùng thay vì giả định.

### Bước 2 · Lập kế hoạch

Chia thành các bước nhỏ theo thứ tự: model + migration → service → permissions → form/view → template → test → tài liệu. Mỗi bước ghi: file, thay đổi, test sẽ viết. Thay đổi lớn hơn ~300 dòng thì tách thành nhiều lượt và xác nhận với người dùng.

### Bước 3 · Thực thi

Tuân thủ toàn bộ mục 4 và 5. Viết test **cùng lúc** với code (với lỗi: viết test tái hiện lỗi trước, thấy nó đỏ, rồi mới sửa).

### Bước 4 · Tự kiểm tra (bắt buộc, không bỏ bước)

Chạy và đọc kết quả, không chỉ nhìn mã thoát:

```bash
make lint            # ruff
make check           # manage.py check + makemigrations --check (không được sinh migration ngoài ý muốn)
make test            # toàn bộ test trên PostgreSQL
```

Sau đó tự rà theo danh sách:

- [ ] Mọi view mới bắt đầu từ `visible_*()` hoặc `get_*_or_404()` trong `permissions.py`; không có `Model.objects.get(id=…)` trần trong view.
- [ ] Đã thử 4 trường hợp cho endpoint mới: chưa đăng nhập (chuyển `/login/` hoặc `401`), ngoài phạm vi (`404`), thấy được nhưng không đủ quyền ghi (`403`), đủ quyền (thành công). Có test cho từng trường hợp.
- [ ] Developer không thấy `draft`, bình luận nội bộ, log `→ draft`, phạm vi/nhận xét engagement, nút xuất Excel.
- [ ] Thao tác ghi nhiều bảng nằm trong `transaction.atomic()`, khóa bản ghi theo thứ tự chuẩn (users → applications → engagements → vulnerabilities), kiểm `revision` nếu sửa Vulnerability.
- [ ] Không có HTML/JS inline mới (CSP chặn); màu và khoảng cách dùng biến CSS trong `tokens.css`; kiểm tra giao diện ở ít nhất 2 theme (`light`, `dark`).
- [ ] Chuỗi hiển thị là tiếng Việt có dấu, nhất quán với thuật ngữ ở `review/01` mục 2.
- [ ] Đọc lại toàn bộ diff một lượt như người review: tên biến, code chết, print/debug, TODO bỏ quên, bí mật trong code.
- [ ] Với thay đổi giao diện: chạy `make up`, đăng nhập bằng tài khoản mẫu phù hợp và mở trang đã sửa.

### Bước 5 · Sửa lỗi

1. Đọc **toàn bộ** thông báo lỗi và traceback trước khi sửa.
2. Tái hiện bằng test nhỏ nhất có thể.
3. Sửa **nguyên nhân gốc**. Cấm: nới lỏng kiểm tra quyền, xóa/skip/sửa kỳ vọng của test cho "xanh", bắt `except Exception: pass`, tắt CSRF/CSP, thêm `# noqa` để lấp lỗi thật.
4. Chạy lại toàn bộ bước 4, không chỉ test vừa sửa.
5. Cùng một hướng sửa thất bại 3 lần: dừng, tóm tắt những gì đã thử, đề xuất hướng khác hoặc hỏi người dùng.

### Bước 6 · Báo cáo kết quả

```text
Mục tiêu:        <một câu>
Quy tắc liên quan: <DEC-xx, AC-xx…>
Đã thay đổi:     <file: tóm tắt>
Migration:       <có/không, tên file>
Kiểm tra:        lint ✓/✗ · check ✓/✗ · test N passed / M failed · thử tay: <tài khoản, trang>
Chưa làm / rủi ro: <liệt kê thật, kể cả test bị bỏ qua>
Tài liệu cần cập nhật: <file hoặc "không">
```

Báo cáo trung thực: test đỏ thì nói đỏ kèm output; bước nào bỏ qua thì ghi bỏ qua.

---

## 4. Quy tắc kỹ thuật

### 4.1. Phân quyền (không thương lượng)

- Quyền chỉ được quyết định trong `apps/core/permissions.py`. View/template **hỏi** `AppAccess` (`access.can_edit(vuln)`, `access.can_process`…), không tự tính lại từ `global_role`.
- Lọc quyền **trước** khi sắp xếp, đếm, phân trang, gợi ý, xuất Excel, tải tệp.
- Ngoài phạm vi xem → `404` (không tiết lộ sự tồn tại). Thấy được nhưng không đủ quyền ghi → `403`. API/fetch chưa đăng nhập → `401`; trang HTML → chuyển `/login/`.
- Mỗi request đọc lại trạng thái tài khoản và membership; không cache quyền trong session.
- Application `archived` ẩn toàn bộ cây con khỏi workspace. Engagement `archived` chỉ ẩn liên kết; báo cáo vẫn đọc được theo application.
- Ứng viên nhận phân công phải là Developer đã có membership trên application (`DEC-02`). Không tạo membership ngầm từ luồng khác.

### 4.2. Database và migration

- **Django migrations là nguồn schema duy nhất.** Không sửa migration đã phát hành; tạo migration mới.
- Ràng buộc nghiệp vụ quan trọng phải có ở database (CHECK, unique, FK). Những gì ORM không biểu diễn được (FK ghép engagement/application, CHECK `jsonb_typeof`, trigger username bất biến) dùng `RunSQL` có `reverse_sql`.
- Không xóa cứng dữ liệu nghiệp vụ; dùng `status = archived`, `is_active = false` hoặc `deleted_at`. FK tới `users` dùng `PROTECT`.
- Tên bảng giữ theo schema tham chiếu (`db_table`).
- Thay đổi schema phải cập nhật mục "Schema" trong `review/03-implementation-decisions.md`.

### 4.3. Service và giao dịch

- Thao tác ghi đi qua `services.py`, trong `transaction.atomic()`, kiểm tra lại quyền **bên trong** giao dịch sau khi khóa bản ghi (`select_for_update`).
- Sửa Vulnerability phải so `revision`; lệch thì ném `ConflictError` (view trả `409`). Mỗi lần ghi tăng `revision`.
- Đổi trạng thái ghi `vuln_status_logs` trong cùng giao dịch. Sự kiện quản trị (cấp/thu hồi quyền, đổi vai trò, vô hiệu hóa, phân công, xóa mềm, xuất Excel, tải lên/gỡ minh chứng) ghi `audit.record()` trong cùng giao dịch.

### 4.4. Bảo mật

- Markdown chỉ render qua `apps/core/markdown.py` (markdown-it-py tắt HTML + nh3). Không dùng `|safe` với dữ liệu người dùng ở bất kỳ chỗ nào khác.
- Ảnh trong Markdown chỉ nhận `https://` hoặc `/attachments/<uuid>/content`. Server **không bao giờ** tải URL do người dùng nhập.
- Tệp tải lên: kiểm tra chữ ký thật (không tin MIME/đuôi), giới hạn dung lượng, lưu ngoài thư mục static, phục vụ qua view kiểm quyền với `nosniff` và `Content-Disposition` đúng loại.
- Excel: ô do người dùng nhập ghi kiểu chuỗi, vô hiệu hóa công thức (`=`, `+`, `-`, `@`).
- Không ghi nội dung báo cáo, mật khẩu, token vào log. Không commit `.env`, dump, tệp minh chứng (xem `.gitignore`).
- Không thêm CDN, font hoặc script bên ngoài; mọi tài sản tĩnh nằm trong repo (CSP `'self'`).

### 4.5. Giao diện

- Template kế thừa `base.html`; dùng component trong `templates/components/` trước khi viết mới.
- Màu, khoảng cách, bo góc, bóng chỉ dùng biến CSS trong `static/vulntrack/css/tokens.css`. Theme mới = thêm một khối `[data-theme="…"]` + một lựa chọn trong `accounts.models.Theme`; không sửa template.
- Không `style=""`/`onclick=""`/`<script>` inline. JavaScript đặt trong `static/vulntrack/js/app.js`, gắn hành vi qua thuộc tính `data-*`.
- Mọi form có nhãn, thông báo lỗi tại trường, giữ dữ liệu đã nhập khi lỗi; nút thao tác nguy hiểm có xác nhận.
- Mọi danh sách có trạng thái trống và phân trang.

### 4.6. Phong cách mã

- Python 3.13, Django 5.2. Ruff theo `pyproject.toml`. Tên biến/hàm tiếng Anh; chuỗi giao diện tiếng Việt.
- Hàm ngắn, một trách nhiệm. Không thêm thư viện mới khi chưa giải thích lý do trong báo cáo.
- Comment giải thích **vì sao**, không lặp lại code làm gì.

---

## 5. Kiểm thử

- Test chạy trên PostgreSQL thật (không SQLite) vì dựa vào ràng buộc và trigger của PostgreSQL.
- Mỗi quy tắc quyền có test ở `apps/core/tests/test_permissions.py`; mỗi service có test thành công + thất bại; mỗi view mới có test 4 trường hợp ở Bước 4.
- Dùng helper trong `apps/core/tests/factories.py` để tạo dữ liệu; không phụ thuộc `seed_demo`.
- Test không được phụ thuộc thứ tự chạy hoặc giờ hệ thống (dùng `timezone.now()` tương đối).

---

## 6. Việc bị cấm

- Sửa/xóa dữ liệu thật, chạy `flush`, `DROP`, `docker compose down -v` hoặc xóa volume khi người dùng chưa yêu cầu rõ ràng.
- Chạm vào container/volume của dự án khác trên máy (chỉ làm việc với compose project `vulntrack`).
- Commit/push khi chưa được yêu cầu; commit bí mật.
- Tắt kiểm tra quyền, CSRF, CSP, rate limit "tạm thời".
- Viết lại file lớn khi chỉ cần sửa vài dòng.
- Báo "đã xong" khi chưa chạy Bước 4.

---

## 7. Lệnh thường dùng

| Lệnh | Tác dụng |
|---|---|
| `make up` | Build và chạy db, web, mailpit (web: http://localhost:8000, Mailpit: http://localhost:8025) |
| `make seed` | Nạp dữ liệu mẫu (xóa dữ liệu demo cũ trước) |
| `make test` | Chạy toàn bộ test trong container web |
| `make lint` / `make check` | Ruff / Django check + kiểm tra migration còn thiếu |
| `make migrations` | Sinh migration sau khi sửa model (đọc lại file sinh ra trước khi giữ) |
| `make shell` / `make logs` / `make down` | Django shell / xem log / dừng (giữ dữ liệu) |

Tài khoản mẫu và mật khẩu: xem `README.md`.
