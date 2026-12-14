# Sơ đồ Vulntrack

Năm sơ đồ dưới đây mô tả Vulntrack ở mức nghiệp vụ, theo đúng quy tắc đang chạy trong code. Mỗi sơ đồ có hai bản:

- **PNG:** độ phân giải gấp đôi, dùng để xem nhanh hoặc chèn vào slide.
- **SVG:** dạng vector, đã nhúng sẵn font Be Vietnam Pro nên hiển thị giống nhau trên mọi máy.

| Sơ đồ | Trả lời câu hỏi | Tệp |
|---|---|---|
| Ngữ cảnh | Hệ thống trao đổi dữ liệu gì với ai? | [PNG](01-context.png), [SVG](01-context.svg) |
| Use case | Mỗi vai trò làm được gì? | [PNG](02-use-case.png), [SVG](02-use-case.svg) |
| Luồng nghiệp vụ chính | Một báo cáo đi qua những bước nào, do ai làm? | [PNG](03-business-flow.png), [SVG](03-business-flow.svg) |
| Vòng đời trạng thái | Báo cáo chuyển trạng thái thế nào, ai được chuyển? | [PNG](04-vulnerability-lifecycle.png), [SVG](04-vulnerability-lifecycle.svg) |
| Tài khoản và kiểm tra quyền | Làm sao vào được workspace? Mỗi yêu cầu bị kiểm tra gì? | [PNG](05-account-access-flow.png), [SVG](05-account-access-flow.svg) |

Mỗi vai trò có một màu riêng, giống nhau trên mọi sơ đồ: Khách màu xám, Developer màu xanh lá, Pentester màu xanh mòng két, Lead màu tím, Admin màu xanh chàm. Ô viền nét đứt là việc hệ thống tự làm. Ô nền đỏ nhạt là kết quả bị từ chối. Mọi hình có màu đều kèm tên vai trò, nên không cần phân biệt màu vẫn đọc được.

## 1. Sơ đồ ngữ cảnh

![Sơ đồ ngữ cảnh](01-context.png)

Sơ đồ dùng ký hiệu luồng dữ liệu mức 0 (Gane–Sarson): toàn bộ Vulntrack là tiến trình 0, xung quanh là 7 tác nhân bên ngoài. Có ba điểm đáng chú ý:

- **Máy chủ email:** hệ thống chỉ gửi email liên quan đến tài khoản, gồm xác minh, lời mời, đặt lại mật khẩu và thông báo đăng ký trùng. Email nghiệp vụ, như báo được giao việc, chưa có (xem D-04 trong [review/03](../review/03-implementation-decisions.md#7-chưa-làm-cần-chốt-nghiệp-vụ-trước)).
- **Đăng ký:** khi đăng ký, khách nhận cùng một thông báo dù email đã có tài khoản hay chưa (DEC-16).
- **Ảnh trong báo cáo:** ảnh HTTPS trong nội dung Markdown do trình duyệt tự tải. Server không tải URL do người dùng nhập (DEC-21), nên giữa server và các trang ảnh bên ngoài không có luồng dữ liệu nào.

## 2. Sơ đồ use case

![Sơ đồ use case](02-use-case.png)

Các vai trò kế thừa nhau: Admin bao trùm Lead, Lead bao trùm Pentester, và mọi vai trò đều có các use case dùng chung. Quan hệ này khớp với `AppAccess` trong [permissions.py](../../backend/apps/core/permissions.py):

- **Nhóm điều phối:** Admin, và Lead có membership trên application.
- **Nhóm xử lý:** nhóm điều phối, cộng với Pentester có `app_role = pentester` trên application.

Sau khi đăng nhập, mỗi use case chỉ áp dụng trên application đang hoạt động mà người dùng có membership. Riêng Admin có phạm vi toàn hệ thống.

Bảng sau đối chiếu từng use case với mã trong đặc tả, để truy ngược khi cần sửa.

| Use case trên sơ đồ | Đặc tả và quyết định |
|---|---|
| Đăng ký tài khoản, Xác minh email | [authentication.md](../function/pages/authentication.md), DEC-16 |
| Đặt mật khẩu từ lời mời của Admin | DEC-17 |
| Quên và đặt lại mật khẩu | DEC-15 |
| Đăng nhập, đăng xuất | [authentication.md](../function/pages/authentication.md), DEC-15 |
| Cập nhật hồ sơ, đổi mật khẩu | ADM-09, LEAD-07, PEN-07, DEV-06, DEC-18 |
| Chọn giao diện và mật độ | DEC-28 |
| Xem trang chủ tổng quan | DEV-01, [home.md](../function/pages/home.md) |
| Tìm kiếm và lọc | ADM-09, LEAD-06, PEN-06, DEV-03, DEC-14 |
| Xem application, engagement, báo cáo | PEN-01, DEV-02, DEV-04, DEC-06 |
| Bình luận, sửa bình luận của mình | PEN-04, DEV-05, DEC-03 |
| Tải xuống minh chứng | DEV-04, DEC-22 |
| Cập nhật tiến độ báo cáo được giao | DEV-05, DEC-10 |
| Quản lý application | ADM-01 |
| Cấp, đổi, thu hồi membership và owner | ADM-02, DEC-01 |
| Quản lý tài khoản | ADM-04, DEC-17, DEC-19, DEC-20 |
| Lưu trữ, khôi phục engagement | [manage-engagements.md](../function/pages/manage-engagements.md), DEC-06 |
| Quản lý tag | ADM-08, DEC-24 |
| Xem nhật ký audit | DEC-25 |
| Tạo, sửa engagement | ADM-03, LEAD-01, LEAD-02, DEC-13 |
| Thêm Developer vào application | [access-control.md](../function/access-control.md), DEC-02 |
| Sửa báo cáo đã đóng | ADM-10, LEAD-08, DEC-10 |
| Gỡ minh chứng của người khác | DEC-22 |
| Xem bản nháp, bình luận nội bộ | DEC-03 |
| Tạo báo cáo nháp | ADM-05, LEAD-03, PEN-02, DEC-12 |
| Sửa báo cáo chưa đóng, gắn tag | PEN-03, DEC-08, DEC-24 |
| Tải lên, gỡ minh chứng của mình | PEN-03, DEC-22 |
| Phân công Developer, đặt hạn | ADM-06, LEAD-04, DEC-02, DEC-11 |
| Xuất Excel theo engagement | LEAD-02, PEN-01, DEC-23 |
| Đổi trạng thái, Nhập Final comment | ADM-07, LEAD-05, PEN-05, DEC-09, DEC-10 |

## 3. Sơ đồ luồng nghiệp vụ chính

![Sơ đồ luồng nghiệp vụ chính](03-business-flow.png)

Sơ đồ đi theo đường thường gặp của một báo cáo: Admin dựng application, Lead mở đợt kiểm thử, Pentester lập báo cáo, Lead công bố và phân công, Developer sửa, Pentester kiểm tra lại, rồi đóng và xuất Excel. Hai vòng lặp là bản nháp chưa đạt yêu cầu và retest chưa đạt.

Cột "Hệ thống tự động" là những việc ghi cùng giao dịch với bước bên trái nó:

- cấp mã báo cáo (DEC-12);
- nâng `dev_viewer` lên `dev_maintainer` khi phân công (DEC-02);
- ghi `fixed_at` và `closed_at` khi đóng (DEC-09);
- ghi audit khi xuất Excel (DEC-23).

## 4. Vòng đời trạng thái Vulnerability

![Vòng đời trạng thái Vulnerability](04-vulnerability-lifecycle.png)

Developer chỉ được tự chuyển hai bước, vẽ bằng đường xanh đậm, và chỉ trên báo cáo được giao cho chính mình (`MAINTAINER_TRANSITIONS` trong [findings/models.py](../../backend/apps/findings/models.py)). Nhóm xử lý chuyển được giữa mọi cặp trạng thái; sơ đồ chỉ vẽ các bước thường gặp.

- **Đóng báo cáo:** sang Fixed hoặc Won't fix đều bắt buộc Final comment.
- **Mở lại:** xóa kết luận và mốc đóng trên báo cáo, nhưng lịch sử vẫn giữ (DEC-09).
- **Thu hồi về Draft:** báo cáo bị ẩn khỏi Developer.

## 5. Luồng tài khoản và kiểm tra quyền

![Luồng tài khoản và kiểm tra quyền](05-account-access-flow.png)

**Bên trái** là hai cách có tài khoản:

- tự đăng ký, được tạo tài khoản Developer chưa xác minh và chưa có membership;
- được Admin mời, rồi tự đặt mật khẩu qua liên kết.

Hai đường gặp nhau ở bước đăng nhập: giới hạn 10 lần thử trong 15 phút, phiên kéo dài 12 giờ (DEC-15).

**Bên phải** là thứ tự kiểm tra mà mọi yêu cầu tới trang nghiệp vụ đi qua. Thứ tự này quyết định mã lỗi trả về (DEC-05): 401 hoặc chuyển tới `/login/` khi chưa đăng nhập, 404 khi ngoài phạm vi xem, 403 khi thấy được nhưng thiếu quyền ghi, 409 khi `revision` đã đổi.

## Cập nhật sơ đồ

Sơ đồ được sinh từ mã nguồn trong [source/](source/). Không sửa trực tiếp các tệp SVG hay PNG.

```bash
python3 project_document/diagrams/source/build.py             # sinh SVG và PNG
python3 project_document/diagrams/source/build.py --svg-only  # chỉ SVG, khi máy không có Chromium
```

Máy chạy lệnh cần:

- Python 3 có `fontTools` và `brotli`, để đo chữ và nhúng font;
- `selenium` cùng `/usr/bin/chromium` và `/usr/bin/chromedriver`, để xuất PNG. Nếu đường dẫn khác, đặt qua biến môi trường `CHROME_BIN` và `CHROMEDRIVER`.

Mọi chữ trên sơ đồ nằm trong [build.py](source/build.py). [vtdiagram.py](source/vtdiagram.py) lo phần vẽ, gồm ô tự co theo chữ, mũi tên, actor, ghi chú và nhúng font. Font không có ký tự mũi tên, nên trong chữ dùng "sang" thay cho "→". Script sẽ báo lỗi ngay nếu một chuỗi dùng ký tự font không hỗ trợ.

Khi một quyết định trong [review/03](../review/03-implementation-decisions.md) thay đổi, sửa chuỗi tương ứng trong `build.py`, chạy lại lệnh trên, rồi mở PNG để soát bố cục.
