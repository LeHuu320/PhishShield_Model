# Task 06 — Độ quan trọng và độ nhạy của ba mô hình V2

**NoOfExternalRef vẫn đứng đầu gain của XGBoost, nhưng xáo trộn riêng cột
này ít làm thay đổi F1 macro trên Validation.** Gain trung bình chuẩn hóa
tăng từ 80,8958% (V1) lên 81,4490% (V2), chênh 0,5532 điểm phần trăm.
Gain phản ánh cải thiện mục tiêu khi cây chọn một phép chia. Nó không đo
tỷ lệ dự đoán do một biến quyết định. Các cột liên quan có thể mang thông
tin thay thế. Xáo trộn cũng có thể tạo tổ hợp đặc trưng hiếm gặp thực tế.

![Gain và mức giảm F1](../results/v2/feature_importance_top20.png)

## Phép đo chung trên 47.159 dòng Validation

Bảng ghi mức giảm F1 macro trung bình theo **điểm phần trăm**, bằng
100 × (F1 gốc − F1 sau xáo trộn). Không cộng các hàng do nhóm giao nhau
và có tương tác. Mỗi hàng dùng cùng ba hoán vị, seed 42, ngưỡng cố định.

| Đầu vào bị xáo trộn | XGBoost | LightGBM | Random Forest |
|---|---:|---:|---:|
| NoOfExternalRef | 0,0065 | 0,0202 | 0,0180 |
| LineOfCode | 0,9686 | 4,0421 | 3,3130 |
| IsHTTPS | 12,2754 | 12,6054 | 12,5160 |
| Ba loại liên kết | 0,5282 | 1,8680 | 0,5182 |
| Sáu cột quy mô HTML | 26,8670 | 27,1805 | 19,3943 |
| 19 cột URL | 16,8642 | 18,3544 | 18,3566 |
| 28 cột HTML | 31,1643 | 30,0954 | 29,6123 |
| 19 cột RDAP/DNS | 0,0058 | 0,0029 | 0,0209 |

XGBoost có 2 cảnh báo nhầm và 0 bỏ sót ban đầu. Khi đảo riêng NoOfExternalRef,
trung bình có 3 cảnh báo nhầm và 2 bỏ sót. IsHTTPS đứng đầu độ nhạy đơn biến
của cả ba mô hình. Xáo trộn HTTPS mà giữ nguyên các cột khác có thể phá vỡ
quan hệ giữa scheme, độ dài URL và chuỗi ký tự. Không diễn giải kết quả này
thành quy tắc phân loại website.

Ba cột liên kết gồm NoOfExternalRef, NoOfSelfRef và NoOfEmptyRef. Sáu cột
quy mô gồm hai cột đầu cùng LineOfCode, NoOfImage, NoOfJS, NoOfCSS. Đảo cùng
một thứ tự hàng cho cả nhóm để bảo toàn quan hệ nội nhóm. Bốn cờ thiếu đi
cùng cột gốc sau bộ điền trung vị, tương đương xáo trộn trước biến đổi từng cột.

## Điểm nội tại của mô hình

| Mô hình | Thước đo chuẩn hóa | NoOfExternalRef | URL | HTML | RDAP/DNS |
|---|---|---:|---:|---:|---:|
| XGBoost | Gain trung bình | 81,45% | 5,86% | 93,22% | 0,91% |
| LightGBM | Tổng gain | 73,68% | 7,11% | 92,74% | 0,16% |
| Random Forest | Mức giảm độ hỗn tạp MDI | 15,34% | 13,38% | 85,36% | 1,26% |

So thứ hạng trong từng mô hình. Khác biệt thước đo khiến các tỷ trọng này
không thể dùng để chọn thuật toán ít phụ thuộc nhất. Khi tổng hợp 70 đầu vào
về 66 cột, cộng trọng số cờ thiếu vào cột gốc. V1 dùng CSV importance đã lưu.

## Tái lập

Từ gốc repo chạy `python analysis/feature_importance_v2.py` hoặc notebook
cùng tên với các bundle tin cậy. Môi trường đo dùng Python 3.12, scikit-learn
1.8.0, xgboost-cpu 3.1.3 và lightgbm 4.6.0. Kiểm tra SHA-256 CSV và manifest
Task 04. CharContinuationRate ở vị trí 19 trong bundle và vị trí 4 trong
danh sách Backend. Đọc cột theo tên rồi sắp theo bundle như prediction_service.

Dùng hai pipeline V2 đã lưu. Huấn luyện lại Random Forest vì thiếu bundle V2,
theo notebook với 250 cây, độ sâu 18, max_features sqrt, min_samples_leaf 2,
max_samples 0,8, seed 42 trên 141.477 dòng Train. Giữ ngưỡng Validation lần
lượt 0,395, 0,555 và 0,515. F1 macro khớp bảng chọn ngưỡng V2 cho cả ba.
Không chấm Test hoặc điều chỉnh ngưỡng. Đây là kết quả nội bộ trên tập đã
dùng chọn mô hình, có giới hạn trùng miền như Task 04. Ba lần lặp chỉ phản
ánh dao động do xáo trộn, không phải khoảng tin cậy triển khai.

- [Điểm gốc](../results/v2/validation_baselines.csv) và [trọng số 70 đầu vào](../results/v2/transformed_importance.csv)
- [So sánh 66 cột và 5 nhóm](../results/v2/feature_importance_comparison.csv)
- [Tổng hợp hoán vị](../results/v2/permutation_importance.csv) và [639 lượt đo](../results/v2/permutation_repeats.csv). CSV dùng đơn vị F1 từ 0 đến 1, drop_sd là độ lệch chuẩn mẫu.

Task 07 cần xem SHAP trên mẫu đúng, mẫu sai và dữ liệu thiếu. Task 08 cần
huấn luyện lại khi bỏ từng cột và nhóm, bổ sung đối chứng IsHTTPS. Chưa có
kết luận nguyên nhân nhận diện sai các website ngoài tập dữ liệu.
