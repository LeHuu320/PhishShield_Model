# Task 09 – Phân tích cảnh báo nhầm trên website thực tế

Khi phát lại HTML tĩnh, XGBoost V2 cảnh báo nhầm 6/8 trang, gồm cả bốn
trang được báo lỗi. Bỏ riêng `NoOfExternalRef` vẫn sai cả bốn trang đó.
Chưa có cơ sở thay mô hình hoặc đổi ngưỡng Backend.

## Thiết kế phép thử ngày 12/12/2026

Tám [ca hồi quy](../tests/regression/legitimate_websites.csv) có nhãn kỳ
vọng 1 (hợp pháp). Bốn ca đầu được chọn vì đã có phản ánh về lỗi.
Đây là mẫu nhỏ có chủ đích, không dùng để ước lượng FPR ngoài thực tế,
đo tỷ lệ bỏ sót phishing hay chọn ngưỡng. Không dùng Test V2 để tinh chỉnh.

- **backend** chạy trực tiếp bộ trích xuất trong môi trường nghiên cứu.
  Cả 8 lượt đều dừng ở bước kiểm tra host trước HTTP (ValueError, mã 0
  quy ước). DNS thành công 0/8, RDAP 5/8. D thiếu 30–33/66 giá trị,
  gồm cả 28 cột HTML. D báo nhầm ChatGPT và GitHub. Không ca nào được
  yêu cầu xem xét thủ công, dù mô hình phải dùng trung vị cho toàn bộ HTML.
  Hai lỗi ở đây không chứng minh hệ thống chạy tốt hơn khi thiếu HTML.
- **snapshot** giữ nguyên 19 cột URL và 19 cột RDAP/DNS. Thay 28 giá trị
  HTML thiếu bằng kết quả của cùng bộ trích xuất khi phát lại bản HTML
  công khai thu riêng. Giả định HTTP 200 và không chuyển hướng, không chạy
  JavaScript hay đăng nhập, chỉ xét robots trong HTML. Lưu thời gian UTC,
  SHA-256, kích thước và vector số, không kèm HTML hay cookie.
- **snapshot_no_slash** chỉ tính lại nhóm URL sau khi bỏ dấu / cuối địa chỉ
  gốc. Giữ nguyên HTML và mạng để cô lập tác động của cách viết URL.

D dùng đúng mô hình đã lưu của Backend, đối chiếu nhãn và điểm với
`predict_website` trên 24 đầu vào, không gọi API triển khai. Năm cấu hình
còn lại được huấn luyện lại theo [Task 08](ABLATION_STUDY.md), khớp số
FP/FN Validation tại ngưỡng đã chọn. Khác biệt giữa D và E còn bao gồm
ngưỡng và lần huấn luyện. Không thể quy hết chênh lệch cho một cột.

## Số cảnh báo nhầm trong tám ca

| Mô hình | Ngưỡng | Backend thiếu HTML | HTML tĩnh | HTML tĩnh, bỏ / |
|---|---:|---:|---:|---:|
| D · XGBoost V2, 66 cột | 0,395 | 2 | 6 | 5 |
| G · LightGBM, 62 cột, không cờ thiếu | 0,390 | 2 | 6 | 5 |
| E · XGBoost bỏ NoOfExternalRef | 0,545 | 2 | 5 | 5 |
| H · LightGBM bỏ 6 cột kích thước HTML | 0,615 | 8 | 4 | 3 |
| C · LightGBM URL và RDAP/DNS | 0,415 | 8 | 8 | 5 |
| A · LightGBM chỉ URL | 0,430 | 8 | 8 | 5 |

![Nhãn theo trang và cách nhập URL](../results/regression/regression.png)

## Vì sao D gắn cờ khi phát lại HTML?

Điểm phishing là đầu ra mô hình, chưa kiểm chứng hiệu chuẩn trên website
thực tế. SHAP âm kéo dự đoán về phishing, tính trên log-odds của lớp hợp pháp.
Đây là đóng góp cục bộ, không chứng minh quan hệ nhân quả.

| Trang | Điểm phishing | Đặc trưng kéo mạnh về phishing và SHAP |
|---|---:|---|
| YouTube | 98,43% | LineOfCode = 23 (−5,42), LargestLineLength = 842299 (−2,74) |
| ChatGPT | 99,99% | NoOfSubDomain = 0 (−3,32), LargestLineLength = 799823 (−3,16) |
| Dân trí | 88,93% | LineOfCode = 41 (−5,73), LargestLineLength = 406066 (−2,40) |
| Đăng ký môn học TDMU | 99,99% | NoOfExternalRef = 0 (−2,18), NoOfSelfRef = 0 (−1,96) |

Phân vị 99 của LargestLineLength trên Train hợp pháp chỉ khoảng 56.352.
YouTube, ChatGPT, Dân trí và GitHub đều vượt mức này. HTML được nén
thành ít dòng dài có thể khác xa dữ liệu huấn luyện.

[Thống kê Train V2](../results/regression/train_profile.csv) cho thấy cả
80.910 URL hợp pháp đều có tiền tố www. và không URL nào kết thúc bằng /.
Trong 60.567 URL phishing, 25.130 có www. và 22.018 kết thúc bằng /.
Với Google, chỉ bỏ / làm điểm D giảm từ 52,08% xuống 2,17%, đổi nhãn
ở ngưỡng 39,5%. Đây là dấu hiệu mô hình học cách định dạng của bộ dữ liệu.

## Đề xuất cho Task 10

Đối chiếu quy tắc chuẩn hóa URL gốc giữa huấn luyện và Backend. Giữ
nguyên đường dẫn có ý nghĩa, không tự thêm www. Bổ sung mẫu hợp pháp
không có www., trang ít liên kết và HTML nén. Kiểm tra riêng tình huống
thiếu HTML/DNS để cân nhắc trả kết quả chưa đủ dữ liệu. Đánh giá lại cả
FP và FN trên tập độc lập có hai lớp trước khi thay mô hình.

## Tái lập từ thư mục gốc

Dùng môi trường của [Task 08](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/ablation/metadata.json). Chỉ nạp
joblib từ nguồn tin cậy. Các bundle trong results/regression/models chỉ phục
vụ nghiên cứu. Lệnh đầu ghi lại kết quả từ vector cố định, không cần mạng.

```bash
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python backend/scripts/evaluate_regression_cases.py
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
```

Để thử lại riêng, sao chép results/regression sang thư mục khác rồi truyền
`--output` trỏ tới bản sao. Thêm `--build` để huấn luyện lại năm ứng viên,
`--capture` để thu lại vector Backend hoặc `--snapshots THU_MUC` để đọc
TC001.html và TC001.json (các khóa url, utc, encoding) đến TC008.
Khi đổi dữ liệu mạng cần phát lại HTML cùng lượt để hai kịch bản dùng
chung RDAP/DNS. Không thể dựng lại HTML gốc từ vector đã lưu.

- [Mô hình và mã băm](../results/regression/models.csv)
- [Vector Backend](../results/regression/backend_vectors.csv) và [vector phát lại](../results/regression/snapshot_vectors.csv)
- [144 dự đoán](../results/regression/predictions.csv) với backup và review chỉ có ở D
- [Tám đóng góp SHAP lớn nhất theo trị tuyệt đối mỗi dự đoán](../results/regression/shap_top8.csv).
  Cột imputed đánh dấu đầu vào được điền. Script kiểm tra tổng SHAP đầy đủ
  cộng hệ số nền trước khi chỉ lưu tám dòng.
