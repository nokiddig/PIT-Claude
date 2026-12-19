# Quick Guide

**Đường dẫn** `/guide/` · **Use case** mọi vai trò, kể cả người chưa đăng nhập (DEC-31).

- Mở bằng nút **Quick Guide** ở cuối thanh bên (mọi trang sau khi đăng nhập) hoặc ở góc phải trên của trang đăng nhập, đăng ký và đặt lại mật khẩu.
- Trang mở được khi chưa đăng nhập và chỉ chứa nội dung hướng dẫn tĩnh, không chứa dữ liệu application, engagement hay Vulnerability. Chưa đăng nhập thì trang dùng khung riêng có nút **Đăng nhập**. Đã đăng nhập thì trang nằm trong khung ứng dụng, nút Quick Guide được đánh dấu đang mở, và đầu trang ghi vai trò hiện tại kèm liên kết tới mục của vai trò đó (Admin chỉ thấy tên vai trò, không có liên kết).
- Nội dung gồm tám mục, có mục lục: Bắt đầu (khái niệm, đăng nhập, tài khoản mới), Vai trò (Lead, Pentester, Developer; không có mục riêng cho Admin), Màn hình làm việc, Vòng đời báo cáo, Việc thường làm, Nội dung và minh chứng và bình luận, Các trường hợp thường gặp, Lưu ý bảo mật.
- Các con số lấy từ cấu hình đang chạy: dung lượng tệp tối đa (`ATTACHMENT_MAX_MB`), hạn gợi ý theo mức độ (`SLA_DAYS`) và việc có mở đăng ký tự do hay không (`REGISTRATION_OPEN`).
- Chỉ nhận `GET` và `HEAD`.
