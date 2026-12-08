# Triển khai và vận hành

## Môi trường

| Môi trường | Cách chạy |
|---|---|
| Phát triển | Docker Compose cho PostgreSQL, kho đối tượng thử nghiệm, SMTP thử nghiệm, web và worker. Seed tài khoản và dữ liệu giả lập. |
| Staging | Cùng loại dịch vụ và cấu hình quyền như production. Dùng dữ liệu tổng hợp đại diện cho kích thước báo cáo và số lượng minh chứng. |
| Production | Nginx kết thúc TLS và chỉ chuyển tiếp các route đã cấu hình. Gunicorn chạy web. Worker dùng cùng image, lệnh khởi động riêng. PostgreSQL và kho đối tượng ở mạng riêng hoặc dùng dịch vụ được quản lý. |

Cấu hình và secrets tách theo môi trường. Nginx thiết lập lại các proxy header tin cậy, giới hạn kích thước upload và đặt timeout phù hợp. Web, worker và migration dùng danh tính phù hợp từng nhiệm vụ. Chỉ tài khoản migration có quyền DDL. Tài sản tĩnh có tên chứa hash để cache. Nội dung phản hồi theo quyền dùng `private, no-store`. [Checklist triển khai Django](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)

Email xác minh đi qua backend allauth và SMTP có timeout. Theo dõi lỗi SMTP và cho gửi lại qua luồng xác minh có giới hạn tần suất. Việc SMTP gián đoạn không chặn các tài khoản đã xác minh dùng chức năng nghiệp vụ.

## Xuất Excel

1. POST tạo yêu cầu sau khi kiểm tra vai trò, membership và trạng thái application, engagement. Lưu `export_jobs` và đưa job vào PostgreSQL trong cùng giao dịch thông qua Django connector đồng bộ. Worker chỉ nhận ID job. Kiểm tra hành vi rollback bằng test tích hợp trên phiên bản thư viện đã khóa. [Django connector](https://github.com/procrastinate-org/procrastinate/blob/main/procrastinate/contrib/django/django_connector.py)
2. Worker kiểm tra lại quyền trước khi đọc dữ liệu. Lấy toàn bộ báo cáo thuộc đúng application và engagement tại thời điểm chạy truy vấn, gồm nháp và báo cáo đã đóng như đặc tả. Dùng truy vấn snapshot nhất quán và ghi theo từng hàng vào tệp tạm. Ghi các trường do người dùng nhập dưới dạng chuỗi Excel. Khi chạm giới hạn số hàng của một sheet, tiếp tục ở sheet khác. Khi không có báo cáo, giữ hàng tiêu đề.
3. Dùng trạng thái `queued → running → ready` hoặc `failed`, cùng thời gian tạo, số lần thử và thời điểm hết hạn. Ghi tệp vào kho riêng tư trước khi đánh dấu sẵn sàng. Thử lại lỗi tạm thời có giới hạn. Một lần thử lại dùng cùng ID job và chỉ công bố một kết quả hoàn chỉnh. Đặt mức song song riêng cho export và dọn tệp tạm khi hoàn thành hoặc thất bại.
4. UI đọc trạng thái khi đang chờ. Endpoint tải kiểm tra lại người yêu cầu, quyền xuất và trạng thái hiện tại. Hết hạn thì tạo lại báo cáo. Mốc khởi đầu đề xuất là 24 giờ lưu bản xuất.

## Mục tiêu vận hành ban đầu

Các con số sau là mục tiêu để kiểm chứng trên staging. Chúng cần được điều chỉnh theo tải thực tế và ngân sách hạ tầng.

| Chỉ số | Mục tiêu ban đầu |
|---|---|
| Tải tham chiếu | 50 người dùng hoạt động đồng thời và 100.000 báo cáo trong dữ liệu thử |
| Độ trễ | p95 dưới 500 ms cho trang chi tiết và danh sách chuẩn ở server trong tải tham chiếu. Đo xuất và truyền tệp riêng |
| Khôi phục | RPO tối đa 15 phút và RTO tối đa 4 giờ cho database và minh chứng |
| Sao lưu | PITR cho PostgreSQL, lưu bản sao riêng với thời hạn tương ứng. Kho minh chứng bật versioning hoặc backup có thể khôi phục về mốc tương thích với database |

Dùng log có cấu trúc với request ID, job ID và thời lượng. Loại nội dung báo cáo, mật khẩu, token và đường dẫn nhạy cảm khỏi log. Theo dõi tỷ lệ lỗi HTTP, p95, kết nối PostgreSQL, dung lượng, tuổi của job chờ lâu nhất, lỗi export, lỗi SMTP và lần sao lưu thành công gần nhất. Web có liveness cho tiến trình và readiness kiểm tra kết nối database. Worker có heartbeat và theo dõi tuổi job. Lỗi kho tệp hoặc SMTP có cảnh báo riêng để phần web còn lại tiếp tục phục vụ.

Diễn tập phục hồi vào môi trường cô lập. Khôi phục database và minh chứng về mốc tương thích rồi kiểm tra quyền, số bản ghi, lịch sử và mở tệp mẫu. Tạm dừng worker khi khôi phục để rà soát các job cũ trước khi chạy lại. Tệp Excel có thể tạo lại. [PITR PostgreSQL](https://www.postgresql.org/docs/17/continuous-archiving.html)

## Phát hành và mở rộng

- CI build image cố định theo commit, kiểm tra migration trên PostgreSQL thật và chạy test nghiệp vụ. Đẩy cùng image qua staging rồi production. Chạy migration một lần cho mỗi đợt phát hành.
- Với thay đổi schema lớn, thêm cấu trúc mới, triển khai code đọc được hai dạng, điền dữ liệu theo lô rồi mới bỏ cấu trúc cũ ở phiên bản sau. Đặt timeout cho DDL, đo trên bản sao có kích thước đại diện và chuẩn bị cửa sổ bảo trì nếu cần khóa dài.
- Kiểm tra tương thích giữa phiên bản web, worker và dữ liệu trong hàng đợi trước khi thay tiến trình. Nếu job đổi định dạng, giữ handler cũ đến khi hết job hoặc cho chạy hết hàng đợi trước. Hoàn tác code bằng image trước nếu schema vẫn tương thích. Với migration mất dữ liệu hoặc không tương thích, dùng quy trình phục hồi đã diễn tập.
- Khi web chậm, đo truy vấn và thêm index trước. Khi Excel chờ lâu và database còn dư, tăng worker với giới hạn số kết nối. Khi một máy web không đáp ứng yêu cầu sẵn sàng, chạy nhiều instance sau load balancer và dùng cùng session database. Chỉ tách dịch vụ hoặc thêm hệ tìm kiếm riêng sau khi số liệu cho thấy một module có nhu cầu vận hành độc lập.
