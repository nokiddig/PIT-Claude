# 03 · Quyết định triển khai (bản dựng trong `backend/`)

Tài liệu này ghi các quyết định đã áp dụng trong mã nguồn. Ở điểm nào đặc tả gốc (`function/`, `database/`, `architecture/`) mâu thuẫn hoặc còn bỏ ngỏ, **mục ở đây có hiệu lực**. Mỗi quyết định có mã `DEC-xx`; code, test và AGENTS.md tham chiếu theo mã này.

> Phân biệt mã: `A-xx`…`F-xx` là phát hiện trong [01-functional-review.md](01-functional-review.md). Riêng nhóm `D-xx` ở đó là *use case còn thiếu*, không phải quyết định. Quyết định luôn có tiền tố `DEC-`.

Khi cần đổi một quyết định: sửa mục tương ứng ở đây trước, ghi lý do, rồi mới sửa code và test.

---

## 1. Phân quyền

| Mã | Quyết định | Nguồn / lý do | Nơi thực thi |
|---|---|---|---|
| DEC-01 | Thêm vai trò nghiệp vụ `lead` trên application. Mỗi người có **tối đa một** vai trò nghiệp vụ trên một application, và vai trò đó phải khớp vai trò toàn cục: Lead → `lead`, Pentester → `pentester`, Developer → `dev_maintainer` hoặc `dev_viewer`, Admin không cần vai trò nghiệp vụ. `owner` chỉ còn nghĩa "đầu mối liên hệ", giữ song song với vai trò nghiệp vụ, chỉ Admin cấp. | review A-01 | `applications.models.COMPATIBLE_WORK_ROLES`, `applications.services.grant_membership`, index một phần `idx_app_members_one_work_role` |
| DEC-02 | Người nhận phân công phải là Developer đang hoạt động, đã xác minh email, **đã có** membership Developer trên application. Admin/Lead chọn được cả `dev_viewer` (được nâng lên `dev_maintainer` trong cùng giao dịch, ghi audit); Pentester chỉ chọn `dev_maintainer`. Không luồng nào tạo membership ngầm. | review A-02, B-01 | `permissions.assignment_candidates`, `findings.services.assign` |
| DEC-03 | Bình luận có cờ `is_internal`. Developer không thấy bình luận nội bộ, không thấy log có `new_status = draft` (log `draft → new` vẫn hiện). Bình luận trên báo cáo đang Draft mặc định là nội bộ. Developer gửi `is_internal=1` sẽ bị bỏ qua. | review B-02, B-03 | `findings.views._detail_context`, `findings.services.add_comment` |
| DEC-04 | Xem hồ sơ người khác chỉ khi: chính mình, là Admin, hoặc cùng giữ membership trên một application **đang hoạt động**. Ngoài ra trả 404. | review B-04 | `permissions.can_view_profile` |
| DEC-05 | Mã lỗi thống nhất: ngoài phạm vi xem → 404 (không tiết lộ tồn tại); thấy được nhưng thiếu quyền ghi → 403; fetch/JSON chưa đăng nhập → 401; trang HTML chưa đăng nhập → chuyển `/login/`. | access-control.md | `core.http.login_required`, `get_*_or_404` |
| DEC-06 | Application `archived` ẩn toàn bộ cây con khỏi workspace với **mọi** người, kể cả Admin (Admin vẫn thấy và khôi phục ở `/admin/applications/`). Engagement `archived` chỉ ẩn khỏi danh sách và liên kết; báo cáo của nó vẫn đọc được theo application. | access-control.md, review E-02 | `permissions.visible_*` |
| DEC-07 | Lead chỉ điều phối application mà Lead có membership. Lead không có membership = người ngoài (404). | access-control.md | `AppAccess.is_coordinator` |
| DEC-32 | Lead có membership trên application đang hoạt động sửa được **thông tin application**: tên, mô tả, đội phụ trách, mức quan trọng (`AppAccess.can_edit_application` = điều phối viên). Sửa tại trang chi tiết application, đường dẫn `/applications/<id>/edit/`; Admin cũng dùng được trang này, khu quản trị `/admin/applications/` giữ nguyên (sửa được cả application đã lưu trữ). `app_code` vẫn cố định (DEC-12). Tạo, lưu trữ, khôi phục application và cấp owner vẫn chỉ Admin. Service kiểm lại quyền trong giao dịch sau khi khóa users rồi applications; ghi audit `application.update`. Thay đổi quy tắc "Quản lý application: chỉ Admin" cũ của access-control.md. | Yêu cầu người dùng 2026-12-19 | `permissions.AppAccess.can_edit_application`, `applications.views.application_edit`, `applications.services.update_application` |
| DEC-33 | Lead có membership trên application đang hoạt động **đổi Maintainer ↔ Viewer** và **thu hồi** membership Developer (`dev_maintainer`, `dev_viewer`) ngay tại khung Nhóm làm việc của trang chi tiết application (`AppAccess.can_manage_developer`). Không chạm owner, Lead, Pentester; không đổi Developer sang vai trò khác. Rời `dev_maintainer` (đổi sang Viewer hoặc thu hồi) bỏ các phân công chưa đóng của người đó trên application trong cùng giao dịch; nút có hộp xác nhận nêu số phân công sẽ bị bỏ. Service khóa users → applications → membership, kiểm lại quyền trong giao dịch, ghi audit `membership.change` / `membership.revoke`. Admin giữ toàn quyền ở `/admin/applications/<id>/members/`. Lead ngoài application nhận 404; Pentester, Developer nhận 403. | review A-08, người dùng chốt 2026-12-23 | `permissions.AppAccess.can_manage_developer`, `applications.views.member_change` / `member_revoke`, `applications.services._check_member_right` |

## 2. Vòng đời báo cáo

| Mã | Quyết định | Nguồn / lý do | Nơi thực thi |
|---|---|---|---|
| DEC-08 | Khóa lạc quan: mọi thao tác ghi lên Vulnerability gửi kèm `revision`; lệch thì `ConflictError` → HTTP 409, giữ nội dung người dùng đang nhập. Mỗi lần ghi tăng `revision`. Thứ tự khóa: users → applications → engagements → vulnerabilities → bản ghi con (bình luận, tệp). | architecture, review E-01 | `findings.services._lock_vulnerability`, `_check_revision` |
| DEC-09 | Đóng báo cáo (`fixed`, `wont_fix`) bắt buộc Final comment. Form đổi trạng thái chỉ có **một ô Ghi chú**: khi đóng, ô này bắt buộc và nội dung của nó được lưu làm `final_comment` và làm ghi chú của log. Mở lại báo cáo đã đóng xóa `final_comment`, `fixed_at`, `closed_at` trên báo cáo nhưng log vẫn giữ. Thêm cột `closed_at`. | review C-05 | `findings.services.change_status` |
| DEC-10 | Nhóm xử lý (Admin, Lead, Pentester có membership) chuyển sang bất kỳ trạng thái khác. Developer Maintainer **được giao** chỉ đi `new → in_progress → in_review`. Pentester không sửa nội dung báo cáo đã đóng; Admin/Lead vẫn sửa được. Các bước nhạy cảm chỉ hiện cảnh báo, không chặn: về Draft (C-01), đóng Fixed khi chưa có bằng chứng retest (C-04). | access-control.md, review C-01, C-04 | `AppAccess.status_targets`, `can_edit_vuln` |
| DEC-11 | Hạn xử lý chọn theo **ngày**, lưu là 23:59:59 giờ Asia/Ho_Chi_Minh của ngày đó. "Quá hạn" = có hạn, còn mở (New/In progress/In review) và đã qua hạn. SLA gợi ý theo mức độ (Critical 7, High 30, Medium 60, Low 90, Info 180 ngày) chỉ điền sẵn vào form. | review E-05, D-10 | `findings.services.due_date_from`, `models.SLA_DAYS`, `filters.overdue_q` |
| DEC-12 | Mã báo cáo `<APP_CODE>-NNN`, lấy từ bộ đếm `applications.vuln_seq` dưới khóa dòng application. `app_code` không đổi sau khi tạo. | review E-01 | `findings.services.next_vuln_code` |
| DEC-13 | Vòng đời engagement suy ra từ ngày: Sắp diễn ra / Đang diễn ra / Đã kết thúc. Vẫn tạo được báo cáo trong engagement đã kết thúc (phát hiện muộn), trang engagement hiện nhắc. | review D-05, D-06 | `Engagement.phase`, `templates/engagements/detail.html` |
| DEC-14 | Sắp xếp theo trạng thái dùng thứ tự vòng đời (Draft → New → In progress → In review → Fixed → Won't fix), không theo chữ cái. Một bộ lọc dùng chung cho `/vulnerabilities/`, `/search/`, `/admin/vulnerabilities/`. | review E-10, §9 | `findings.filters.VulnerabilityFilter` |

## 3. Tài khoản

| Mã | Quyết định | Nguồn / lý do |
|---|---|---|
| DEC-15 | Đăng nhập bằng tên đăng nhập hoặc **email đã xác minh** (không phân biệt hoa thường). Sai 10 lần / 15 phút theo IP + định danh thì khóa tạm. Mật khẩu tối thiểu 8 ký tự (trước đây 10; hạ theo yêu cầu chủ dự án ngày 2026-12-12, vẫn giữ kiểm tra mật khẩu phổ biến, toàn số và giống thông tin cá nhân). Phiên 12 giờ. | authentication.md, review F-02 |
| DEC-16 | Tự đăng ký tạo Developer chưa xác minh, không membership. Đăng ký bằng email đã tồn tại không báo lỗi (gửi email thông báo cho chủ email) để không lộ tài khoản. Có thể giới hạn domain bằng `REGISTRATION_ALLOWED_DOMAINS` hoặc tắt bằng `REGISTRATION_OPEN=0`. | review B-05 |
| DEC-17 | Admin tạo tài khoản → hệ thống gửi liên kết đặt mật khẩu (72 giờ). Đặt mật khẩu qua liên kết đó đồng thời xác minh email. Từ 2026-12-24 đây là cách mặc định; Admin cũng có thể đặt mật khẩu ngay (DEC-37). | review D-01 |
| DEC-18 | `username` bất biến (trigger PostgreSQL). Đổi email: email cũ giữ hiệu lực tới khi email mới được xác minh; xác minh xong tăng `session_epoch` để đăng xuất mọi phiên cũ. | review E-03, AC-10 |
| DEC-19 | Không xóa cứng tài khoản. Vô hiệu hóa: tăng `session_epoch` (mất mọi phiên), bỏ các phân công chưa đóng, ghi audit. Không tự vô hiệu hóa mình; không vô hiệu hóa/hạ quyền Admin hoạt động cuối cùng (khóa advisory chống chạy song song). | authentication.md, review E-08 |
| DEC-20 | Đổi vai trò toàn cục gỡ các membership không còn tương thích (DEC-01) và bỏ phân công chưa đóng nếu không còn là Developer. | DEC-01 |

## 4. Nội dung, tệp, xuất dữ liệu

| Mã | Quyết định | Nguồn / lý do |
|---|---|---|
| DEC-21 | Markdown: markdown-it-py (tắt HTML) + nh3. Ảnh chỉ nhận `https://` hoặc `/attachments/<uuid>/content`. Server không tải URL do người dùng nhập. Trình soạn là textarea + thanh công cụ + xem trước do server render (không dùng Milkdown). | architecture, review 02 |
| DEC-22 | Tệp minh chứng lưu cục bộ ngoài thư mục static (`PRIVATE_MEDIA_ROOT`), tên lưu trữ ngẫu nhiên, kiểm chữ ký tệp thật (PNG, JPEG, GIF, WebP, PDF, ZIP, MP4, văn bản), tối đa `ATTACHMENT_MAX_MB` (20). Tải qua view kiểm quyền với `nosniff`, CSP `sandbox`; tệp không phải ảnh luôn tải về (`attachment`). Gỡ tệp = xóa mềm (`deleted_at`), ghi audit. Người gỡ: người tải lên, hoặc Admin/Lead. | review D-03, E-09, F-03 |
| DEC-23 | Xuất Excel theo engagement, chạy đồng bộ (không hàng đợi ở quy mô 5–10 người). Chỉ nhóm nội bộ. Gồm mọi báo cáo **đã công bố** của engagement, kể cả đã đóng; **không gồm Draft** (đổi ngày 2026-12-12 theo yêu cầu chủ dự án, trước đây có Draft). Sắp theo mức nghiêm trọng giảm dần rồi mã. Cột: STT, ID (mã báo cáo), TÊN LỖ HỔNG, MÔ TẢ (mô tả + chi tiết kỹ thuật), MỨC ĐỘ ẢNH HƯỞNG (tác động), TÀI NGUYÊN BỊ ẢNH HƯỞNG, MINH CHỨNG (PoC, rồi mục "Tệp minh chứng": mỗi tệp chưa gỡ, không phải ảnh chèn trong nội dung, một dòng tên tệp, mục và đường dẫn đầy đủ `SITE_URL/attachments/<uuid>/content`; mở đường dẫn vẫn cần đăng nhập và quyền xem báo cáo; nếu ô quá dài thì cắt PoC, giữ đường dẫn; thêm 2026-12-21 theo yêu cầu chủ dự án), MỨC ĐỘ NGHIÊM TRỌNG (tô màu theo mức, Info màu nhạt), YÊU CẦU XỬ LÝ (khuyến nghị). Times New Roman 12, tiêu đề in hoa nền hồng nhạt, viền mọi ô, chiều cao hàng ghi sẵn theo nội dung (ước lượng, tối đa 409pt). Nội dung Markdown ghi dạng văn bản như phần xem trước (`core.markdown.to_plain_text`). Mọi ô ghi kiểu chuỗi nên `=`, `+`, `-`, `@` không thành công thức. Ghi audit. | review 02, AC-16 |
| DEC-34 | Xuất Excel **theo bộ lọc** của danh sách Vulnerabilities (`/vulnerabilities/`): nút **Xuất Excel** ở đầu trang, chỉ Admin, Lead, Pentester. Dữ liệu lấy từ `exportable_vulnerabilities` (báo cáo người dùng xem được, bỏ Draft) rồi mới áp bộ lọc đang chọn (mã/tiêu đề/tag, application, engagement, trạng thái, mức độ, tag, người xử lý, quá hạn), nên tệp không bao giờ có báo cáo ngoài phạm vi; bộ lọc trỏ tới application ngoài phạm vi cho tệp rỗng. Thứ tự dòng theo cách sắp xếp đang chọn trên danh sách. Cùng mẫu 9 cột, định dạng và đường dẫn minh chứng như DEC-23. Lọc trạng thái Draft thì không hiện nút. Gửi bằng POST có CSRF; Developer nhận 403. Ghi audit `vulnerability.export` với bộ lọc và số dòng. Không làm xuất theo application. | review D-12, người dùng chốt 2026-12-23 | `permissions.can_export_vulnerability_list`, `permissions.exportable_vulnerabilities`, `findings.views.vulnerability_export`, `findings.exports.build_list_workbook` |
| DEC-35 | Email thông báo cho **người được giao** (luôn là Developer, DEC-02) khi: được giao báo cáo (người xử lý đổi sang người mới); bản nháp đã có người được giao được công bố (`draft → *`); có bình luận **không nội bộ** mới trên báo cáo họ đang xử lý. Không gửi cho người tự thực hiện thao tác, tài khoản không hoạt động hoặc chưa xác minh, báo cáo Draft, hay báo cáo người nhận không còn quyền xem. Đổi hạn, bỏ phân công, đổi trạng thái khác, sửa bình luận: không gửi. Email chỉ có mã báo cáo và liên kết `SITE_URL/vulnerabilities/<uuid>/`; không tiêu đề, mức độ, nội dung bình luận, vì thư đi qua nhà cung cấp ngoài và nằm lại trong hộp thư. Gửi sau khi giao dịch ghi xong (`transaction.on_commit`), đồng bộ trong request (timeout 10 giây). Lỗi SMTP chỉ ghi cảnh báo kèm loại thông báo, id báo cáo, id người nhận, tên lỗi; không ghi địa chỉ hay nội dung, không chặn thao tác. Máy chủ SMTP đọc từ `.env` (Gmail: `smtp.gmail.com:587`, TLS, app password); compose dùng Mailpit khi `.env` không đặt `EMAIL_HOST`. Không có tùy chọn tắt thông báo theo người dùng. | review D-04, người dùng chốt 2026-12-23 | `findings.notifications.notify`, gọi trong `findings.services.assign`, `change_status`, `add_comment` |
| DEC-36 | **Nhật ký email** cho Admin tại `/admin/emails/` (khu quản trị: chưa đăng nhập chuyển `/login/`, không phải Admin nhận 403). Mỗi email gửi đi hoặc gửi lỗi có một dòng trong `email_logs`: thời điểm, loại (Giao việc, Bình luận mới, Tài khoản), người nhận, tiêu đề, trạng thái (Đã gửi, Lỗi) và tên lỗi kèm mã SMTP (không ghi thông báo lỗi vì có thể chứa địa chỉ). Ghi bằng email backend bọc ngoài SMTP (`EMAIL_BACKEND` của Django luôn là `LoggingEmailBackend`; biến môi trường `EMAIL_BACKEND` chọn backend gửi thật), nên bắt được mọi đường gửi, kể cả email đặt lại mật khẩu của Django. **Nội dung chỉ lưu với email giao việc và bình luận mới** (mã báo cáo và liên kết); email tài khoản không bao giờ lưu nội dung vì chứa liên kết đặt mật khẩu hoặc xác minh còn hiệu lực, cho xem sẽ cho Admin chiếm tài khoản người khác. Email không được đánh dấu loại được coi là email tài khoản; CHECK trong database chặn nội dung ở dòng không phải thông báo. Ghi dòng trong savepoint; lỗi ghi chỉ cảnh báo vào log, không chặn việc gửi. Không sửa, không xóa từ giao diện; chưa có thời hạn lưu. Email gửi trước khi có tính năng này không có trong nhật ký. | Yêu cầu người dùng 2026-12-24 | `audit.email_backend.LoggingEmailBackend`, `audit.models.EmailLog`, `audit.views.email_list`; migration `audit/0002_email_logs` |
| DEC-37 | Khi **tạo** tài khoản, Admin chọn **Gửi thư mời qua email** (mặc định, DEC-17) hoặc **Đặt mật khẩu ngay**. Đặt mật khẩu ngay: Admin nhập mật khẩu hai lần, cùng quy tắc với đăng ký (≥ 8 ký tự, không quá phổ biến, không chỉ gồm số, không giống tên đăng nhập, email hay họ tên); tài khoản đăng nhập được ngay, email được coi là đã xác minh (Admin chịu trách nhiệm địa chỉ đúng, vì email giao việc và đặt lại mật khẩu đi tới đó); không gửi email; **không bắt đổi mật khẩu lần đầu**, Admin tự báo mật khẩu cho người dùng qua kênh riêng và nên nhắc họ đổi ở Hồ sơ cá nhân. Mật khẩu gõ trước rồi chuyển lại sang thư mời bị bỏ qua. Không áp dụng cho tài khoản đã có (vẫn dùng **Gửi lại lời mời** hoặc **Quên mật khẩu?**). Audit `user.create` ghi `activation` (`invite` hoặc `password`), không bao giờ ghi mật khẩu. Không đổi schema. | Yêu cầu người dùng 2026-12-24 | `accounts.forms.AdminUserCreateForm`, `accounts.services.create_user` |
| DEC-24 | Tag là danh mục chung, tên duy nhất không phân biệt hoa thường (E-04). Người soạn báo cáo tạo tag mới khi gõ tên; Admin đổi tên/màu, xóa (gỡ khỏi mọi báo cáo, ghi audit). | review D-09 |
| DEC-25 | Audit ghi trong cùng giao dịch với thay đổi: cấp/đổi/thu hồi quyền, đổi vai trò, vô hiệu hóa/kích hoạt, tạo/sửa/lưu trữ application và engagement, phân công, xuất Excel, tải lên/gỡ minh chứng, sửa/xóa tag. Admin xem ở `/admin/audit/`. Không lưu nội dung báo cáo, mật khẩu, token. | review D-08 |

## 5. Kiến trúc và giao diện

| Mã | Quyết định | Nguồn / lý do | Nơi thực thi |
|---|---|---|---|
| DEC-26 | Modular monolith Django 5.2 + PostgreSQL 17, render phía server, JavaScript thuần trong `static/vulntrack/js/app.js`. Không Procrastinate, S3, allauth, Django admin (khu quản trị tự xây ở `/admin/`). | review 02 |
| DEC-27 | CSP `default-src 'self'`; không script/style/handler inline. Ngoại lệ duy nhất: thuộc tính `style` chỉ đặt biến CSS (`--tag`, `--n`) cho màu tag và độ dài đoạn biểu đồ. | AGENTS.md §4.4 |
| DEC-28 | Giao diện chọn theo tài khoản: chủ đề `system` / `light` (Hồ sơ sáng) / `dark` (Phòng lab tối) / `blueprint` (Bản vẽ) / `contrast` (Tương phản cao) và mật độ `comfortable` / `compact`. Thêm chủ đề = một khối `[data-theme]` trong `tokens.css` + một lựa chọn trong `accounts.models.Theme`. Màu mức độ (đổi 2026-12-18 theo yêu cầu chủ dự án): **Critical cam, High vàng, Medium xanh dương, Low xám, Info xanh lá** (Info giữ nguyên). Mỗi theme có sắc độ riêng trong `tokens.css`, đã kiểm tra trên nền của theme đó: chữ trên nhãn màu ≥ 4.5:1 (trừ Info, giữ như cũ), hai mức liền kề cách nhau ΔE OKLab ≥ 15 với mắt thường và ≥ 10 khi mô phỏng mù màu đỏ, lục, lam. Ô mức độ trong file Excel dùng màu của theme sáng (test giữ hai nơi khớp nhau). Mức độ luôn có nhãn chữ, không chỉ dùng màu. | AC-25, AC-26 |
| DEC-29 | Trang chi tiết Vulnerability: phần đầu trang chỉ còn trạng thái, người xử lý, hạn (chỉ ngày, không giờ), engagement (liên kết, chỉ vai trò nội bộ, như ô cũ ở cột phải) và tags; ngày tạo, người tạo và thời điểm cập nhật đã có trong lịch sử trạng thái và mục Liên hệ. **Lịch sử trạng thái** nằm ở cột phải, ngay trên **Đổi trạng thái**; chỉ hiện 5 thay đổi gần nhất, các thay đổi cũ hơn gộp trong mục "Xem N thay đổi trước" (không cần JavaScript). | Yêu cầu người dùng 2026-12-18 | `templates/findings/detail.html`, `findings.views._detail_context` (`HISTORY_VISIBLE`) |
| DEC-30 | Trang chủ của nhóm nội bộ (Admin, Lead, Pentester): bỏ khối **Hàng chờ của nhóm** (ba ô đếm nháp, chờ retest, quá hạn). Tổng quan theo mức độ chiếm cả hàng; bên dưới theo thứ tự **Quá hạn**, **Chờ retest**, **Nháp gần đây**, rồi **Engagement đang diễn ra**. Mỗi danh sách hiện tối đa 6 mục và có liên kết "Tất cả"; mục Quá hạn dẫn tới Tìm kiếm với bộ lọc quá hạn (thay cho ô đếm đã bỏ). Trang chủ Developer không đổi. | Yêu cầu người dùng 2026-12-18 | `templates/core/home_internal.html`, `core.views.home` |
| DEC-31 | **Quick Guide** tại `/guide/`: hướng dẫn tĩnh cho người mới, mở được khi chưa đăng nhập vì có nút ở góc phải trên trang đăng nhập (cùng các trang đăng ký, đặt lại mật khẩu dùng `auth_base.html`); không chứa dữ liệu nghiệp vụ, chỉ nhận GET/HEAD. Đã đăng nhập thì trang nằm trong khung ứng dụng, nút Quick Guide ở cuối thanh bên, đầu trang ghi vai trò hiện tại. Không có phần hướng dẫn riêng cho Admin (bỏ thẻ Admin và ghi chú nhóm Quản trị theo yêu cầu chủ dự án 2026-12-19); Admin dùng đặc tả `roles/admin.md`. Số liệu (dung lượng tệp, hạn SLA, mở đăng ký) đọc từ cấu hình. Tài liệu đặc tả tĩnh `project_document/function/docs.html` sinh từ `roles/*.md` và `pages/*.md` bằng `build_docs.py` (`--check` báo khi chưa cập nhật); tự chứa CSS, JS, font, không gọi mạng. | Yêu cầu người dùng 2026-12-19 | `core.views.guide`, `templates/core/guide*.html`, `project_document/function/build_docs.py` |

---

## 6. Schema (Django migrations là nguồn duy nhất)

`database/db_ver1.0.sql` chỉ còn giá trị tham chiếu. Schema thật được sinh bởi `backend/apps/*/migrations/`. Tên bảng giữ như bản tham chiếu.

### Khác biệt so với `db_ver1.0.sql`

| Bảng | Thay đổi | Lý do |
|---|---|---|
| Chung | Enum PostgreSQL thay bằng `varchar` + `CHECK` (`chk_*`). Cột FK có hậu tố `_id` (`created_by_id`, `assigned_to_id`, `uploaded_by_id`, `changed_by_id`, `assigned_by_id`). Cột văn bản tùy chọn là `NOT NULL DEFAULT ''` thay vì `NULL`. FK tới `users` dùng `ON DELETE RESTRICT` (Django `PROTECT`). | Quy ước Django; không xóa cứng (AGENTS §4.2) |
| `users` | Thêm `password`, `last_login`, `email_verified_at`, `pending_email`, `session_epoch`, `ui_theme`, `ui_density`. Unique `LOWER(username)` (`uq_users_username_lower`) và `LOWER(email)`. Trigger `trg_users_username_immutable`. | DEC-15…19, DEC-28 |
| `applications` | Thêm `vuln_seq` (bộ đếm mã báo cáo), `updated_at`. | DEC-12 |
| `application_members` | Khóa chính `id` UUID; khóa ghép cũ thành `uq_app_members_role (application_id, user_id, app_role)`. Thêm `assigned_by_id`. `app_role` có thêm `lead`. Giữ `idx_app_members_one_work_role`. FK `user_id` là `RESTRICT` thay vì `CASCADE`. | DEC-01; Django chưa hỗ trợ khóa chính ghép ổn định |
| `engagements` | Thêm `created_by_id`, `updated_at`. FK `application_id` là `RESTRICT`. | Truy vết; không xóa cứng |
| `vulnerabilities` | Thêm `revision`, `closed_at`. FK ghép `fk_vulnerabilities_engagement_application` và `chk_vulnerabilities_affected_assets_array` giữ nguyên bằng `RunSQL` (`findings/0002`). Index: `idx_vulns_app_status`, `idx_vulns_engagement`, `idx_vulns_severity`, `idx_vulns_assigned`, `idx_vulns_due_date` (index FK tự sinh trùng đã bỏ ở `findings/0003`). `assigned_to_id` là `RESTRICT`; vô hiệu hóa tài khoản tự bỏ phân công (DEC-19). | DEC-08, DEC-09 |
| `vulnerability_tags` | Khóa chính `id` UUID + `uq_vulnerability_tags (vulnerability_id, tag_id)`. | Như trên |
| `tags` | Unique `LOWER(name)`; `CHECK` màu `#RRGGBB`. | DEC-24 |
| `vuln_comments` | Thêm `is_internal`, `updated_at`. | DEC-03, review E-11 |
| `attachments` | `file_url` thay bằng `storage_key`; thêm `size`, `sha256`, `is_inline`, `deleted_at`, `deleted_by_id`. | DEC-22 |
| `audit_events` (mới) | `actor_id`, `action`, `object_type`, `object_id`, `object_label`, `details jsonb`, `ip_address`, `created_at`. | DEC-25 |
| `email_logs` (mới) | `created_at`, `kind`, `to_address`, `subject`, `body`, `status`, `error`. CHECK `ck_email_logs_kind`, `ck_email_logs_status`, `ck_email_logs_body_notifications_only` (chỉ `assigned`/`commented` có nội dung), `ck_email_logs_error_only_on_failure`. Index `idx_email_logs_created`. Không có FK. | DEC-36 |
| Hạ tầng | `django_session`, `vulntrack_cache` (rate limit), bảng `django_migrations`, `django_content_type`. | Django |

### Migration hiện có

| Migration | Nội dung |
|---|---|
| `*/0001_initial` | Bảng và ràng buộc ORM biểu diễn được |
| `accounts/0002_username_immutable` | Trigger chặn đổi `username` (RunSQL, có `reverse_sql`) |
| `findings/0002_engagement_composite_fk` | FK ghép engagement/application, CHECK `jsonb_typeof(affected_assets) = 'array'` |
| `findings/0003_drop_duplicate_engagement_index` | Bỏ index tự sinh trùng với `idx_vulns_engagement` |
| `applications/0002_alter_application_criticality` | Đổi nhãn hiển thị của mức quan trọng. Chỉ cập nhật trạng thái Django, không chạy SQL |
| `audit/0002_email_logs` | Bảng `email_logs` và các CHECK của nó (DEC-36). Bảng mới, không chạm dữ liệu cũ |

---

## 7. Các điểm review đã chốt ngày 2026-12-23

Người dùng đã chốt mọi điểm còn "Cần chốt" trong [01-functional-review.md](01-functional-review.md). Không còn điểm nào chờ quyết định.

| Mục review | Quyết định | Trạng thái |
|---|---|---|
| A-08 Lead thu hồi, đổi quyền Developer | Cho phép trên application Lead có membership | Đã làm (DEC-33) |
| B-06 Thêm thành viên tiết lộ email đã đăng ký | Chấp nhận rủi ro: chỉ nhóm điều phối (Admin, Lead) dùng được ô này; ghi trong access-control.md | Đã ghi nhận |
| C-01 Đưa báo cáo về Draft sau khi Developer đã làm | Giữ: nhóm xử lý về Draft từ mọi trạng thái, chỉ cảnh báo trên form | Giữ như hiện tại (DEC-10) |
| C-02 Ai đóng `Won't fix` | Giữ: Admin, Lead, Pentester có membership; bắt buộc ghi chú khi đóng (DEC-09) | Giữ như hiện tại |
| C-03 Lý do khi retest thất bại hoặc mở lại | Giữ: ghi chú tùy chọn, chỉ bắt buộc khi đóng | Giữ như hiện tại |
| D-02 Bản nháp tạo nhầm | Không làm xóa nháp. Đóng `Won't fix` với ghi chú "Tạo nhầm" | Giữ cách tạm |
| D-04 Thông báo | Email qua Gmail SMTP (app password đặt trong `.env`) khi được giao việc và khi có bình luận mới. Chỉ gửi người được giao, trừ người viết bình luận; không gửi bình luận nội bộ và báo cáo Draft cho Developer. Email chỉ có mã báo cáo và liên kết, không có tiêu đề, mức độ, nội dung | Đã làm (DEC-35) |
| D-05 Phân công Pentester theo engagement | Giữ phân công theo application | Giữ như hiện tại |
| D-06 Tạo báo cáo sau ngày kết thúc engagement | Giữ: cho phép, không nhắc | Giữ như hiện tại |
| D-07 Liên kết báo cáo trùng, tái xuất hiện | Không làm. Ghi mã báo cáo cũ trong mô tả hoặc bình luận; tìm kiếm theo mã đã có | Giữ như hiện tại |
| D-10 SLA theo mức độ | Giữ: form phân công chỉ gợi ý hạn (Critical 7, High 30, Medium 60, Low 90, Info 180 ngày) | Giữ như hiện tại |
| D-11 Dashboard số liệu theo thời gian | Trang chủ có tổng quan báo cáo mở theo mức độ và các danh sách Quá hạn, Chờ retest, Nháp gần đây (DEC-30) | Đã có, không mở rộng |
| D-12 Xuất Excel ngoài engagement | Thêm xuất theo bộ lọc hiện tại của danh sách Vulnerabilities, trong phạm vi quyền, không gồm Draft, chỉ nhóm nội bộ, ghi audit, giữ mẫu 9 cột và thứ tự đang chọn. Không làm xuất theo application | Đã làm (DEC-34) |
| D-13 Thao tác hàng loạt | Ngoài phạm vi | Không làm |
| E-12 Mô tả `created_by`, `assigned_to` | Sửa mô tả trong `db_description.md` | Đã sửa |
| F-05 Tham chiếu hỏng | Không còn tham chiếu tới `ui-demo`, `controls.css`, `app-overrides.css` | Đã xử lý |
| F-06–F-08 Cấu trúc lại bộ đặc tả | Hoãn; giữ là đề xuất ở review 01 mục 10 | Hoãn |
