# Vulntrack

Hệ thống nội bộ quản lý lỗ hổng theo application: tạo báo cáo, lưu minh chứng, phân công sửa lỗi, retest và xuất Excel theo engagement.

# Mô tả các trang

### 1. Trang chủ

Hiển thị những lỗ hổng liên quan đến dự án bạn đang tham gia.

### 2. Applications

Trang quản lý những ứng dụng/dự án có trên hệ thống. Lead có thể chỉnh sửa thông tin của App. Có thể thêm thành viên cho dự án để người đó chủ động theo dõi thông tin lỗ hổng của dự án.

### 3. Engagements

Đợt pentest của dự án. Lead có thể tạo hoặc sửa 1 dự án pentest.

### 4. Vulnerabilities

Trang tổng hợp lỗ hổng, lọc theo các tiêu chí. Mỗi lỗ hổng sẽ có trang chi tiết lỗ hổng với thông tin: Mô tả, nguyên nhân, minh chứng, khuyến nghị, trạng thái, deadline, liên hệ.

Lỗ hổng được đánh ID và được phân loại theo nhãn.

Mức độ nghiêm trọng được đánh giá theo nhiều tiêu chí: độ phức tạp tái hiện, phương thức thực thi, quyền cần thiết, tác động đến hệ thống/người dùng,... Với các cấp độ từ cao xuống thấp là Critical - High - Medium - Low - Info. Chỉ lỗ hổng Info mới có thể không fix mà không cần confirm với lead hoặc pentester. Tất cả lỗ hổng còn lại đều cần phải xem xét tính khả thi và fix để nâng cao bảo mật thông tin cho hệ thống.

### 5. Tìm kiếm

Có thể tìm kiếm dự án/ứng dụng, đợt kiểm thử, lỗ hổng.

### 6. Đăng nhập/Đăng ký

Nếu được cấp tài khoản, sử dụng tài khoản được cấp.

Người dùng tạo tài khoản sau đó cần liên hệ phòng HT&HT xác nhận để active tài khoản.

# Vòng đời lỗ hổng

Draft -> New -> In progress -> In review -> Fixed/Won't fix

Trong đó:

* Draft: Trạng thái chưa hoàn thiện của báo cáo lỗ hổng, có thể là bản note của pentester hoặc cần chờ xác minh.
* New: Lỗ hổng đã được Pentester hoàn thiện báo cáo.
* In Progress: Dev team đang fix.
* In Review: Dev team cần chuyển lỗ hổng trạng thái này nhằm thông báo lỗ hổng đã fix xong, đợi retest.
* Fixed: Lỗ hổng đã được fix, cần đính kèm phương án.
* Won't fix: Lỗ hổng sẽ không fix, cần đưa ra lí do.
