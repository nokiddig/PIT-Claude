@AGENTS.md

## Ghi chú riêng cho Claude Code

- Quy trình 6 bước trong `AGENTS.md` là bắt buộc. Với yêu cầu nhiều bước, lập danh sách việc và cập nhật trạng thái từng bước.
- Trước khi sửa một file, đọc phần liên quan của file đó; với `apps/core/permissions.py` luôn đọc toàn bộ.
- Chạy `make lint check test` trước khi báo hoàn thành và dán tóm tắt kết quả (số test, lỗi nếu có) vào câu trả lời.
- Trên máy phát triển có container của các dự án khác (ví dụ `pentestissuetracker-*`, `artex-*`). Chỉ dùng `docker compose` trong thư mục repo này (project `vulntrack`).
- Trả lời người dùng bằng tiếng Việt.
