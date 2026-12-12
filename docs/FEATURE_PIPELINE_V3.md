# Task 13 – Pipeline 56 đặc trưng V3

Phiên bản nghiên cứu 3.0.0 dùng [module chung](../backend/app/services/feature_pipeline_v3.py)
cho dữ liệu lưu và phản hồi Backend. Mỗi quan sát có URL đầu vào, thời điểm
có múi giờ và các nguồn dữ liệu cùng lượt thu. Pipeline không tự tải trang
hay truy vấn mạng. Chưa thay mô hình hoặc API V2.

## Cấu trúc cố định

| Nhóm | Vị trí tính từ 1 | Cột | Nguồn công thức |
|---|---:|---:|---|
| URL | 1–18 | 18 | [Task 10](URL_FEATURES_V3.md) |
| HTML | 19–42 | 24 | [Task 11](HTML_FEATURES_V3.md) |
| RDAP | 43–49 | 7 | [Task 12](RDAP_DNS_V3.md) |
| DNS | 50–56 | 7 | [Task 12](RDAP_DNS_V3.md) |

[Schema JSON](../config/feature_schema_v3.json) ghi thứ tự, kiểu, giới hạn
và khả năng để trống từng cột. SHA-256 được tính trên version và fields
dạng JSON sắp xếp khóa, không có khoảng trắng dư. Cập nhật phiên bản,
mã băm, schema và kiểm thử khi thay đổi định nghĩa. Mã băm cấu trúc
không phát hiện thay đổi công thức nếu giữ nguyên tên và kiểu cột.

- Bốn tỷ lệ URL và AverageTTL dùng float64. Các cột khác dùng int64.
  Cờ chỉ nhận 0 hoặc 1. DomainExpirationDays có thể âm.
- Giữ None trong Python, ô trống trong CSV và giá trị thiếu trong pandas.
  Không tự điền 0, không dùng label để trích xuất và không tự nối quan sát
  từ các lượt khác nhau. URL gốc xác định nhóm URL và RDAP/DNS. HTML dùng
  URL cuối của chuỗi chuyển hướng đã cung cấp.
- available là số giá trị quan sát được, observed thống kê theo nhóm.
  complete chỉ đúng nếu đủ 56 giá trị. Một số trường không áp dụng cho IP.
  Không diễn giải độ đầy đủ như độ tin cậy của dự đoán. Không đưa các
  trạng thái, mã mẫu, thời gian, nhãn hoặc số ô thiếu vào ma trận.

## Cách sử dụng

Từ gốc repo, cài phụ thuộc trong requirements.txt. Lệnh đầu chạy năm
[mẫu giả lập](../tests/fixtures/pipeline_v3.jsonl). Lệnh thứ hai dùng tệp
riêng theo cùng định dạng và ghi vào thư mục riêng.

```bash
python analysis/build_dataset_v3.py
python analysis/build_dataset_v3.py --source samples.jsonl --output /tmp/phishshield_v3
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
```

Mỗi dòng JSON có case duy nhất, url, utc. Nhãn label tùy chọn nhận số
nguyên 0 cho phishing và 1 cho hợp pháp. page nếu có gồm body đã giải mã,
status HTTP, content_type, history tùy chọn và final_url tùy chọn. Dùng []
khi biết không chuyển hướng và null khi không biết lịch sử. Với chuyển
hướng, lưu các cặp [trước, sau] liên tiếp. Dùng rdap và records theo
Task 12. Chỉ đưa dữ liệu đúng URL và thời điểm vào mỗi dòng. Người tạo
nguồn cần xác minh quan hệ này và nhãn trước khi huấn luyện.

```python
from pathlib import Path
from analysis.build_dataset_v3 import load_dataset

X, targets = load_dataset(Path("/tmp/phishshield_v3"))
y = targets["label"]
```

Hàm đọc kiểm tra phiên bản, mã băm tệp, cấu trúc, mã dòng và nhãn. Mặc định
từ chối dữ liệu thiếu nhãn. Chỉ đặt require_labels=False để kiểm tra dữ
liệu chưa gán nhãn. Đọc số thực với round_trip trước khi chuyển sang kiểu
nullable để giữ chính xác các tỷ lệ. Không dùng tập ví dụ để huấn luyện.

Backend gọi from_backend(url, utc, response=..., history=..., final_url=...,
rdap=..., answers=...) với phản hồi requests và kết quả dnspython chưa rút
gọn. Dùng row.vector() cho thứ tự chuẩn và row.quality để xem tình trạng
dữ liệu. Luồng ngoại tuyến gọi from_snapshot với page và records. Đầu vào
không có response tương ứng page bị bỏ trống. Không chuyển vector 56 cột
cho bundle V2 nhận 66 cột.

## Kết quả kiểm thử ngoại tuyến

| Mẫu giả lập | URL | HTML | RDAP | DNS | Tổng có dữ liệu |
|---|---:|---:|---:|---:|---:|
| complete | 18 | 24 | 7 | 7 | 56 |
| partial | 18 | 24 | 1 | 4 | 47 |
| failed | 18 | 0 | 0 | 0 | 18 |
| ip | 18 | 22 | 0 | 0 | 40 |
| url_only | 18 | 0 | 0 | 0 | 18 |

Cả 280 vị trí gồm 179 giá trị và 101 ô trống khớp giữa phản hồi mô phỏng
của Backend, quan sát ngoại tuyến và CSV đọc lại. Không dùng HTML thực
Task 11 ghép với dữ liệu mạng giả lập Task 12 để đo độ chính xác.

- [Ma trận](../results/pipeline_v3/features.csv) có đúng 56 cột.
- [Nhãn](../results/pipeline_v3/targets.csv) và [chất lượng](../results/pipeline_v3/quality.jsonl)
  dùng row_index từ 0 tương ứng thứ tự dòng dữ liệu.
- [Manifest](../results/pipeline_v3/manifest.json) ghi thống kê, phiên bản
  và mã băm từng tệp để kiểm tra khi đọc lại.
