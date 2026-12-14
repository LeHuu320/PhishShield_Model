# Sử dụng PhishShield AI

1. [Khởi động Backend và Frontend](../README.md). Mở ứng dụng trong trình duyệt.
2. Nhập địa chỉ HTTP(S). Dùng https://example.org/ để thử V3. Không nhập
   liên kết riêng tư, mã đặt lại mật khẩu, thông tin cá nhân hoặc mã phiên.
3. **Phân tích đa nguồn** mặc định bật. Khi gửi, máy chạy Backend truy vấn
   DNS, RDAP và có thể tải trang HTTPS. Chỉ kiểm tra địa chỉ công khai được
   phép. Bỏ chọn nếu muốn chỉ đọc URL mà không liên hệ website.
4. Nếu muốn lưu tên miền và kết quả, đánh dấu ô lịch sử. Nhấn **Kiểm tra**.
   Xem tên mô hình và mục **Dữ liệu dùng để tính điểm**. Ví dụ 4/7 chỉ ra
   4 giá trị thực đo, 3 giá trị điền từ trung vị. Không dùng là cả nhóm
   không nằm trong mô hình được chọn. Khi chỉ thấy 39 cột, kiểm tra tùy chọn
   và trạng thái phản hồi HTML, DNS, RDAP. Trang đăng nhập, nội dung dựng
   bằng JavaScript, lỗi chứng thư và chặn kết nối có thể làm thiếu dữ liệu.
5. Điểm đã hiệu chỉnh và ngưỡng thay đổi theo mô hình. Từ mốc cảnh báo
   trở lên là alert. Dưới mốc này, review là cần xác minh, below là chưa
   phát hiện dấu hiệu. Hai mốc có thể trùng nhau. Nếu thiếu mô hình,
   unavailable không có điểm. Không coi điểm thấp là bảo đảm an toàn.
   Xem [bảng ngưỡng và giới hạn](V32.md).
6. Mở **Vì sao có kết quả này?** để xem tám đóng góp. Với V3 giá trị âm
   hướng dự đoán về phishing, dương hướng về hợp pháp. Đây là đóng góp trên
   thang log-odds trước hiệu chỉnh, không cộng như phần trăm.
7. Mở **Lịch sử** bằng cùng trình duyệt để xem hoặc xóa tất cả lượt đã lưu.
   Dữ liệu của trình duyệt khác không hiển thị. Không lưu đường dẫn hay
   tham số. Nếu muốn xóa ngay, dùng Xóa tất cả trước khi xóa cookie.
8. Người quản trị mở **Quản trị**, nhập mã do người vận hành cấu hình, chọn
   **Xem báo cáo**. Số liệu chỉ tính lượt V3.1 và V3.2 còn được lưu, nhóm theo ngày UTC.
   Nhấn **Đóng báo cáo** khi rời máy. Số cảnh báo không phải số vụ xác minh.

Nếu không kết nối được, kiểm tra cả hai dịch vụ và cổng. HTTP 422 yêu cầu
kiểm tra lại dữ liệu. HTTP 503 có thể do hệ thống bận hoặc dashboard chưa
bật. HTTP 504 cho biết quá thời gian chờ. Không xem lỗi là kết quả hợp pháp.
