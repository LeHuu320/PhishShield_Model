# Task 04 — Mức độ độc lập của các tập V2

**Kết luận.** V2 tách đúng theo cột Domain. Tuy vậy, 11.373/47.159 dòng Test
(24,12%) có cùng khóa miền đăng ký với Train. Riêng lớp phishing có 10.756/20.189
dòng như vậy, so với 617/26.970 dòng hợp pháp. Do đó điểm V2 chưa thể đại diện
cho hiệu quả trên miền đăng ký hoàn toàn mới. Chưa xác định mức thay đổi của
điểm dự đoán do trùng lặp. Không huấn luyện hoặc chọn ngưỡng trong bước này.

## Kiểm tra tập dữ liệu

[Chi tiết theo cặp tập](../results/audit/data_leakage_report.json). Đếm số khóa
phân biệt có mặt ở cả hai tập, không cộng các dòng hay các cặp với nhau.

| Khóa | Train–Validation | Train–Test | Validation–Test |
|---|---:|---:|---:|
| URL nguyên văn | 0 | 0 | 0 |
| Domain chuẩn hóa như V2 | 0 | 0 | 0 |
| Hostname tách từ URL | 3 | 2 | 1 |
| Miền đăng ký, PSL công khai | 1.541 | 1.546 | 952 |
| Miền đăng ký, kể cả hậu tố riêng | 1.539 | 1.544 | 951 |
| Vector 66 giá trị trước điền thiếu | 2.213 | 2.287 | 1.230 |

Dùng tldextract 5.4.0 với danh sách hậu tố (PSL) đóng gói, không tải mạng.
Nếu không tách được miền đăng ký thì giữ hostname (157 hostname với PSL
công khai, 171 nếu tính hậu tố riêng). Nhiều trang độc lập có thể dùng chung
hạ tầng. Cần báo cáo kết quả theo cả hai cách nhóm.

4.651 dòng Test (9,86%) có vector khớp Train, tất cả là phishing (23,04%
số mẫu phishing Test). Hai giá trị thiếu cùng vị trí được coi là khớp.
Kết quả đã đối chiếu bằng phép ghép trên cả 66 cột. Các đặc trưng dạng đếm có
thể trùng nhau trên các trang khác nhau. Không coi đây là bằng chứng sao chép
trang hoặc rò rỉ nhãn. Không cộng nhóm này với nhóm trùng miền.

[Chỉ mục rà soát](../results/audit/leakage_cases.csv) dùng số bản ghi từ 1
sau tiêu đề, không xuất URL. Mã domain_group chỉ có ý nghĩa trong CSV này.

- 235.370 URL phân biệt. 425 URL xuất hiện hai lần, cả 850 dòng thuộc lớp
  phishing. Không có URL nguyên văn mang cả hai nhãn.
- 54 Domain có 58 dòng phishing và 54 dòng hợp pháp. Rà soát đường dẫn và
  thời điểm gán nhãn trước khi gộp, không tự đổi nhãn theo miền.
- 36 dòng lệch hostname gồm 26 trường hợp cột Domain kèm cổng và 10 có phần
  thông tin người dùng. Dùng hostname đã phân tích để tạo khóa nhóm V3.

## Khả năng phân tách trên Train

Dùng 141.477 dòng Train. [AUC từng cột](../results/audit/train_feature_separation.csv)
là max(AUC, 1 − AUC) theo thứ hạng, tính nửa điểm khi bằng nhau. Bỏ giá trị
thiếu khi đánh giá giá trị cột, xét riêng cờ thiếu trên toàn bộ Train.
Đây là số liệu mô tả, không phải độ chính xác hay độ quan trọng trong XGBoost.

LineOfCode (0,9906), NoOfExternalRef (0,9881), NoOfImage (0,9801), NoOfSelfRef
(0,9716), NoOfJS (0,9705) và NoOfCSS (0,9572) đều phân tách mạnh. Cần thử
loại cả nhóm đo quy mô HTML bên cạnh việc bỏ từng cột. AverageTTL thiếu ở
41,32% lớp phishing và 3,11% lớp hợp pháp. AUC cờ thiếu là 0,6911, còn AUC
giá trị quan sát là 0,5408 trên tập con khác. Thử đồng thời trạng thái truy
vấn và cờ thiếu để tránh kết luận dựa vào một cột.

![Tương quan trên Train](../results/audit/feature_correlation.png)

[Ma trận Spearman](../results/audit/train_spearman.csv) dùng các dòng có đủ
cả hai giá trị cho từng cặp. [12 cặp có |ρ| ≥ 0,9](../results/audit/train_redundancy.csv).
Chỉ HasCNAME và CNAMERecordCount bằng nhau từng dòng trên Train. Đề xuất giữ
một cột trong thử nghiệm V3. Không loại tự động các biến chỉ vì tương quan cao.

## Tái lập và đánh giá tiếp theo

Chạy `python analysis/data_leakage_audit.py` hoặc notebook cùng tên từ gốc repo.
Chạy `python -m unittest discover -s tests`. Script xác minh SHA-256 CSV theo CRLF
của V2, kiểm tra chỉ số và kích thước của split_manifest_v2.csv, lưu mã băm manifest.

Giữ V2 làm đối chứng. Với V3, kiểm tra trùng trước khi chia theo miền đăng ký,
báo cáo riêng nhóm vector đã thấy và chưa thấy, kiểm tra giao giữa ba tập.
Không dùng các kết quả theo nhãn trên Test V2 để tối ưu mô hình. Giữ tập đánh
giá độc lập mới, có mốc thời gian, cho lần đánh giá cuối.
