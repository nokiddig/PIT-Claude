# Vulntrack

Hệ thống nội bộ quản lý lỗ hổng theo application: tạo báo cáo, lưu minh chứng, phân công sửa lỗi, retest và xuất Excel theo engagement hoặc theo bộ lọc.

Dữ liệu là lỗ hổng **chưa vá** của hệ thống thật. Trước khi sửa code, đọc [AGENTS.md](AGENTS.md) (quy trình bắt buộc) và [03-implementation-decisions.md](project_document/review/03-implementation-decisions.md) (các quyết định đã chốt).

## Chạy trên máy phát triển

Cần Docker và Docker Compose v2. Compose project tên `vulntrack`, chỉ mở cổng trên `127.0.0.1`.

```bash
make up      # tạo .env từ .env.example nếu chưa có, build và chạy db, web, mailpit
make seed    # nạp dữ liệu mẫu (thay dữ liệu mẫu cũ, không đụng dữ liệu khác)
```

| Dịch vụ                                                               | Địa chỉ                                 |
| ----------------------------------------------------------------------- | ------------------------------------------ |
| Ứng dụng                                                              | http://localhost:8000                      |
| Mailpit (xem email xác minh, mời, đặt lại mật khẩu, thông báo) | http://localhost:8025                      |
| PostgreSQL 17                                                           | `127.0.0.1:55433`, user/db `vulntrack` |

### Gửi email thật qua Gmail

Mặc định mọi email rơi vào Mailpit. Để Developer nhận email thông báo thật (được giao việc, có bình luận mới; DEC-35):

1. Bật xác minh 2 bước cho tài khoản Google dùng để gửi, rồi tạo **Mật khẩu ứng dụng** (App password, 16 ký tự).
2. Trong `.env`, thay nhóm `EMAIL_*` bằng khối Gmail có sẵn (đang comment) trong `.env.example`: `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=1`, `EMAIL_HOST_USER` và `DEFAULT_FROM_EMAIL` là địa chỉ Gmail đó, `EMAIL_HOST_PASSWORD` là mật khẩu ứng dụng. Không commit `.env`.
3. Đặt `SITE_URL` là địa chỉ người nhận mở được (ví dụ `http://<IP máy chủ>:8000`), vì liên kết trong email lấy từ đây; `localhost` chỉ mở được trên chính máy chạy Vulntrack.
4. Chạy `docker compose up -d web` để container đọc lại `.env`.

Email chỉ chứa mã báo cáo và liên kết, không có tiêu đề, mức độ hay nội dung. Gửi lỗi (sai mật khẩu, mất mạng) chỉ ghi cảnh báo vào `make logs`, thao tác trên ứng dụng vẫn thành công. Email xác minh, lời mời và đặt lại mật khẩu cũng đi qua Gmail khi đã cấu hình.

Admin xem mọi email đã gửi hoặc gửi lỗi ở **Quản trị → Nhật ký email** (`/admin/emails/`, DEC-36). Email thông báo có nội dung; email tài khoản chỉ có tiêu đề vì chứa liên kết đặt mật khẩu. Hộp "Đã gửi" của tài khoản Gmail vẫn giữ bản đầy đủ của mọi thư, kể cả các liên kết đó, nên chỉ người vận hành mới nên giữ tài khoản này.

Mã nguồn `./backend` được mount vào container và web chạy bằng server phát triển của Django, nên sửa Python, template, CSS/JS đều có hiệu lực khi tải lại trang. Image dùng cho triển khai chạy gunicorn.

## Dữ liệu mẫu

Dữ liệu mẫu gồm 4 application đang hoạt động (PAY, CRM, MOB, HR) và 1 application đã lưu trữ (LEGACY, không ai thấy trong workspace), 10 engagement (đã kết thúc, đang diễn ra, sắp diễn ra, một engagement đã lưu trữ) và 29 Vulnerability ở đủ các trạng thái. Có các báo cáo quá hạn, một lần retest không đạt, bản nháp kèm bình luận nội bộ, minh chứng ảnh và tệp văn bản, ảnh chèn trong nội dung, và nhật ký audit.

Các trường hợp nên thử:

- Đăng nhập `dev_maintainer`: không thấy bản nháp, bình luận nội bộ, phạm vi engagement hay nút xuất Excel. Mở một báo cáo được giao để chuyển New → In progress → In review.
- Đăng nhập `lead`: không thấy PAY/MOB; mở trực tiếp URL của chúng sẽ nhận 404.
- Đăng nhập `pentest`: mở báo cáo `PAY-006` (Critical, quá hạn, retest không đạt) và xuất Excel ở engagement "Pentest định kỳ Q3/2026".
- Ảnh đại diện → **Giao diện** để đổi chủ đề (Hồ sơ sáng, Phòng lab tối, Bản vẽ, Tương phản cao, theo hệ thống) và mật độ hiển thị.

## Lệnh thường dùng

| Lệnh                                          | Tác dụng                                                                          |
| ---------------------------------------------- | ----------------------------------------------------------------------------------- |
| `make up` / `make down`                    | Chạy / dừng (giữ dữ liệu)                                                      |
| `make seed`                                  | Nạp lại dữ liệu mẫu                                                            |
| `make test`                                  | Toàn bộ test trên PostgreSQL                                                     |
| `make lint` / `make check`                 | Ruff / Django check + kiểm tra migration còn thiếu                               |
| `make migrations ARGS="<app> --name <tên>"` | Sinh migration (chạy bằng UID của bạn để file ghi được vào `./backend`) |
| `make migrate`                               | Áp dụng migration                                                                 |
| `make shell` / `make psql` / `make logs` | Django shell / psql / log web                                                       |
| `make backup`                                | Sao lưu database và minh chứng vào `./backups`                                |

## Triển khai

1. Trong `.env`: `DJANGO_DEBUG=0`, `DJANGO_SECRET_KEY` ngẫu nhiên dài, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `SITE_URL` theo tên miền thật, `SECURE_COOKIES=1`, `BEHIND_TLS_PROXY=1`, mật khẩu PostgreSQL mạnh, SMTP thật.
2. Trong `docker-compose.yml`, bỏ dòng `command` (runserver), bỏ mount `./backend:/app/backend` và `./pyproject.toml`, build lại image không có `INSTALL_DEV`.
3. Đặt nginx phía trước theo [deploy/nginx.conf.example](deploy/nginx.conf.example). Proxy phải **ghi đè** `X-Forwarded-For`: ứng dụng dùng địa chỉ do proxy thêm vào cho rate limit và audit khi `BEHIND_TLS_PROXY=1`.
4. Không chạy `make seed` trên môi trường thật (lệnh từ chối khi `DJANGO_DEBUG=0`).
5. Tạo Admin đầu tiên: `docker compose exec web python manage.py createsuperuser`, sau đó tạo các tài khoản khác ở `/admin/users/`: chọn gửi thư mời (người dùng tự đặt mật khẩu qua email) hoặc đặt mật khẩu ngay (đăng nhập được luôn, DEC-37).

## Sao lưu và khôi phục

```bash
./deploy/backup.sh /đường/dẫn/an-toàn   # tạo vulntrack-db-<thời điểm>.dump và vulntrack-files-<thời điểm>.tar.gz
```

Tệp sao lưu chứa lỗ hổng chưa vá: lưu mã hóa, ngoài máy chủ, hạn chế người đọc.

Khôi phục **ghi đè** dữ liệu hiện có, chỉ làm khi đã dừng truy cập và chắc chắn chọn đúng tệp:

```bash
docker compose exec -T db pg_restore -U vulntrack -d vulntrack --clean --if-exists --no-owner < vulntrack-db-<thời điểm>.dump
docker compose exec -T web tar -C /data/private -xzf - < vulntrack-files-<thời điểm>.tar.gz
```

## Tài liệu

| Tài liệu                                                                                     | Nội dung                                                                                                                                              |
| ---------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| [project_document/function/](project_document/function/)                                        | Đặc tả nghiệp vụ, quyền, trang, tiêu chí nghiệm thu                                                                                           |
| [function/docs.html](project_document/function/docs.html)                                       | Một trang HTML tĩnh gộp mọi đặc tả vai trò và trang (mở thẳng từ ổ đĩa). Sinh lại: `python3 project_document/function/build_docs.py` |
| [architecture/current-architecture.md](project_document/architecture/current-architecture.md)   | Kiến trúc đang chạy: Docker, PostgreSQL, backend, frontend; kèm [cấu trúc thư mục](project_document/architecture/directory-structure.md)       |
| [review/01-functional-review.md](project_document/review/01-functional-review.md)               | Điểm chưa hợp lý và use case cần bổ sung                                                                                                       |
| [review/02-architecture-assessment.md](project_document/review/02-architecture-assessment.md)   | Đánh giá kiến trúc cho quy mô 5–10 người dùng đồng thời                                                                                   |
| [review/03-implementation-decisions.md](project_document/review/03-implementation-decisions.md) | Quyết định đã chốt (DEC-xx) và schema thật                                                                                                     |
| [AGENTS.md](AGENTS.md)                                                                          | Quy tắc bắt buộc cho AI agent và người đóng góp                                                                                               |
