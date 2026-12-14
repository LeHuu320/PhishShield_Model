# Task 08 — Thử loại đặc trưng trên PhiUSIIL mở rộng

## Kết quả chính

**Chưa chọn cấu hình thay V2.** Bỏ NoOfExternalRef làm đổi loại lỗi trên
Validation. Cần kiểm tra lại với đặc trưng do Backend tạo trước khi cân nhắc
triển khai. Đây là phân tích một lần chia và một seed. Tập Validation dùng
chọn ngưỡng nên kết quả selected có thể lạc quan. Task 04 còn phát hiện miền
đăng ký trùng giữa Train và Validation. Không suy ra FPR thực tế từ bảng này.

![Số lỗi theo cấu hình](../results/ablation/ablation_summary.png)

### Phân biệt tác động của ngưỡng và việc bỏ cột

Với XGBoost, mỗi ô ghi FP / FN. Hai dòng đầu giữ ngưỡng như nhau cho D và E.
Dòng cuối tối ưu lại trên Validation, làm thay đổi cả mô hình lẫn ngưỡng.

| Ngưỡng | D đầy đủ | E bỏ NoOfExternalRef |
|---|---:|---:|
| 0,395 từ Task 06 | 1 / 1 | 2 / 2 |
| 0,5 | 1 / 2 | 0 / 2 |
| Chọn riêng (D 0,225 và E 0,545) | 2 / 0 | 0 / 2 |

Ở ngưỡng 0,395, bỏ cột làm tăng cả hai loại lỗi. Ở 0,5, bỏ cột giảm một
cảnh báo nhầm. Vì vậy không thể nói bỏ cột luôn giảm cảnh báo nhầm. Trên
LightGBM, D và E ở ngưỡng riêng cũng có hai lỗi mỗi bên, nhưng FP / FN đổi
từ 1 / 1 thành 0 / 2. Random Forest tăng từ 5 lên 6 lỗi.

### Khi bỏ tín hiệu khác

Tổng lỗi ở ngưỡng riêng, theo thứ tự XGBoost / LightGBM / Random Forest,
lần lượt là 2 / 2 / 5 ở D, 14 / 11 / 26 ở H và 20 / 17 / 36 ở I.
Bỏ riêng LineOfCode (J) có 3 / 3 / 5 lỗi. Mức thay đổi sau huấn luyện lại
khác phép hoán vị Task 06 vì cây có thể học lại từ các cột còn lại.

Khi không có HTML, thêm RDAP/DNS (A sang C) làm số bỏ sót của XGBoost giảm
từ 124 xuống 105 nhưng FP tăng từ 9 lên 17. Với LightGBM, FN giảm từ 117
xuống 103 và FP tăng từ 7 lên 11. Với Random Forest, số lỗi tăng từ 143
lên 160. Cần đánh giá A và C trên cùng nhóm trang thực sự thiếu HTML.

### Cờ thiếu và các mẫu Task 07

Ở ngưỡng chọn riêng, tắt cờ thiếu giảm số lỗi ở 10/36 cặp, giữ nguyên ở 19
và tăng ở 7. G với LightGBM tắt cờ có ít lỗi nhất trong 81 lượt, với 0 FP
và 1 FN tại 0,39. Ở 0,5 hay 0,555, cùng mô hình có 0 FP và 2 FN.
So sánh ngưỡng riêng trên nhiều cấu hình dễ chọn trúng biến động ngẫu nhiên.
Giữ G làm ứng viên kiểm tra tiếp trên dữ liệu độc lập, chưa chọn ngưỡng triển khai.

Với cờ thiếu bật và ngưỡng riêng, cả ba mô hình ở D và G vẫn cảnh báo nhầm
bản ghi 203597. E sửa được dòng này với hai mô hình boosting, H sửa được với
cả ba nhưng tổng lỗi tăng. Nên giữ D/E/G/H để đối chiếu trên HTML thu thập
thực tế ở Task 09. Cần huấn luyện lại ứng viên khi đó vì không lưu 81 bundle.

## Phạm vi

Huấn luyện lại từ đầu trên 141.477 dòng Train, chấm 47.159 dòng Validation
(20.189 phishing và 26.970 hợp pháp). Không chấm Test. Kiểm tra SHA-256 CSV
và manifest V2 theo Task 04. Dùng các giá trị **đã lưu** trong CSV V2 cho cả
62 ứng viên, chưa áp dụng công thức mới và chưa chạy Backend trên website.
Mọi cấu hình dùng cùng seed 42. Đổi số cột cũng thay đổi mẫu cột ngẫu nhiên
của cây, nên chênh lệch nhỏ giữa hai lượt chưa đủ kết luận tác động ổn định.

| Mã | Cấu hình | Số cột gốc |
|---|---|---:|
| A | URL | 19 |
| B | URL + HTML | 47 |
| C | URL + RDAP/DNS | 38 |
| D | Đầy đủ, đối chứng huấn luyện lại | 66 |
| E | D bỏ NoOfExternalRef | 65 |
| F | D bỏ ba loại liên kết | 63 |
| G | D bỏ bốn ứng viên loại của Task 05 | 62 |
| H | D bỏ sáu cột quy mô HTML | 60 |
| I | D bỏ IsHTTPS | 65 |
| J | D bỏ LineOfCode | 65 |
| K | D bỏ RDAPSuccess và DNSSuccess | 64 |
| L | G bỏ NoOfExternalRef | 61 |
| M | G bỏ ba loại liên kết | 59 |
| N | G bỏ sáu cột quy mô HTML | 56 |
| O | B bỏ NoOfExternalRef | 46 |

[Danh sách tên cột](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/ablation/feature_sets.json) theo thứ tự V2.
Thực hiện 45 lượt cho 15 cấu hình × 3 mô hình và thêm 36 lượt tắt cờ thiếu
cho 12 cấu hình chứa RDAP/DNS. Chỉ fit bộ điền trung vị trên Train. A, B và O
không sinh thêm cột. Tắt cờ thiếu vẫn điền trung vị, không loại bỏ thông tin
gián tiếp về tình trạng thiếu trong số đếm và các giá trị mặc định.

## Quy tắc báo cáo

- [Bảng chỉ số](../results/ablation/model_comparison.csv) có ba dòng mỗi lượt.
  fixed dùng 0,5. v2 dùng ngưỡng D từ Task 06 (XGBoost 0,395, LightGBM 0,555,
  Random Forest 0,515). selected chọn riêng từ 201 ngưỡng cách nhau 0,005,
  ưu tiên F1 macro cao nhất với FPR ≤ 1%, sau đó recall phishing và ngưỡng
  cao hơn khi hòa. Average precision tính trên cùng điểm dự đoán không đổi
  theo ngưỡng. Điểm lớp 0 từ ngưỡng trở lên là phishing.
- [Bảng cặp](../results/ablation/paired_changes.csv) so cùng bản ghi, delta
  bằng cấu hình sau trừ đối chứng. corrected đếm số lỗi cũ được sửa,
  introduced đếm số lỗi mới. Hai mã giống nhau là phép thử tắt cờ thiếu.
  Khi đối chứng A hoặc B không có cột thiếu thì dùng bản gốc cho cả hai.
- [Sáu mẫu Task 07](../results/ablation/task07_cases.csv) chỉ để kiểm tra
  hồi quy ở ngưỡng selected. Chúng thuộc Validation, không phải đánh giá độc lập.
- [Đối chiếu D](../results/ablation/baseline_check.csv) so số bản ghi từ 1
  sau tiêu đề. Ở ngưỡng V2, XGBoost mới sửa FP 33049 nhưng bỏ sót 95626.
  Cả bản lưu lẫn bản mới đều sai 203597. Đã kiểm tra cùng tham số, thứ tự
  cột và trung vị, chưa xác định được nguyên nhân sai khác. LightGBM và RF
  khớp các bản ghi lỗi cũ. Chỉ so giữa các bản huấn luyện lại trong Task 08.

## Tái lập

Từ gốc repo, dùng môi trường [ghi trong metadata](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/ablation/metadata.json).
Chạy `OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=9 python analysis/ablation_study.py`
hoặc notebook cùng tên, sau đó `python -m unittest discover -s tests`.
Không thay model bundle. Giữ kết quả đánh giá, xóa xác suất tạm khi hoàn tất.
