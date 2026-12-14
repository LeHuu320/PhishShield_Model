# Sử dụng PhishShield AI V3.2

Sau khi [cài đặt và khởi động](../README.md), mở [PhishShield AI](http://127.0.0.1:8310). Nhập một liên kết công khai và nhấn **Kiểm tra**. Hệ thống sẽ liên hệ website HTTPS, tra cứu DNS và thông tin đăng ký tên miền. Không nhập liên kết đăng nhập cá nhân, đặt lại mật khẩu hoặc liên kết chứa thông tin riêng tư.

## Đọc kết quả

| Kết luận | Ý nghĩa và hành động |
|---|---|
| Có dấu hiệu giả mạo | Điểm đạt ngưỡng cảnh báo. Tránh nhập mật khẩu, mã xác thực hoặc thông tin thanh toán. |
| Cần xác minh thêm | Điểm nằm trong khoảng cần xem xét của cấu hình mạng. Hãy đối chiếu địa chỉ qua kênh chính thức. |
| Chưa phát hiện dấu hiệu giả mạo | Điểm dưới ngưỡng cần xem xét. Vẫn cần kiểm tra tên miền trước khi cung cấp thông tin cá nhân. |
| Chưa đủ dữ liệu để chấm điểm | Hệ thống chỉ có địa chỉ web. Kiểm tra kết nối rồi thử lại. Kết quả này không tương đương với điểm 0%. |

Dòng **Nguồn đã dùng** liệt kê nguồn có dữ liệu quan sát tham gia dự đoán. Trang yêu cầu đăng nhập, dùng JavaScript để dựng nội dung hoặc chặn kết nối có thể thiếu dữ liệu. [Ngưỡng cảnh báo](V32.md) phụ thuộc vào cấu hình.

Mở **Vì sao có kết quả này?** để xem những yếu tố ảnh hưởng đến điểm. Ví dụ, nếu “Trang có ô nhập mật khẩu” nằm trong nhóm **Làm tăng điểm rủi ro**, đặc điểm này đã góp phần tăng điểm trong lần kiểm tra đó. Trang hợp pháp cũng có thể có ô nhập mật khẩu. Không cộng các yếu tố này thành phần trăm.

## Quản lý lịch sử

Ứng dụng tự lưu tên miền, thời gian, cấu hình và kết quả khi kiểm tra trên giao diện. Mở **Lịch sử** trên cùng trình duyệt để xem tối đa 100 lượt gần nhất trong 30 ngày qua. Để xóa ngay, chọn **Xóa tất cả** và xác nhận trước khi xóa cookie.

## Khắc phục sự cố

- Nếu giao diện chưa cập nhật, dừng dịch vụ bằng **Ctrl+C** rồi chạy lại `py -3.14 run_v3.py --setup` trong thư mục đã cập nhật.
- Nếu không nhận được điểm, chạy `py -3.14 run_v3.py --check` để kiểm tra cài đặt. Khi dịch vụ đang chạy, dùng `py -3.14 diagnose_v3.py` trong Terminal thứ hai để kiểm tra khả năng thu thập dữ liệu trực tiếp.
- Nếu lịch sử trống, kiểm tra trình duyệt có cho phép cookie và ứng dụng có quyền ghi cơ sở dữ liệu hay không.
