# Sử dụng PhishShield AI

1. [Khởi động Backend và Frontend](../README.md). Mở ứng dụng trong trình duyệt.
2. Nhập địa chỉ HTTP(S). Dùng https://example.org/ để thử V3. Không nhập
   liên kết riêng tư, mã đặt lại mật khẩu, thông tin cá nhân hoặc mã phiên.
3. Chọn V2 nếu muốn phân tích thêm dữ liệu trang và mạng. V2 có thể kết nối
   đến website. Chọn V3 để chỉ đọc địa chỉ. V3 thử nghiệm có tỷ lệ cảnh báo
   nhầm cao trên tập ngoài, đặc biệt với đường dẫn con.
4. Nếu muốn lưu, đánh dấu ô lưu tên miền và kết quả. Nhấn **Kiểm tra**.
   Khi đổi địa chỉ hoặc phiên bản, kết quả trước đó được xóa khỏi màn hình.
5. Đọc điểm và ngưỡng của chính mô hình đã chọn. Khi điểm đạt hoặc vượt
   ngưỡng, hệ thống cảnh báo. Điểm dưới ngưỡng không chứng minh an toàn.
   Nếu chưa đủ dữ liệu, kiểm tra lại qua kênh chính thức của tổ chức.
6. Mở **Vì sao có kết quả này?** để xem tám đóng góp. Với V3 giá trị âm
   hướng dự đoán về phishing, dương hướng về hợp pháp. Đây là đóng góp trên
   thang log-odds trước hiệu chỉnh, không cộng như phần trăm.
7. Mở **Lịch sử** bằng cùng trình duyệt để xem hoặc xóa tất cả lượt đã lưu.
   Dữ liệu của trình duyệt khác không hiển thị. Không lưu đường dẫn hay
   tham số. Nếu muốn xóa ngay, dùng Xóa tất cả trước khi xóa cookie.
8. Người quản trị mở **Quản trị**, nhập mã do người vận hành cấu hình, chọn
   **Xem báo cáo**. Số liệu chỉ tính lượt còn được lưu, nhóm theo ngày UTC.
   Nhấn **Đóng báo cáo** khi rời máy. Số cảnh báo không phải số vụ xác minh.

Nếu không kết nối được, kiểm tra cả hai dịch vụ và cổng. HTTP 422 yêu cầu
kiểm tra lại dữ liệu. HTTP 503 có thể do hệ thống bận hoặc dashboard chưa
bật. HTTP 504 cho biết quá thời gian chờ. Không xem lỗi là kết quả hợp pháp.
