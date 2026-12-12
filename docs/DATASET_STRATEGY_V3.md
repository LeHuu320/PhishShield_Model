# Task 14 – Chiến lược dữ liệu cho ba cấu hình

| Cấu hình | Cột | Có thể tính lại từ PhiUSIIL | Điều kiện |
|---|---:|---:|---|
| url | 18 | 18 | URL gốc và nhãn lịch sử |
| network | 32 | 18 | Thêm 14 cột từ phản hồi RDAP/DNS cùng lượt |
| main | 56 | 18 | Thêm 24 cột từ HTML gốc cùng lượt |

235.795 dòng nguồn có 235.370 URL nguyên văn khác nhau. Chỉ tái sử dụng
URL và nhãn lịch sử để huấn luyện mô hình nghiên cứu url. Không truy cập
lại URL cũ. Không ghép HTML mới vào nhãn cũ, dùng cột xấp xỉ của V2 hay
điền toàn bộ nhóm thiếu để huấn luyện network và main.

## Quy tắc trước khi mở tập kiểm tra

1. Kiểm tra SHA-256 nguồn và manifest V2. Loại toàn bộ URL có nhãn xung
   đột, giữ chỉ số nhỏ nhất mỗi URL nguyên văn còn lại. Không suy nhãn
   của URL từ tên miền. Không bỏ www hoặc đường dẫn khi loại trùng.
2. Dùng PSL công khai ngoại tuyến Task 12, giữ cả miền đăng ký trong
   một tập. Ưu tiên miền từng dùng huấn luyện V2 vào Train. Miền từng
   thuộc Validation V2 không được vào Test. Giữ riêng tập hiệu chỉnh
   xác suất, tập chọn tham số và tập chọn ngưỡng. Không chọn theo Test.
3. So sánh RF, XGBoost, LightGBM trên cùng mẫu. Ưu tiên F1 phishing
   ở ngưỡng 0,5 trên tập chọn tham số. Hiệu chỉnh sigmoid trên tập riêng.
   Chọn ngưỡng tối đa F1 phishing với FPR ≤ 1% theo quy ước Task 08.
   Kiểm tra Accuracy và F1 phishing ≥ 95% theo đề cương. Báo cáo riêng
   tám ca hồi quy vì đã dùng chúng để thiết kế đặc trưng.
4. Dữ liệu mới cần mã quan sát, URL, thời điểm UTC, nguồn và bằng chứng
   xác nhận nhãn tại thời điểm đó, phản hồi theo Task 13. Dùng hồ sơ
   tổ chức đã xác minh cho trang hợp pháp và hồ sơ sự cố được xác nhận
   cho phishing. Bao gồm trang Việt Nam, trang không www, đường dẫn sâu,
   nội dung động và trường hợp thiếu dữ liệu ở cả hai lớp. Cách ly
   mẫu tranh chấp. Không dùng mức độ phổ biến làm nhãn duy nhất.
5. Với dữ liệu mới, giữ riêng đợt thu sau cùng và miền chưa thấy cho
   đánh giá ngoài. Báo cáo cả tỷ lệ có thể kết luận theo từng nhóm.
   Không dùng trạng thái thu thập làm nhãn. Chỉ triển khai sau khi
   kiểm tra trên dữ liệu độc lập có hai lớp và đo thời gian thực tế.

Điểm trên Test lịch sử vẫn chịu thiên lệch thu thập PhiUSIIL. Nhãn không
xác nhận trạng thái hiện tại của website. Mọi gói trong nhánh là thử nghiệm.
