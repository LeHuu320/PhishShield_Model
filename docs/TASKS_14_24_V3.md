# PhishShield V3 – Dữ liệu, huấn luyện và Backend thử nghiệm

> Để chạy lại các lệnh của phiên bản cũ với đầy đủ tệp đối chứng, hãy sử dụng [bản lưu nghiên cứu](../README.md#dữ-liệu-nghiên-cứu-và-kết-quả-lưu-trữ).

**Chỉ gói URL 18 cột có mô hình đã huấn luyện.** Hai cấu hình network 32
cột và main 56 cột thiếu quan sát HTML hoặc mạng cùng thời điểm với nhãn.
Chưa huấn luyện, hiệu chỉnh hoặc đóng gói hai cấu hình đó. Đã kiểm thử
logic chọn cấu hình bằng mô hình giả lập. API V2 vẫn dùng mô hình cũ.

## Task 14–16 · Dữ liệu và giới hạn

[Chiến lược](DATASET_STRATEGY_V3.md) · [Metadata](../results/v3/dataset.json) ·
[Vector URL](../results/v3/url.csv.gz) · [Chỉ số chia tập](../results/v3/splits.csv.gz)

Đã loại 425 dòng lặp URL nguyên văn, không có URL nguyên văn xung đột nhãn.
Còn 235.370 dòng thuộc 175.509 miền đăng ký, dùng nhãn lịch sử của PhiUSIIL.
Chỉ số dòng bắt đầu từ 0 trong CSV gốc. domain_id là số nhóm, không đưa vào
mô hình. Giữ toàn bộ miền cùng một tập, ưu tiên Train V2 rồi Validation V2
rồi Test V2. Chia miền Validation còn lại theo SHA-256 của tên miền với
tiền tố cố định v3/ vào ba nhóm theo tỷ lệ mục tiêu 40/30/30.

| Mục đích | Phishing | Hợp pháp | Miền |
|---|---:|---:|---:|
| Huấn luyện | 81.460 | 82.194 | 106.427 |
| So sánh cấu hình | 3.967 | 10.570 | 13.928 |
| Hiệu chỉnh | 3.053 | 7.923 | 10.476 |
| Chọn ngưỡng | 2.871 | 7.845 | 10.286 |
| Test lịch sử | 9.169 | 26.318 | 34.392 |

[Kiểm tra lại](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/verification.json) bằng hostname gốc xác nhận
không trùng miền giữa các tập. Tuy nhiên 33.158/35.487 dòng Test (93,44%)
trùng vector 18 cột với ít nhất một dòng Train. Đặc trưng đếm có thể
giống hệt nhau trên các miền khác nhau. Nhóm trùng có 518 lỗi, nhóm
còn lại có 24 lỗi. Không thể suy ra trùng nhãn hoặc trùng website chỉ
từ vector. Không so trực tiếp với tỷ lệ lỗi V2 vì tập kiểm tra đã thay đổi.

## Task 17–19 · Huấn luyện, ngưỡng và kết quả

[Sáu cấu hình](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/tune.csv) · [Môi trường](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/training.json) ·
[Hiệu chỉnh](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/calibration.json) · [Test](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/test.json) ·
[Hồi quy](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/regression.csv) · [Danh mục](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/baseline/registry.json)

Ở ngưỡng 0,5, F1 phishing tốt nhất từng họ trên tập chọn tham số lần lượt
là 96,46% (Random Forest sâu 18), 96,54% (XGBoost sâu 7) và 96,51%
(LightGBM 31 lá). Chọn XGBoost trước khi xem Test. Chênh lệch nhỏ,
chưa kiểm chứng ý nghĩa thống kê. Hiệu chỉnh sigmoid trên logit xác suất
lớp 0. Ngưỡng 0,331995227 đạt F1 cao nhất dưới ràng buộc FPR ≤ 1%
trên tập chọn ngưỡng. Brier giảm từ 0,016206 xuống 0,016178 tại đây
nhưng tăng từ 0,013955 lên 0,014002 trên Test. Không điều chỉnh tiếp
theo Test. Điểm không phải xác suất đã được xác nhận ngoài thực tế.

| Test lịch sử | Dự đoán phishing | Dự đoán hợp pháp |
|---|---:|---:|
| Phishing | 8.691 | 478 |
| Hợp pháp | 64 | 26.254 |

Accuracy 98,47%, F1 phishing 96,98%, precision 99,27%, recall 94,79%,
FPR 0,243%. Đạt mục tiêu Accuracy và F1 95% của đề cương trên tập này.
Cả 8 URL hồi quy được phân loại đúng và không đổi điểm khi bỏ dấu / cuối
địa chỉ gốc. Các ca đã tham gia thiết kế công thức. Miền của Google có
trong Train. Chưa có tập ngoài độc lập xác minh đủ hai lớp.

## Task 20–23 · Phục vụ và giải thích

Loader kiểm tra danh mục, SHA-256, cấu hình, schema, nhãn và thứ tự cột.
Chỉ nạp joblib từ nguồn tin cậy. Hàm predict_row nhận Row Task 13, chỉ
chọn cấu hình có đủ cột theo thứ tự main, network, url. Nếu không có
mô hình phù hợp thì trả inconclusive với nhãn và xác suất null. Chất
lượng nguồn báo complete, partial hoặc unavailable cho từng nhóm.
Trạng thái dự đoán có thể là partial dù đủ dữ liệu nếu chưa có gói main.

Đường dẫn thử nghiệm POST /api/v3/predict-url nhận JSON
`{"url":"https://example.org/"}`. Chỉ dùng chuỗi URL, không tải trang.
Kết quả hiện luôn yêu cầu xem xét thủ công. Lớp 0 là phishing, 1 là
hợp pháp. Tám đóng góp TreeSHAP lớn nhất theo trị tuyệt đối, phần còn
lại và giá trị nền cộng thành log-odds lớp 1 trước hiệu chỉnh. Đối chiếu
tổng trước khi trả về. observed là dữ liệu quan sát, input_used là giá
trị sử dụng, imputed cho biết cột được điền. Giải thích không chứng minh
quan hệ nhân quả. Chưa thay đổi giao diện, endpoint V2 hoặc triển khai công khai.

## Task 24 · Thời gian phản hồi

[Đo FastAPI TestClient](https://github.com/LeHuu320/PhishShield_Model/blob/d787acbbadd2c46a127ac23c896d2f053a8e8574/results/v3/latency.json) trong tiến trình, 8 URL,
mỗi URL 30 lượt tuần tự mỗi chế độ. Đã kiểm tra nhãn và phản hồi lặp lại.

| Chế độ | Trung vị | P95 |
|---|---:|---:|
| Xóa cache trước mỗi lượt | 11,34 ms | 16,27 ms |
| Đã có cache | 1,05 ms | 1,43 ms |

Lần gọi đầu 303,34 ms, không tính khởi động tiến trình. Đạt mốc 3 giây
trung vị và 5 giây P95 trong phép đo URL này. Chưa đo HTTP ngoài máy,
thu HTML, RDAP/DNS hoặc tải đồng thời. Mỗi tiến trình dùng tối đa 4 luồng,
8 yêu cầu đang xử lý hoặc đợi. Quá tải trả 503. Hết 5 giây đợi suy luận
trả 504. Công việc đã chạy có thể tiếp tục đến khi kết thúc, khả năng
nhận việc mới vẫn bị giới hạn. Cache tối đa 256 kết quả thành công có
giải thích trong 60 giây, khóa băm URL. Log ứng dụng chỉ ghi trạng thái,
thời gian, tên cấu hình hoặc loại lỗi. Khởi động lại khi đổi gói mô hình.

## Tái lập từ thư mục gốc

Python 3.12 với requirements.txt. Để chỉ kiểm tra gói sẵn có, chạy từ
bước verify. Các lệnh trước đó tạo lại dữ liệu và thay gói nghiên cứu.
Không dùng đường dẫn làm việc chứa mô hình từ nguồn không tin cậy.

```bash
export OMP_NUM_THREADS=3 OPENBLAS_NUM_THREADS=1
python -m analysis.v3.dataset
python -m analysis.v3.splits
python -m analysis.v3.train /tmp/v3models
python -m analysis.v3.calibrate /tmp/v3models
python -m analysis.v3.package /tmp/v3models
python -m analysis.v3.verify
python -m unittest discover -s tests
python -m analysis.v3.benchmark
python -m uvicorn app.main:app --app-dir backend
```
