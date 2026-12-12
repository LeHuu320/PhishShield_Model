# Task 25–26 · Đánh giá trên nguồn ngoài

**Không triển khai tự động.** V3 URL có 521 cảnh báo nhầm trong 700 URL
hợp pháp. Cả 360 URL hợp pháp có đường dẫn khác rỗng và khác / đều bị
gắn cờ. Tám trang chủ hồi quy không phản ánh tình huống này.

## Dữ liệu và phép thử

Hannousse, A. và Yahiouche, S. (2021), [Web page phishing detection,
Mendeley Data V3](https://doi.org/10.17632/c2gw7fy2j4.3), CC BY 4.0.
Dùng URL và nhãn do tác giả cung cấp trong dataset_B_05_2020.csv, thu tháng
5/2020. Tệp nguồn 11.430 mẫu. Đây là phép thử khác nguồn và khác miền,
không phải đợt thu mới hơn PhiUSIIL. Không xác minh tình trạng hiện tại
của website. Không truy cập URL mẫu hoặc nạp các tệp pickle ngoài repo.

Loại mọi miền đăng ký thuộc PhiUSIIL và tám ca hồi quy, URL lỗi và miền
mang hai nhãn. Xếp hạng bằng SHA-256 của external-v1/ và chỉ số dòng từ 0,
giữ một dòng mỗi miền. Còn 3.318 miền hợp pháp, 2.455 miền phishing. Chốt
700 mỗi lớp trước suy luận. [Manifest](../results/external/manifest.csv)
chỉ ghi chỉ số và nhãn. Chưa đáp ứng yêu cầu bảy nhóm hợp pháp, mỗi nhóm
100 mẫu. Nguồn thiếu phân loại ngành và chỉ 6 mẫu hợp pháp đã chọn có
hậu tố .vn. Không tự suy loại hình tổ chức từ tên miền.

## Kết quả

Cùng đầu vào chỉ có URL, giữ nguyên mô hình và ngưỡng. V2 A là LightGBM
chỉ URL của Task 09. V2 chính là phép thử thiếu 48/66 giá trị, gồm
CharContinuationRate, HTML và mạng, được điền theo pipeline cũ. Không
dùng kết quả này để suy ra hiệu quả V2 khi truy cập được website.

| Cấu hình | TP | TN | FP | FN | Accuracy | F1 phishing | Recall | FPR |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V2 chính thiếu dữ liệu | 676 | 201 | 499 | 24 | 62,64% | 72,11% | 96,57% | 71,29% |
| V2 A URL | 700 | 3 | 697 | 0 | 50,21% | 66,76% | 100% | 99,57% |
| V3 URL | 692 | 179 | 521 | 8 | 62,21% | 72,35% | 98,86% | 74,43% |

[Chỉ số](../results/external/metrics.csv) · [Dự đoán](../results/external/predictions.csv) ·
[Phân tầng đường dẫn](../results/external/paths.csv). Coverage 100% chỉ
nghĩa là có điểm số cho mọi mẫu, không phải tỷ lệ đủ dữ liệu để kết luận.
V3 đạt mục tiêu recall và coverage 95%, trượt Accuracy và F1 95% cùng FPR
tối đa 2%. 966/966 URL có đường dẫn con đều bị V3 gắn cờ. Với URL gốc,
161/340 mẫu hợp pháp bị cảnh báo nhầm. Kết quả gợi ý sai lệch phân phối,
chưa xác định quan hệ nhân quả. Không chỉnh ngưỡng theo tập này. Cần
dữ liệu huấn luyện hợp pháp đa dạng đường dẫn và tập xác nhận mới riêng.

## Tái lập

Tải bản V3 từ DOI, dùng CSV gốc chưa chỉnh sửa. Chạy tại thư mục gốc.

```bash
python -m analysis.v3.external /path/dataset_B_05_2020.csv
python -m analysis.v3.compare_external /path/dataset_B_05_2020.csv
```
