# Tài liệu Database Schema — Hệ thống Quản lý Vulnerability (Vulnerability Tracking)

Tài liệu này mô tả cấu trúc 10 bảng, các trường dữ liệu và kiểu `ENUM` của hệ thống quản lý Vulnerability bảo mật (PostgreSQL).

---

## 1. Các kiểu ENUM

* **`global_role_enum`**: `admin` (quản trị toàn hệ thống), `lead` (điều phối engagement và Vulnerability theo membership), `pentester` (đọc dữ liệu theo membership và kiểm thử trong application được phân công), `developer` (xem dữ liệu được chia sẻ theo membership và cập nhật trạng thái được phép khi có `dev_maintainer`).
* **`app_role_enum`**: `owner` (đầu mối application), `pentester`, `dev_maintainer`, `dev_viewer`.
* **`record_status_enum`**: `active` (hoạt động), `archived` (đã xóa mềm). Dùng cho application và engagement.
* **`app_criticality_enum`**: `tier1` (rất quan trọng), `tier2` (quan trọng), `tier3` (thấp).
* **`vuln_status_enum`**: `draft` (nháp), `new` (mới tạo), `in_progress` (đang sửa), `in_review` (đang review/chờ retest), `fixed` (đã fix), `wont_fix` (không fix).
* **`vuln_severity_enum`**: `critical`, `high`, `medium`, `low`, `info`.
* **`attachment_section_enum`**: `poc` (bằng chứng lỗi), `retest_evidence` (bằng chứng retest), `general` (tệp chung).

---

## 2. Chi tiết các bảng

### 2.1. `users` — Người dùng hệ thống
Lưu thông tin tài khoản và vai trò toàn cục.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh người dùng |
| `username` | `VARCHAR(100)` | UK, NOT NULL | Tên đăng nhập cố định. Ứng dụng Django cho phép đăng nhập bằng username hoặc email đã xác minh. |
| `email` | `VARCHAR(254)` | NOT NULL, duy nhất không phân biệt hoa thường | Địa chỉ email tài khoản; chuẩn hóa chữ thường trước khi lưu |
| `full_name` | `VARCHAR(150)` | NOT NULL | Họ tên hiển thị |
| `global_role` | `global_role_enum` | NOT NULL, Default: `'developer'` | Vai trò cấp hệ thống |
| `is_active` | `BOOLEAN` | NOT NULL, Default: `TRUE` | Trạng thái hoạt động tài khoản |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm tạo tài khoản |

---

### 2.2. `applications` — Ứng dụng mục tiêu
Lưu danh sách các ứng dụng/hệ thống cần theo dõi Vulnerability.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh ứng dụng |
| `app_code` | `VARCHAR(20)` | UK, NOT NULL | Mã viết tắt ứng dụng (VD: `PAY`, `CRM`) |
| `name` | `VARCHAR(200)` | NOT NULL | Tên ứng dụng |
| `description` | `TEXT` | NULL | Mô tả tổng quan ứng dụng |
| `owner_team` | `VARCHAR(150)` | NULL | Đội ngũ phát triển / vận hành phụ trách |
| `criticality` | `app_criticality_enum` | NOT NULL, Default: `'tier2'` | Mức độ quan trọng của ứng dụng |
| `status` | `record_status_enum` | NOT NULL, Default: `'active'` | Trạng thái xóa mềm của application |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm tạo |

---

### 2.3. `application_members` — Phân quyền theo ứng dụng
Bảng trung gian (N-N) kiểm soát quyền truy cập của từng user trên từng ứng dụng.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `application_id` | `UUID` | PK, FK → `applications.id` | Mã ứng dụng |
| `user_id` | `UUID` | PK, FK → `users.id` | Mã người dùng |
| `app_role` | `app_role_enum` | PK, NOT NULL, Default: `'dev_viewer'` | Vai trò cụ thể trong ứng dụng |
| `assigned_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm cấp quyền |

Khóa chính là `(application_id, user_id, app_role)`. Unique index có điều kiện chỉ cho phép một vai trò nghiệp vụ khác `owner` trên mỗi cặp application và tài khoản. Application có thể có nhiều người giữ vai trò `owner`.

---

### 2.4. `engagements` — Đợt kiểm thử (Pentest)
Quản lý các đợt pentest của một ứng dụng theo mốc thời gian.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh đợt kiểm thử |
| `application_id` | `UUID` | FK → `applications.id`, NOT NULL | Ứng dụng được kiểm thử |
| `name` | `VARCHAR(200)` | NOT NULL | Tên đợt kiểm thử (VD: `Pentest Q4/2026`) |
| `scope` | `TEXT` | NULL | Phạm vi kiểm thử (URL, IP, tính năng) |
| `start_date` | `DATE` | NOT NULL | Ngày bắt đầu đợt kiểm thử |
| `end_date` | `DATE` | NULL (`>= start_date`) | Ngày kết thúc đợt kiểm thử |
| `status` | `record_status_enum` | NOT NULL, Default: `'active'` | Trạng thái xóa mềm, độc lập với ngày kết thúc |
| `final_comment` | `TEXT` | NULL | Nhận xét / kết luận tổng kết đợt kiểm thử |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm tạo |

---

### 2.5. `vulnerabilities` — Vulnerability bảo mật (Bảng trung tâm)
Lưu toàn bộ thông tin chi tiết, trạng thái xử lý và đánh giá rủi ro của từng Vulnerability.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh Vulnerability |
| `vuln_code` | `VARCHAR(30)` | UK, NOT NULL | Mã hiển thị ngắn gọn (VD: `PAY-001`) |
| `application_id` | `UUID` | FK → `applications.id`, NOT NULL | Ứng dụng chứa Vulnerability |
| `engagement_id` | `UUID` | NULL, FK ghép với `application_id` → `engagements(id, application_id)` | Đợt kiểm thử thuộc cùng application. Backend yêu cầu trường này khi tạo mới. NULL hỗ trợ báo cáo cũ và trường hợp xóa cứng engagement. |
| `title` | `VARCHAR(300)` | NOT NULL | Tiêu đề Vulnerability |
| `status` | `vuln_status_enum` | NOT NULL, Default: `'draft'` | Trạng thái xử lý hiện tại |
| `severity` | `vuln_severity_enum` | NOT NULL, Default: `'medium'` | Mức độ nghiêm trọng |
| `cvss_score` | `NUMERIC(3,1)` | CHECK `0.0` - `10.0`, NULL | Điểm CVSS |
| `cvss_vector` | `VARCHAR(150)` | NULL | Chuỗi vector CVSS |
| `affected_assets` | `JSONB` | NOT NULL, Default: `'[]'`, CHECK kiểu mảng | Danh sách tài sản bị ảnh hưởng |
| `description` | `TEXT` | NOT NULL | Mô tả tổng quan Vulnerability |
| `technical_details` | `TEXT` | NULL | Chi tiết kỹ thuật (request/response, luồng lỗi) |
| `poc` | `TEXT` | NULL | Các bước tái hiện Vulnerability (Proof of Concept) |
| `impact` | `TEXT` | NULL | Tác động thực tế nếu bị khai thác |
| `recommendation` | `TEXT` | NULL | Khuyến nghị và hướng dẫn vá lỗi |
| `final_comment` | `TEXT` | NULL | Ghi chú chốt cuối cùng sau khi đóng/retest lỗi |
| `created_by` | `UUID` | FK → `users.id`, NOT NULL | Người tạo Vulnerability (Admin, Lead hoặc Pentester có membership trên application) |
| `assigned_to` | `UUID` | FK → `users.id`, NULL | Developer được giao xử lý; phải có membership Developer trên application (DEC-02) |
| `due_date` | `TIMESTAMPTZ` | NULL | Hạn chót (SLA) cần vá lỗi |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm tạo |
| `updated_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm cập nhật gần nhất |
| `fixed_at` | `TIMESTAMPTZ` | NULL | Thời điểm xác nhận đã fix |

---

### 2.6. `attachments` — Tệp đính kèm
Lưu ảnh chụp màn hình, video PoC, request Burp hoặc bằng chứng retest.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh tệp |
| `vulnerability_id` | `UUID` | FK → `vulnerabilities.id`, NOT NULL | Vulnerability sở hữu tệp |
| `uploaded_by` | `UUID` | FK → `users.id`, NOT NULL | Người tải tệp lên |
| `file_name` | `VARCHAR(255)` | NOT NULL | Tên tệp gốc |
| `file_url` | `TEXT` | NOT NULL | Đường dẫn lưu trữ tệp (S3 / Storage) |
| `mime_type` | `VARCHAR(100)` | NULL | Định dạng tệp (VD: `image/png`) |
| `section` | `attachment_section_enum` | NOT NULL, Default: `'poc'` | Phân loại khu vực hiển thị tệp |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm tải lên |

---

### 2.7. `vuln_comments` — Bình luận / Trao đổi
Lưu luồng thảo luận giữa Pentester, Lead và Developer trên từng Vulnerability.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh bình luận |
| `vulnerability_id` | `UUID` | FK → `vulnerabilities.id`, NOT NULL | Vulnerability được bình luận |
| `user_id` | `UUID` | FK → `users.id`, NOT NULL | Người viết bình luận |
| `content` | `TEXT` | NOT NULL | Nội dung bình luận |
| `is_edit` | `BOOLEAN` | NOT NULL, Default: `FALSE` | Đánh dấu bình luận đã từng được chỉnh sửa |
| `created_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm bình luận |

---

### 2.8. `vuln_status_logs` — Lịch sử đổi trạng thái
Ghi vết mọi thay đổi trạng thái của Vulnerability phục vụ audit và tính thời gian sửa lỗi (MTTR).

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh bản ghi log |
| `vulnerability_id` | `UUID` | FK → `vulnerabilities.id`, NOT NULL | Vulnerability bị thay đổi trạng thái |
| `changed_by` | `UUID` | FK → `users.id`, NOT NULL | Người thực hiện đổi trạng thái |
| `old_status` | `vuln_status_enum` | NULL | Trạng thái trước khi đổi |
| `new_status` | `vuln_status_enum` | NOT NULL | Trạng thái mới |
| `note` | `TEXT` | NULL | Ghi chú lý do (VD: lý do reject fix / wont_fix) |
| `changed_at` | `TIMESTAMPTZ` | NOT NULL, Default: `NOW()` | Thời điểm thay đổi |

---

### 2.9. `tags` — Nhãn phân loại
Từ điển các nhãn dùng để phân loại nhanh (VD: `api`, `idor`, `CWE-89`, `mobile`).

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `id` | `UUID` | PK | Mã định danh nhãn |
| `name` | `VARCHAR(50)` | UK, NOT NULL | Tên nhãn duy nhất |
| `color_hex` | `VARCHAR(7)` | Default: `'#64748b'` | Mã màu hiển thị trên UI |

---

### 2.10. `vulnerability_tags` — Liên kết Vulnerability & Nhãn
Bảng trung gian (N-N) gắn nhiều nhãn cho một Vulnerability.

| Trường | Kiểu dữ liệu | Ràng buộc | Mô tả |
| :--- | :--- | :--- | :--- |
| `vulnerability_id` | `UUID` | PK, FK → `vulnerabilities.id` | Mã Vulnerability |
| `tag_id` | `UUID` | PK, FK → `tags.id` | Mã nhãn |
