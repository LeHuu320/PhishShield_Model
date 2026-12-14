# Sử dụng PhishShield AI V3.3

Sau khi [cài đặt và khởi động](../README.md), mở [PhishShield AI](http://127.0.0.1:8310). Nhập một liên kết công khai và nhấn **Kiểm tra**. Hệ thống sẽ liên hệ website HTTPS, tra cứu DNS và thông tin đăng ký tên miền. Không nhập liên kết đăng nhập cá nhân, đặt lại mật khẩu hoặc liên kết chứa thông tin riêng tư.

## Đọc kết quả

| Kết luận | Ý nghĩa và hành động |
|---|---|
| Có dấu hiệu giả mạo | Điểm đạt ngưỡng cảnh báo. Tránh nhập mật khẩu, mã xác thực hoặc thông tin thanh toán. |
| Cần xác minh thêm | Điểm nằm trong khoảng cần xem xét của cấu hình Page khi thiếu dữ liệu mạng. Hãy đối chiếu địa chỉ qua kênh chính thức. |
| Chưa phát hiện dấu hiệu giả mạo | Điểm dưới ngưỡng cần xem xét. Vẫn cần kiểm tra tên miền trước khi cung cấp thông tin cá nhân. |
| Chưa thể kiểm tra đường dẫn | Xem lý do bên dưới thông báo. Kiểm tra địa chỉ HTTPS và kết nối mạng, rồi chọn **Thử lại**. Nếu máy chủ từ chối truy cập (HTTP 403), trang vẫn có thể mở trong trình duyệt cá nhân. Chưa có điểm nghĩa là chưa thể kết luận về mức độ rủi ro. |

Dòng **Nguồn đã dùng** liệt kê nguồn có dữ liệu quan sát tham gia dự đoán. Dòng **nội dung sau khi trang tải thêm** cho biết hệ thống đã dựng và sử dụng DOM mới. Nếu bạn thấy thông báo chỉ đọc được nội dung ban đầu, trang có thể cần đăng nhập hoặc tải thêm dữ liệu mà hệ thống không lấy được. [Ngưỡng cảnh báo](../backend/models/v3/registry.json) phụ thuộc vào cấu hình.

Mục **Vì sao có kết quả này?** hiển thị tối đa hai dấu hiệu nổi bật kèm lời giải thích. Nếu có cả hai hướng tác động, bạn sẽ thấy một dấu hiệu mỗi hướng. Chọn **Xem thêm** để đọc các dấu hiệu còn lại nếu có.

- **Tăng điểm** nghĩa là dấu hiệu này khiến PhishShield đánh giá rủi ro cao hơn trong lần kiểm tra này.
- **Giảm điểm** nghĩa là dấu hiệu này kéo điểm rủi ro xuống. Trang vẫn có thể bị cảnh báo nếu các dấu hiệu khác ảnh hưởng mạnh hơn.

Ví dụ, nếu ô nhập mật khẩu làm tăng điểm, hãy kiểm tra tên miền trước khi đăng nhập. Trang thật cũng có thể yêu cầu mật khẩu. Một dấu hiệu riêng lẻ không đủ để xác nhận trang giả mạo. Phần giải thích chỉ sử dụng những gì PhishShield quan sát được.

## Quản lý lịch sử

Ứng dụng tự lưu phiên bản, tên miền, thời gian, cấu hình và kết quả khi kiểm tra trên giao diện. Mở **Lịch sử** trên cùng trình duyệt để xem tối đa 100 lượt gần nhất trong 30 ngày qua. Để xóa ngay, chọn **Xóa tất cả** và xác nhận trước khi xóa cookie.

## Khắc phục sự cố

- Nếu giao diện chưa cập nhật, dừng dịch vụ bằng **Ctrl+C** rồi chạy lại `py -3.14 run_v3.py --setup` trong thư mục đã cập nhật.
- Nếu không nhận được điểm, chạy `py -3.14 run_v3.py --check` để kiểm tra cài đặt. Khi dịch vụ đang chạy, dùng `py -3.14 diagnose_v3.py` trong Terminal thứ hai để kiểm tra khả năng thu thập dữ liệu trực tiếp.
- Nếu lịch sử trống, kiểm tra trình duyệt có cho phép cookie và ứng dụng có quyền ghi cơ sở dữ liệu hay không.
