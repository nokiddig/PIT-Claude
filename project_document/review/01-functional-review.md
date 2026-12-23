# Bước 1 · Review đặc tả nghiệp vụ, chức năng và database

Phạm vi review: toàn bộ `project_document/function/`, `project_document/database/` và các phần nghiệp vụ trong `project_document/architecture/`. Mỗi mục có mã để tham chiếu khi cập nhật tài liệu. Mức độ:

- **Cao**: mâu thuẫn khiến hai người triển khai cho ra hai hệ thống khác nhau, hoặc lỗ hổng phân quyền/rò rỉ dữ liệu.
- **TB**: thiếu use case hoặc quy tắc khiến người dùng bị kẹt, hoặc schema không đủ cho đặc tả.
- **Thấp**: diễn đạt, đặt tên, tham chiếu hỏng, chi tiết UI.

Cột **Đã xử lý trong bản dựng** cho biết lựa chọn đã áp dụng trong mã nguồn ở `backend/` (chi tiết ở [03-implementation-decisions.md](03-implementation-decisions.md)). Mọi mục từng ghi "Cần chốt" đã được người dùng chốt ngày 2026-12-23; bảng tổng hợp ở [03 mục 7](03-implementation-decisions.md#7-các-điểm-review-đã-chốt-ngày-2026-12-23).

---

## 1. Tóm tắt

| Nhóm | Cao | TB | Thấp |
|---|---|---|---|
| A. Mâu thuẫn giữa các tài liệu | 4 | 4 | 2 |
| B. Lỗ hổng phân quyền / rò rỉ dữ liệu | 4 | 2 | 0 |
| C. Vòng đời trạng thái | 1 | 4 | 1 |
| D. Use case còn thiếu | 1 | 9 | 3 |
| E. Database so với đặc tả | 2 | 6 | 3 |
| F. Phi chức năng, tài liệu, tham chiếu | 0 | 4 | 4 |

**Năm điểm phải chốt trước khi coi đặc tả là "chuẩn":**

1. **B-01** Quyền giao việc đang cho phép Pentester (và Lead) cấp quyền đọc application cho bất kỳ Developer nào trong hệ thống. AC-07 và AC-21 mâu thuẫn trực tiếp về điểm này.
2. **A-01** Lead không có app role riêng nên phải làm `owner`; khái niệm "đầu mối dự án" bị trộn với "người điều phối".
3. **B-02 / B-03** Khi công bố báo cáo, mọi bình luận, ghi chú trạng thái và minh chứng của giai đoạn nháp lộ ra cho Developer; không có kênh trao đổi nội bộ.
4. **D-01** Tài khoản do Admin tạo không có cách đặt mật khẩu; không có luồng quên mật khẩu, đổi mật khẩu.
5. **E-01** Schema tham chiếu (10 bảng) đã lạc hậu so với kiến trúc: thiếu `revision`, `session_epoch`, email chờ xác minh, bộ đếm mã báo cáo, `audit_events`, metadata tệp. Cần một schema "chuẩn" duy nhất.

---

## 2. Bảng thuật ngữ đề xuất bổ sung (gốc của nhiều mâu thuẫn)

Các tài liệu dùng cùng một từ cho nhiều nghĩa. Đề xuất thêm `function/glossary.md` và dùng thống nhất:

| Thuật ngữ | Nghĩa duy nhất | Đang bị dùng lẫn với |
|---|---|---|
| **Phân công kiểm thử** | Membership `app_role = pentester` trên application | "Pentester được phân công", "được giao application" |
| **Phân công xử lý** | `vulnerabilities.assigned_to` trỏ tới một Developer | "giao việc", "người phụ trách", "người xử lý" |
| **Nhóm xử lý** | Admin; Lead có membership; Pentester có phân công kiểm thử | đôi chỗ chỉ ghi "Admin hoặc Lead" |
| **Maintainer** | Developer đang hoạt động có `dev_maintainer` trên application | đôi chỗ ngầm hiểu là "người được giao" |
| **Đã công bố** | `status <> 'draft'` | "báo cáo", "Vulnerability" |
| **Đã đóng** | `status IN ('fixed','wont_fix')` | "Done" trên timeline |
| **Owner / đầu mối** | Người liên hệ của application, hiển thị ở khối liên hệ | đang được dùng như cách cấp quyền cho Lead |
| **Vulnerability / báo cáo / finding** | Cùng một bản ghi `vulnerabilities` | module tên `findings`, trang tên "Vulnerability", văn bản dùng "báo cáo" |

---

## 3. Nhóm A · Mâu thuẫn giữa các tài liệu

| Mã | Mức | Vấn đề | Vị trí | Đề xuất | Đã xử lý trong bản dựng |
|---|---|---|---|---|---|
| A-01 | Cao | Lead không có app role. `access-control.md` buộc Admin cấp `owner` cho Lead, nên Lead xuất hiện trong khối "đầu mối liên hệ" dù không sở hữu application. `pre-implementation-review.md` cũng tự ghi nhận điểm này nhưng chưa chốt. | access-control.md (dòng "Với tập app role hiện tại…"), pre-implementation-review.md | Thêm `app_role = 'lead'` (vai trò nghiệp vụ cho global role `lead`). `owner` chỉ còn nghĩa "đầu mối liên hệ", ai cũng có thể giữ cùng một vai trò nghiệp vụ. | Có: thêm `lead` vào `app_role`. |
| A-02 | Cao | Ai được giao việc? `developer.md`: "Admin hoặc Lead chọn". `access-control.md` và `vulnerability-details.md`: cả Pentester có phân công kiểm thử. | roles/developer.md, access-control.md, pages/vulnerability-details.md | Chốt một nguồn: Nhóm xử lý được giao việc, với giới hạn ở B-01. | Có (xem B-01). |
| A-03 | Cao | Ứng viên nhận việc: AC-07 yêu cầu giao được cho Developer **chưa có membership** (hệ thống tự cấp `dev_maintainer`), AC-21 yêu cầu danh sách người xử lý **chỉ gồm Maintainer** của application, `vulnerability-details.md` lại cho phép "nâng `dev_viewer` hiện có". Ba quy tắc khác nhau. | database-and-acceptance.md AC-07, AC-21; pages/vulnerability-details.md | Chọn một quy tắc. Đề xuất ở B-01. | Có. |
| A-04 | Cao | Nơi tạo/sửa engagement không thống nhất: AC-02 "tạo từ Trang chủ", ADM-03 "Quản lý engagements, Trang chủ hoặc Chi tiết engagement", LEAD-01 "Chi tiết application", `engagement-details.md` "Tạo engagement từ chi tiết application", còn `home.md` không có nút tạo nào. | AC-02, roles/admin.md, roles/lead.md, pages/home.md, pages/engagement-details.md | Liệt kê một lần trong trang engagement: tạo ở Chi tiết application và trang Engagements (có chọn application); sửa ở Chi tiết engagement. Trang chủ chỉ có lối tắt. | Có: tạo ở Chi tiết application, `/engagements/` (chọn application) và khu quản trị; sửa ở Chi tiết engagement. |
| A-05 | TB | `/admin` vừa là khu quản trị tự xây của Vulntrack vừa được nhắc là "Django Admin" để quản lý tag (ADM-08) và "tạo trực tiếp qua Django Admin bị tắt". Hai giao diện không thể cùng URL. | pages/admin.md, roles/admin.md ADM-08, pages/manage-vulnerabilities.md | Khu quản trị Vulntrack giữ `/admin/`; bổ sung màn hình quản lý tag trong đó. Không mở Django Admin cho người dùng (hoặc đặt ở URL khác, chỉ cho vận hành). | Có: `/admin/tags/`, không mount Django Admin. |
| A-06 | TB | Thanh bên có mục **Applications** và kiến trúc có `/applications`, nhưng không có trang đặc tả danh sách application cho Lead/Pentester/Developer (chỉ có màn hình quản trị). | function/README.md, modules-and-interfaces.md | Thêm `pages/applications.md`: danh sách application trong phạm vi, mã, tên, mức quan trọng, số báo cáo đang mở, app role của tôi. | Có: `/applications/`. |
| A-07 | TB | Nút **Thêm thành viên** được yêu cầu xuất hiện trên danh sách Vulnerability, danh sách Engagements, danh sách Applications và các trang chi tiết. Từ trang danh sách không có application ngữ cảnh, và việc cấp quyền rải rác nhiều nơi khó kiểm soát. | access-control.md, pages/vulnerability-details.md | Chỉ đặt ở Chi tiết application (và khu quản trị). Từ Chi tiết Vulnerability, khung phân công có liên kết "Thêm thành viên" về application của báo cáo. | Có. |
| A-08 | TB | Lead có thể **thêm** Developer nhưng không thể **thu hồi** hay đổi Maintainer ↔ Viewer. Thêm nhầm phải nhờ Admin. | access-control.md bảng quyền | Cho Lead thu hồi/đổi membership Developer mà chính application đó, hoặc ghi rõ lý do không cho. | Đã chốt 2026-12-23: Lead đổi Maintainer ↔ Viewer và thu hồi Developer trên application mình có membership (DEC-33). |
| A-09 | Thấp | Bảng chức năng theo trang ghi Admin/Lead/Pentester chỉ "Đăng nhập", nhưng Quản lý users có "Tạo bản ghi người dùng… phải xác minh email và thiết lập thông tin đăng nhập". Không rõ người được tạo đặt mật khẩu ở đâu (xem D-01). | function/README.md, pages/manage-users.md | Ghi rõ luồng mời. | Có (D-01). |
| A-10 | Thấp | Quy tắc username (3–100 ký tự, chữ/số/`.`/`_`/`-`, bắt đầu bằng chữ hoặc số) chỉ có ở trang đăng ký, trang Quản lý users chỉ ghi "tối đa 100 ký tự". Admin có thể tạo username mà người dùng không thể tự đăng ký. | pages/authentication.md, pages/manage-users.md | Một validator dùng chung. | Có. |

---

## 4. Nhóm B · Lỗ hổng phân quyền và rò rỉ dữ liệu

| Mã | Mức | Vấn đề | Kịch bản xấu | Đề xuất | Đã xử lý trong bản dựng |
|---|---|---|---|---|---|
| B-01 | Cao | "Khi giao Vulnerability cho Developer đang hoạt động và đã xác minh email, hệ thống cấp `dev_maintainer` cùng giao dịch." Kết hợp với việc Pentester được giao việc, **Pentester gián tiếp cấp quyền đọc application** cho bất kỳ ai, trong khi ma trận nói Pentester không được thêm thành viên. | Pentester giao báo cáo cho một tài khoản tự đăng ký (Developer không thuộc dự án) → tài khoản đó đọc toàn bộ báo cáo đã công bố của application. | Ứng viên nhận việc chỉ là Developer **đã có membership** trên application. Admin/Lead được chọn cả `dev_viewer` (tự nâng lên Maintainer). Pentester chỉ chọn người đã là `dev_maintainer`. Người ngoài phải được thêm thành viên trước. | Có. |
| B-02 | Cao | Khi chuyển `draft → new`, Developer thấy **toàn bộ** bình luận, minh chứng và lịch sử đã có (access-control.md). Không có cách trao đổi nội bộ giữa Pentester và Lead trên cùng báo cáo. | Bình luận nháp kiểu "lỗi này có thể leo thang lên RCE, chưa thử" hoặc credential thử nghiệm bị đọc bởi đối tác bên ngoài. | Thêm cờ **Nội bộ** cho bình luận (Developer không bao giờ thấy). Bình luận tạo khi báo cáo đang `draft` mặc định là nội bộ. | Có: `vuln_comments.is_internal`. |
| B-03 | Cao | Lịch sử trạng thái hiển thị đầy đủ cho Developer, gồm bản ghi tạo nháp và ghi chú khi đưa về `draft`. | Ghi chú "trả về nháp vì PoC lộ token production" hiển thị cho Developer. | Developer không thấy các bản ghi có `new_status = 'draft'`. | Có. |
| B-04 | Cao | Hồ sơ cá nhân: "Người đã đăng nhập có thể mở hồ sơ của tài khoản đang hoạt động và đã xác minh". Tài khoản **tự đăng ký**, không có membership nào, vẫn xem được tên, username, vai trò của mọi người khi có ID. | Người ngoài tự đăng ký rồi thu thập danh sách nhân sự bảo mật qua liên kết hồ sơ bị lộ. | Chỉ chính chủ, Admin và người có **chung application đang hoạt động** mới xem được hồ sơ; còn lại trả `404`. | Có. |
| B-05 | TB | Tự đăng ký mở cho bất kỳ email nào (đã được `pre-implementation-review` nêu nhưng chưa chốt). Với công cụ chứa lỗ hổng chưa vá, đây là bề mặt tấn công lớn. | Spam tài khoản, dò email đã đăng ký qua thông báo "email đã tồn tại". | Cấu hình bật/tắt đăng ký, giới hạn tên miền email, thông báo trung tính khi email trùng, giới hạn tần suất. | Có: `REGISTRATION_OPEN`, `REGISTRATION_ALLOWED_DOMAINS`, rate limit. |
| B-06 | TB | Ô "Thêm Developer bằng email" trả lỗi khác nhau cho email tồn tại/không tồn tại → Lead dò được ai đã đăng ký. Rủi ro thấp vì Lead là nội bộ, nhưng nên ghi nhận. | — | Chấp nhận, ghi rõ trong đặc tả. | Chấp nhận rủi ro (chốt 2026-12-23): chỉ Admin, Lead dùng được ô này; đã ghi trong access-control.md. |

---

## 5. Nhóm C · Vòng đời trạng thái

Đặc tả cho phép **Nhóm xử lý chuyển từ bất kỳ trạng thái nào sang bất kỳ trạng thái nào**. Linh hoạt, nhưng có các hệ quả chưa được mô tả:

| Mã | Mức | Vấn đề | Đề xuất | Đã xử lý trong bản dựng |
|---|---|---|---|---|
| C-01 | Cao | `fixed → draft` / `in_progress → draft` sau khi Developer đã làm việc: báo cáo, bình luận **của chính Developer** và phân công biến mất khỏi họ, liên kết cũ trả `404`. Đặc tả không nói phân công có giữ lại không. | Chỉ cho về `draft` khi báo cáo chưa có hoạt động của Developer, hoặc bắt buộc ghi chú + cảnh báo rõ. Phân công giữ nguyên nhưng Developer mất quyền đọc cho đến khi công bố lại. | Đã chốt 2026-12-23: giữ như hiện tại, cho về Draft từ mọi trạng thái, chỉ cảnh báo trên form (DEC-10). |
| C-02 | TB | Pentester có thể đặt `wont_fix` (chấp nhận rủi ro). Chấp nhận rủi ro thường là quyết định của chủ sở hữu/Lead, không phải người kiểm thử. `wont_fix` cũng đang gộp "chấp nhận rủi ro" và "false positive". | Giới hạn `wont_fix` cho Admin/Lead, hoặc thêm lý do đóng (`accepted_risk`, `false_positive`, `duplicate`) và thời hạn xem lại rủi ro. | Đã chốt 2026-12-23: giữ như hiện tại, Admin, Lead, Pentester có membership đóng được `Won't fix`, bắt buộc ghi chú khi đóng (DEC-09). |
| C-03 | TB | Retest thất bại (`in_review → in_progress`) không bắt buộc ghi lý do, dù `db_description` nói `note` dùng cho "lý do reject fix". | Bắt buộc ghi chú khi `in_review → in_progress` và khi mở lại báo cáo đã đóng. | Đã chốt 2026-12-23: giữ ghi chú tùy chọn; chỉ bắt buộc khi đóng (Fixed, Won't fix). |
| C-04 | TB | `new → fixed` trực tiếp, bỏ qua retest và không cần minh chứng `retest_evidence`. | Cho phép nhưng hiển thị cảnh báo khi đóng `fixed` mà chưa có minh chứng retest. | Có cảnh báo trên form. |
| C-05 | TB | Chỉ `fixed` có mốc thời gian (`fixed_at`). Không đo được thời gian đóng của `wont_fix`, không tính được MTTR theo đúng nghĩa "thời gian đến khi đóng". | Thêm `closed_at` cho mọi trạng thái đóng. | Có: thêm `closed_at`. |
| C-06 | Thấp | Timeline 4 mốc gộp `Draft` và `New` vào cùng mốc. Với nhóm nội bộ, bản nháp chưa công bố trông giống báo cáo đã công bố. | Với nội bộ, hiển thị mốc "Draft" riêng hoặc huy hiệu nổi bật. | Có huy hiệu `Draft` nổi bật. |

Sơ đồ trạng thái chuẩn nên được đưa vào `access-control.md`:

```mermaid
stateDiagram-v2
    [*] --> draft: Tạo (Nhóm xử lý)
    draft --> new: Công bố
    new --> in_progress: Nhóm xử lý / Maintainer được giao
    in_progress --> in_review: Nhóm xử lý / Maintainer được giao
    in_review --> fixed: Retest đạt (Final comment)
    in_review --> in_progress: Retest không đạt
    new --> wont_fix: Chấp nhận rủi ro (Final comment)
    fixed --> in_progress: Mở lại
    note right of draft: Nhóm xử lý được chuyển\ngiữa mọi trạng thái (đặc tả gốc)
```

---

## 6. Nhóm D · Use case còn thiếu

| Mã | Mức | Use case thiếu | Vì sao cần | Đã xử lý trong bản dựng |
|---|---|---|---|---|
| D-01 | Cao | **Thiết lập mật khẩu cho tài khoản do Admin tạo**, quên mật khẩu, đổi mật khẩu. | Không có thì Lead/Pentester/Admin thứ hai không đăng nhập được; người quên mật khẩu bị khóa vĩnh viễn. | Có: email mời đặt mật khẩu, quên mật khẩu, đổi mật khẩu. |
| D-02 | TB | **Hủy/xóa bản nháp** tạo nhầm hoặc trùng. Hiện chỉ có "Hủy bản nháp" cho dữ liệu chưa lưu. | Danh sách nháp tích tụ rác, mã báo cáo bị chiếm. | Đã chốt 2026-12-23: không làm xóa nháp; đóng `Won't fix` với ghi chú "Tạo nhầm". |
| D-03 | TB | **Xóa/thay minh chứng** tải nhầm (ví dụ ảnh chứa mật khẩu thật). | Không gỡ được dữ liệu nhạy cảm đã tải lên. | Có: người tải hoặc Admin/Lead gỡ (xóa mềm) khi báo cáo chưa đóng. |
| D-04 | TB | **Thông báo**: được giao việc, báo cáo đổi trạng thái, có bình luận mới, sắp/đã quá hạn. | Developer không biết mình được giao; Pentester không biết có báo cáo chờ retest. | Đã chốt 2026-12-23: email qua Gmail SMTP khi được giao việc và khi có bình luận mới, chỉ gửi người được giao, nội dung chỉ có mã báo cáo và liên kết. Đã làm (DEC-35). Không làm thông báo đổi trạng thái, sắp/đã quá hạn. |
| D-05 | TB | **Vòng đời engagement** (lên kế hoạch / đang chạy / đã kết thúc) và **phân công Pentester theo engagement**. Hiện phân công kiểm thử theo application, nên mọi Pentester của application tạo được báo cáo trong mọi đợt. | Lead "theo dõi tình trạng các task" nhưng không có khái niệm task hay người làm của từng đợt. | Trạng thái đợt suy ra từ ngày (Sắp diễn ra / Đang diễn ra / Đã kết thúc). Phân công theo engagement: đã chốt 2026-12-23, giữ theo application. |
| D-06 | TB | Có được **tạo báo cáo trong engagement đã quá `end_date`** không? | Retest sau đợt thường xảy ra; ngược lại có thể muốn khóa đợt đã kết thúc. | Đã chốt 2026-12-23: cho phép, không hiển thị nhắc nhở. |
| D-07 | TB | **Retest ở đợt sau / lỗi tái xuất hiện / trùng lặp**. Một báo cáo chỉ gắn một engagement. | Không truy vết được "lỗi PAY-012 tái xuất hiện ở đợt Q3". | Đã chốt 2026-12-23: không làm; ghi mã báo cáo cũ trong mô tả hoặc bình luận. |
| D-08 | TB | **Màn hình xem audit** cho Admin. Kiến trúc có `audit_events` nhưng không có trang nào đọc. | Audit không đọc được thì không có giá trị kiểm toán. | Có: `/admin/audit/`. |
| D-09 | TB | **Quản lý danh mục tag** (đổi tên, đổi màu, gộp, xóa). Hiện ai sửa báo cáo cũng tạo được tag mới, dễ sinh "XSS", "xss", "Xss". | Bộ lọc theo tag mất ý nghĩa. | Có: `/admin/tags/`, tag duy nhất không phân biệt hoa thường. |
| D-10 | TB | **SLA mặc định** theo mức độ (ví dụ Critical 7 ngày, High 30 ngày). Hiện hạn nhập tay. | Thiếu nhất quán, khó đo tuân thủ. | Đã chốt 2026-12-23: giữ hạn nhập tay; form phân công gợi ý hạn theo mức độ. |
| D-11 | Thấp | **Dashboard số liệu** cho Lead: số báo cáo mở theo mức độ, quá hạn, chờ retest, MTTR. | "Theo dõi tình trạng" là mục tiêu chính của Lead. | Có: thẻ số liệu trên Trang chủ. |
| D-12 | Thấp | **Xuất Excel theo application** hoặc theo bộ lọc hiện tại. | Báo cáo định kỳ cho chủ application. | Đã chốt 2026-12-23 và đã làm: xuất theo bộ lọc danh sách Vulnerabilities, giữ mẫu 9 cột (DEC-34); không làm theo application. |
| D-13 | Thấp | **Thao tác hàng loạt** (giao việc, đổi trạng thái nhiều báo cáo). | Đợt kiểm thử lớn có hàng chục báo cáo. | Ngoài MVP. |

---

## 7. Nhóm E · Database so với đặc tả và kiến trúc

| Mã | Mức | Vấn đề | Đề xuất | Đã xử lý trong bản dựng |
|---|---|---|---|---|
| E-01 | Cao | Schema tham chiếu `db_ver1.0.sql` (10 bảng) **thiếu các cột/bảng mà kiến trúc bắt buộc**: `vulnerabilities.revision`, `users.session_epoch`, email chờ xác minh, mật khẩu/last_login, bộ đếm mã báo cáo theo application, `audit_events`, `export_jobs`, metadata tệp (`storage_key`, size, checksum). `db_description.md` vẫn ghi "10 bảng". | Phát hành `db_ver1.1` khớp với kiến trúc, hoặc tuyên bố rõ Django migrations là nguồn duy nhất và sinh lại tài liệu schema từ đó. | Có: Django migrations là nguồn; tài liệu schema cập nhật ở 03-implementation-decisions.md. |
| E-02 | Cao | `ON DELETE CASCADE` từ `applications` xuống engagements, vulnerabilities, attachments, comments, logs. Một lệnh `DELETE` vận hành xóa sạch lịch sử kiểm toán, trái với chính sách "chỉ xóa mềm". | Đổi sang `RESTRICT/PROTECT` cho các bảng nghiệp vụ; chỉ giữ cascade cho bảng phụ thuộc thuần (membership, tag link). | Có: `PROTECT`. |
| E-03 | TB | Đặc tả: username **duy nhất không phân biệt hoa thường và bất biến**; schema: `username VARCHAR(100) UNIQUE` (phân biệt hoa thường), không có trigger chặn sửa. | Unique index trên `LOWER(username)` + trigger chặn `UPDATE` username. | Có. |
| E-04 | TB | `tags.name UNIQUE` phân biệt hoa thường; `color_hex` không có CHECK định dạng. | Unique trên `LOWER(name)`, CHECK `^#[0-9a-fA-F]{6}$`. | Có. |
| E-05 | TB | `due_date TIMESTAMPTZ` nhưng UI chọn **ngày**. Không định nghĩa múi giờ: hạn "15/03" ở UTC là 07:00 sáng 15/03 giờ Việt Nam. | Quy ước: hạn = 23:59:59 ngày được chọn theo `Asia/Ho_Chi_Minh`, hoặc đổi cột sang `DATE`. | Có: lưu cuối ngày theo giờ Việt Nam. |
| E-06 | TB | `updated_at` chỉ có default lúc chèn; không có trigger, phụ thuộc ứng dụng nhớ cập nhật. `applications`, `engagements` không có `updated_at`. | Dùng `auto_now` ở ORM và thêm cột cho application/engagement. | Có. |
| E-07 | TB | Không có bảng/biến lưu **phiên bản schema** cho đường migration SQL thủ công 001–003. Tài liệu bảo "kiểm tra trạng thái" nhưng không nói kiểm tra bằng gì. | Bảng `schema_migrations` hoặc chỉ dùng Django migrations. | Có: Django migrations. |
| E-08 | TB | `users` xóa thì `application_members` cascade, nhưng `vulnerabilities.created_by`, `attachments.uploaded_by`, comments, logs là `NO ACTION`. Hành vi xóa user không nhất quán (dù chính sách là không xóa). | `PROTECT` toàn bộ tham chiếu tới users. | Có. |
| E-09 | TB | `attachments.file_url TEXT` gợi ý lưu URL công khai, mâu thuẫn với yêu cầu kho riêng tư + endpoint kiểm tra quyền. | Đổi thành `storage_key` + `size` + `sha256` + trạng thái + xóa mềm. | Có. |
| E-10 | Thấp | `vuln_status_enum` khai báo `draft` ở cuối, nên `ORDER BY status` xếp nháp sau cùng, trái với thứ tự vòng đời. | Đặt `draft` đầu tiên hoặc sắp xếp theo bảng thứ tự riêng. | Có: sắp xếp theo thứ tự vòng đời ở ứng dụng. |
| E-11 | Thấp | `vuln_comments` có `is_edit` nhưng không có `updated_at`; không biết sửa lúc nào. | Thêm `updated_at`. | Có. |
| E-12 | Thấp | `db_description.md` mô tả `created_by` là "Pentester tạo" và `assigned_to` là "Developer được giao" trong khi Admin/Lead cũng tạo báo cáo. | Sửa mô tả. | Đã sửa `db_description.md`. |

Ghi chú kỹ thuật cho người triển khai: FK ghép `(engagement_id, application_id) … ON DELETE SET NULL (engagement_id)` cần PostgreSQL ≥ 15 và **Django không biểu diễn được FK ghép**; phải tạo bằng `RunSQL` trong migration. `CompositePrimaryKey` của Django 5.2 chưa hỗ trợ Django Admin và một số form, nên dùng khóa UUID thay thế + `UniqueConstraint` (xem Bước 2).

---

## 8. Nhóm F · Phi chức năng, cấu trúc tài liệu, tham chiếu hỏng

| Mã | Mức | Vấn đề | Đề xuất | Trạng thái |
|---|---|---|---|---|
| F-01 | TB | Mục tiêu vận hành (50 người dùng đồng thời, 100.000 báo cáo, RPO 15 phút, PITR) lệch xa quy mô thực tế 5–10 người. Kéo theo worker, hàng đợi, S3, export bất đồng bộ. | Xem Bước 2. | Theo Bước 2 (review 02). |
| F-02 | TB | Chưa định nghĩa: chính sách mật khẩu, khóa sau nhiều lần đăng nhập sai, thời gian hết phiên, 2FA cho Admin. | Bổ sung mục "Bảo mật tài khoản". Bản dựng: mật khẩu ≥ 8 ký tự theo validator Django (DEC-15), giới hạn tần suất đăng nhập, phiên hết hạn sau 12 giờ. | Đã áp dụng (DEC-15). |
| F-03 | TB | Chưa có con số giới hạn tệp: dung lượng tối đa, định dạng cho phép, thời gian lưu minh chứng. | Bản dựng: 20 MB, ảnh PNG/JPEG/GIF/WebP, PDF, TXT/LOG/JSON/XML, ZIP, MP4; kiểm tra chữ ký tệp. | Đã áp dụng. |
| F-04 | TB | Múi giờ, ngôn ngữ, định dạng ngày chưa chốt. Nhãn trạng thái tiếng Anh, giao diện tiếng Việt. | Bản dựng: `Asia/Ho_Chi_Minh`, `dd/mm/yyyy`, giao diện tiếng Việt, giữ nhãn trạng thái/mức độ tiếng Anh như thuật ngữ nghề. | Đã áp dụng. |
| F-05 | Thấp | Tham chiếu hỏng: `project_document/ui-demo/index.html` (prototype), `frontend/static/vulntrack/controls.css`, `app-overrides.css` không tồn tại trong repo. | Bổ sung hoặc bỏ tham chiếu. | Đã xử lý: không còn tham chiếu nào tới các tệp này. |
| F-06 | Thấp | AC-25, AC-26 trộn yêu cầu giao diện (42px, cỡ chữ 13/11px, "bốn mốc trên một hàng") vào tiêu chí nghiệm thu nghiệp vụ. | Chuyển sang tài liệu design system; AC chỉ giữ hành vi. | Hoãn (chốt 2026-12-23), giữ là đề xuất. |
| F-07 | Thấp | Cùng một quy tắc được viết lại ở 3–4 nơi (bảng quyền, trang vai trò, trang chức năng, AC), là nguyên nhân chính của nhóm A. | Ma trận quyền và bảng trạng thái là **nguồn duy nhất**; trang vai trò và trang chức năng chỉ dẫn link, không chép lại điều kiện. | Hoãn (chốt 2026-12-23), giữ là đề xuất. |
| F-08 | Thấp | AC không trỏ về use case/quy tắc mà nó kiểm. | Thêm cột "Kiểm quy tắc" (ví dụ `BR-ASSIGN-01`) và đánh mã quy tắc nghiệp vụ. | Hoãn (chốt 2026-12-23), giữ là đề xuất. |

---

## 9. Ba trang Vulnerability chồng chéo

Hiện có **ba** danh sách Vulnerability: `/vulnerabilities` (lọc application/trạng thái/mức độ), `/search` (thêm nhãn, quá hạn, được giao cho tôi) và `/admin/vulnerabilities` (thêm người phụ trách, chưa phân công). Admin vốn đã thấy mọi báo cáo ở `/vulnerabilities`.

Đề xuất: một danh sách `/vulnerabilities` với bộ lọc đầy đủ; `/search` là tìm nhanh đa loại (application, engagement, báo cáo) có liên kết "xem tất cả" sang danh sách đã lọc; màn hình quản trị chỉ thêm các cột/bộ lọc quản trị. Bản dựng dùng chung một bộ lọc cho cả ba để tránh lệch hành vi.

---

## 10. Đề xuất cấu trúc lại bộ tài liệu

```text
function/
  README.md               # bối cảnh, luồng chính, mục lục
  glossary.md             # MỚI: thuật ngữ ở mục 2
  business-rules.md       # MỚI: quy tắc đánh mã BR-xx (quyền, trạng thái, giao việc, hiển thị)
  access-control.md       # chỉ còn ma trận + sơ đồ trạng thái, trỏ tới BR-xx
  roles/*.md              # use case, không chép lại điều kiện quyền
  pages/*.md              # + applications.md, audit.md, tags.md
  acceptance.md           # AC-xx, mỗi AC trỏ tới BR-xx/UC
database/
  schema.md               # sinh từ Django migrations, thay db_description.md
design/
  design-system.md        # chuyển AC-25/26 và token giao diện sang đây
```
