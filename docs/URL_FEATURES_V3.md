# Task 10 – Chuẩn hóa 18 đặc trưng URL dùng chung cho V3

**Quyết định** giữ nguyên pipeline V2 đang phục vụ. Bản thử nghiệm chỉ dùng
URL đã ổn định trước hai cách viết dấu / ở trang gốc và phân loại đúng tám
ca hồi quy. Tuy nhiên, trên Validation mô hình mới bỏ sót 667 URL phishing.
Không đưa vector V3 vào bundle V2.

## Phạm vi và kết quả

Dùng phân chia cố định của Task 04. Cả 141.477 dòng Train và 47.159 dòng
Validation đều chuyển đổi được. Không đánh giá Test. Hai mô hình XGBoost
đều dùng cùng 18 tên cột, cấu hình Task 08, seed 42, ngưỡng phishing 0,5.
Loại CharContinuationRate ở cả hai do thiếu công thức. Không dùng HTML,
RDAP/DNS hay cờ thiếu. Đây là đối chứng riêng, khác mô hình chính 66 cột
và thí nghiệm LightGBM của Task 09.

| Cột huấn luyện | Cột suy luận | FP / 26.970 | FN / 20.189 | FPR | Recall phishing | F1 phishing |
|---|---|---:|---:|---:|---:|---:|
| CSV V2 | CSV V2 | 8 | 126 | 0,030% | 99,38% | 99,67% |
| CSV V2 | Backend V2 | 148 | 108 | 0,549% | 99,47% | 99,37% |
| Module V3 | Module V3 | 174 | 667 | 0,645% | 96,70% | 97,89% |

Hai hàng đầu dùng cùng mô hình trên cùng bản ghi. Chỉ đổi cách trích xuất
làm tăng 140 cảnh báo nhầm và giảm 18 ca bỏ sót. Hàng cuối có huấn luyện
lại và thay nhiều công thức cùng lúc, chưa thể quy kết mức thay đổi cho
riêng www. hoặc dấu /. Nếu so với hàng thứ hai, V3 tăng 26 FP và 559 FN.

| Tám trang kỳ vọng hợp pháp ở Task 09 | Sai khi có / | Sai khi bỏ / | Số lần đổi nhãn |
|---|---:|---:|---:|
| CSV V2 → Backend V2 | 7 | 5 | 2 |
| Module V3 → Module V3 | 0 | 0 | 0 |

Cả tám cặp điểm V3 đều bằng nhau. Các ca này đã được dùng để thiết kế
quy tắc, không dùng để ước lượng hiệu quả tổng quát. Hai trang khác nhau
có thể cho cùng vector đếm, ví dụ YouTube và ChatGPT. Trên Train, số URL
hợp pháp có NoOfSubDomain bằng 0 tăng từ 0 lên 78.635 sau khi tính lại.
Đây là thay đổi cách biểu diễn, không bổ sung mẫu thực tế mới.

## Quy ước tính đặc trưng

[Module dùng chung](../backend/app/services/url_features_v3.py) chỉ tạo
vector số từ URL đầu vào. Không truy vấn mạng, không thay địa chỉ truy
cập, không sử dụng nhãn và không coi hai host là cùng một website.

1. Cắt khoảng trắng ngoài, giả định HTTP nếu thiếu scheme. Chuyển scheme
   và host về chữ thường, chuẩn hóa IDNA, bỏ dấu chấm cuối host và cổng
   mặc định. Giữ cổng khác, userinfo, đường dẫn, query, fragment và mã %XX.
2. Chỉ bỏ dấu / khi path đúng bằng /, kể cả trước query hoặc fragment.
   Giữ /a/, // và dấu / trong giá trị tham số. Giữ cả dấu ? hoặc # rỗng.
3. Dùng Public Suffix List đóng gói với tldextract 5.4.0, bỏ phần private.
   Chỉ lược một nhãn www đầu nếu thuộc phần subdomain của miền đăng ký.
   Không thêm www. Không lược www trong www.com.
4. DomainLength đếm ký tự host sau chuẩn hóa, không tính ngoặc IPv6.
   IsDomainIP kiểm tra toàn host bằng ipaddress. TLDLength đo chiều dài
   hậu tố công cộng gồm cả dấu chấm bên trong. NoOfSubDomain đếm nhãn
   trước miền đăng ký sau bước 3. Hai giá trị cuối bằng 0 với IP hoặc
   miền không xác định được hậu tố và tên đăng ký. IsHTTPS dựa vào scheme.
5. URLLength đếm ký tự toàn chuỗi đã chuẩn hóa, gồm scheme. Dùng isalpha
   và isdigit trên cùng chuỗi để đếm chữ, chữ số. Đếm riêng =, ?, &.
   NoOfOtherSpecialCharsInURL đếm ký tự còn lại. NoOfObfuscatedChar bằng
   3 lần số token %XX hợp lệ, HasObfuscation bằng 1 khi số này dương.
   Mỗi tỷ lệ chia số ký tự tương ứng cho URLLength, không làm tròn trước
   khi huấn luyện. Giữ nguyên cách viết tên cột của PhiUSIIL.

## Tái lập

Từ gốc repo, cài phụ thuộc trong requirements.txt rồi chạy

```bash
OMP_NUM_THREADS=4 OPENBLAS_NUM_THREADS=1 python analysis/url_v3.py
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
```

Thêm `--export /tmp/url_v3` để xuất train.csv.gz và validation.csv.gz
chứa row_index gốc, 18 cột và label. Thêm `--output /tmp/report_v3` để
ghi báo cáo ở thư mục khác. Script kiểm tra mã băm dataset và manifest,
giữ chỉ số dòng khi loại URL lỗi và so sánh cùng tập dòng hợp lệ.

- [Độ phủ và phân bố](../results/url_v3/coverage.csv) và [dòng lỗi](../results/url_v3/rejected.csv)
- [Chỉ số Validation](../results/url_v3/validation.csv)
- [Điểm theo từng cách nhập URL](../results/url_v3/cases.csv)

Trước khi tích hợp, cần tách tác động của từng quy tắc, phân tích các ca
bỏ sót và đánh giá trên dữ liệu mới có cả hai lớp, tách theo miền đăng ký.
