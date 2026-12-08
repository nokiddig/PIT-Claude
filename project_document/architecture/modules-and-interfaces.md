# Module và giao diện

## Ranh giới nghiệp vụ

| Module | Dữ liệu chính | Trách nhiệm |
|---|---|---|
| `accounts` | `users`, email xác minh và phiên Django | Đăng ký, xác thực, hồ sơ, kích hoạt và vô hiệu hóa tài khoản |
| `applications` | `applications`, `application_members` | Danh mục, mô tả, xóa mềm và khôi phục, nhiều owner, cấp và thu hồi membership |
| `engagements` | `engagements` | Lịch, phạm vi, kết luận và trạng thái đợt kiểm thử. Đưa ra dữ liệu riêng cho vai trò nội bộ và Developer |
| `findings` | `vulnerabilities`, nhãn, bình luận và lịch sử trạng thái | Nội dung Markdown, công bố, phân công, tiến độ, kết luận và kiểm tra lại |
| `attachments` | `attachments`, đối tượng minh chứng | Nhận, kiểm tra và lưu tệp. Trả tệp dựa trên quyền xem Vulnerability cha |
| `exports` | `export_jobs`, đối tượng Excel | Tạo yêu cầu, xử lý, theo dõi, tải và dọn báo cáo theo engagement |
| `audit` | `audit_events` | Ghi sự kiện quản trị như cấp quyền, vô hiệu hóa tài khoản, sửa phân công, tải minh chứng và xuất Excel |

Trang chủ, tìm kiếm và khu vực Admin dùng các module trên. Chúng tổng hợp hình chiếu đã lọc quyền và gọi cùng thao tác nghiệp vụ với các trang chi tiết. URL `/admin` là giao diện quản trị của Vulntrack, với quyền Admin được kiểm tra tại server.

```text
backend/
  config/                       # Settings, URL gốc, cấu hình WSGI
  apps/
    accounts/
    applications/
    engagements/
    findings/
    attachments/
    exports/
    audit/
  templates/                    # Khung trang và thành phần HTML dùng chung
frontend/
  src/editor/                   # Milkdown, chọn ảnh và adapter Markdown
  src/styles/
deploy/                         # Container, reverse proxy và cấu hình vận hành
project_document/
```

Mỗi module đặt model, migration, form, views và test cùng nhau. Đưa thao tác ghi cần giao dịch vào `services.py`. Các truy vấn dùng lại theo quyền nằm trong `queries.py`. Views xác thực, kiểm tra dữ liệu nhập và gọi thao tác. Khi một ca sử dụng cần nhiều module, service điều phối gọi service có quyền ghi dữ liệu tương ứng. Vài truy vấn liên bảng chỉ đọc qua ORM được dùng trực tiếp trong lớp truy vấn để giữ số lần truy cập database thấp.

## HTTP

| Điểm vào | Đọc | Ghi hoặc tải |
|---|---|---|
| Tài khoản | `/login`, `/register`, `/profile` | Form allauth, cập nhật hồ sơ và đăng xuất qua POST |
| Applications | `/applications`, `/applications/{id}` | `POST /applications/{id}/members`, `POST /applications/{id}/engagements` |
| Vulnerability | `/vulnerabilities/`, `/vulnerabilities/{id}/`, `GET /vulnerabilities/{id}/edit/` | `POST /vulnerabilities/new/` hoặc `POST /engagements/{id}/vulnerabilities/new/` lưu bản nháp. `POST /vulnerabilities/{id}/edit/` lưu nội dung đã sửa. Các thao tác khác có hành động POST riêng. |
| Engagements | `/engagements/` liệt kê đợt đang hoạt động có phân trang, `/engagements/{id}/` mở chi tiết | Thiết kế xuất nền dùng `POST /engagements/{id}/exports`, `GET /exports/{id}` và `GET /exports/{id}/download`. |
| Minh chứng | Hiển thị trong chi tiết Vulnerability | `POST /api/v1/vulnerabilities/{id}/attachments`, `GET /attachments/{id}/content` |
| Quản trị | `/admin` và các trang con | POST cấp quyền, đặt trạng thái tài khoản, xóa mềm và khôi phục |

Các URL trong bảng định hướng cách triển khai. Form thường trả về trang mới sau khi lưu, còn HTMX có thể lấy HTML của phần cần cập nhật. Dùng cùng URL với phản hồi theo `HX-Request` thì thêm `Vary: HX-Request`. Nội dung nghiệp vụ dùng `Cache-Control: private, no-store` và tắt cache lịch sử HTMX trên các trang chứa báo cáo.

Hộp thoại tạo Vulnerability gửi form Django qua JavaScript với `X-Vulntrack-Dialog: 1`. Server trả `201` cùng `Location` khi tạo bản nháp thành công hoặc HTML form kèm lỗi với `422`. Khi JavaScript không khả dụng, liên kết mở form đầy đủ dùng cùng endpoint và quyền.

Giao diện Django đang chạy lấy CSS dùng chung từ `frontend/static/vulntrack/`. `controls.css` định nghĩa chiều cao tối thiểu `42px` và bo góc `10px` cho ô nhập một dòng, dropdown và nút thông thường. `app-overrides.css` bố trí các nhóm bộ lọc, nút và thẻ theo lưới, với vùng cuộn riêng cho bảng rộng. Các cỡ chữ nhỏ trước đây `12px` và `10px` lần lượt dùng `13px` và `11px`. Prototype trong `project_document/ui-demo/` có bộ CSS riêng.

Chỉ mở JSON API cho luồng cần giao tiếp bằng JavaScript hoặc tích hợp. Ghi OpenAPI cho các endpoint JSON. Dùng cùng service và truy vấn quyền với HTML. Trả `401` khi chưa xác thực qua API, `403` khi thấy tài nguyên nhưng thiếu quyền thao tác, `404` khi tài nguyên ngoài phạm vi và `409` khi bản ghi đã thay đổi. Trang HTML chuyển đến đăng nhập khi chưa có phiên.
