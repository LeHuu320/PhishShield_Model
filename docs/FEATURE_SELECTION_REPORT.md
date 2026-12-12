# Task 05 — Lựa chọn đặc trưng sơ bộ cho V3

**Giữ nguyên V2 để đối chứng.** Đề xuất tạm loại 4 trong 66 cột. 62 cột
còn lại là ứng viên cần kiểm định, chưa phải đầu vào của mô hình triển khai.

[Bảng quyết định từng cột](../results/audit/feature_decision_matrix.csv) ·
[Cấu hình nghiên cứu](../config/feature_candidates.json) ·
[Mã tổng hợp](../analysis/feature_selection.py)

| Nhóm | KEEP | RECOMPUTE | MODIFY | ABLATION | DROP_CANDIDATE | Tổng |
|---|---:|---:|---:|---:|---:|---:|
| URL | 4 | 9 | 3 | 2 | 1 | 19 |
| HTML/DOM | 0 | 10 | 3 | 13 | 2 | 28 |
| RDAP | 2 | 0 | 3 | 3 | 0 | 8 |
| DNS | 6 | 0 | 0 | 4 | 1 | 11 |
| **Tổng** | **12** | **19** | **9** | **22** | **4** | **66** |

## Cách đọc quyết định

Mỗi cột có một hành động ưu tiên do người nghiên cứu lựa chọn dựa trên Task
01–04. AUC và tương quan chỉ là bằng chứng bổ sung. Một đặc trưng phân tách
tốt có thể hữu ích hoặc phản ánh cách thu thập. Chưa có kết quả huấn luyện V3.

- **KEEP** giữ định nghĩa và kiểm tra các trường hợp biên.
- **RECOMPUTE** tạo lại giá trị bằng cùng module dùng cho Backend và huấn luyện.
- **MODIFY** sửa quy ước hoặc logic trước khi tạo lại giá trị.
- **ABLATION** so sánh có và không có cột hoặc nhóm trước khi chốt.
- **DROP_CANDIDATE** tạm loại khỏi danh sách V3, giữ trong đối chứng V2.

Điều kiện ở cột group_requirement áp dụng cho mọi quyết định. Chẳng hạn,
KEEP với NumberOfIPv4 vẫn yêu cầu trạng thái truy vấn riêng. ABLATION với
NoOfExternalRef vẫn yêu cầu HTML cùng thời điểm và định nghĩa liên kết rõ ràng
trước khi dùng trong V3. Không ghép HTML hiện tại với nhãn cũ chưa xác minh.

## Bốn cột đề xuất tạm loại

| Cột | Bằng chứng | Điều kiện xét lại |
|---|---|---|
| CharContinuationRate | Backend thiếu 235.795/235.795 giá trị | Có công thức dùng chung đã kiểm thử |
| DomainTitleMatchScore | 0/122.094 điểm CSV dương khớp sau nhân 100 | Kiểm tra cách tách từ và tính lại từ snapshot |
| URLTitleMatchScore | 0/128.609 điểm CSV dương khớp sau nhân 100 | Kiểm tra đầu vào URL, tiêu đề và thang đo |
| HasCNAME | Trùng CNAMERecordCount trên 141.477 dòng Train | Kiểm tra lại trên V3 và đo ảnh hưởng khi bỏ cờ |

## Thứ tự thực nghiệm

1. Task 06–07 đo mức phụ thuộc thực tế của mô hình V2 bằng importance và SHAP.
   LineOfCode và NoOfExternalRef có AUC đơn biến trên Train lần lượt 0,9906
   và 0,9881. Hai số này không cho biết mô hình đã sử dụng từng cột thế nào.
2. Task 08 dùng từng danh sách v2_ablation_exclusions độc lập trên 66 cột
   gốc. Lần lượt bỏ riêng liên kết ngoài (65), ba loại liên kết (63), sáu
   cột quy mô HTML (60), hai cờ mạng (64), hoặc toàn bộ RDAP/DNS (47).
   Thử cả bật và tắt chỉ báo thiếu trên các cấu hình có dữ liệu mạng.
   Không trừ dồn và không áp dụng trực tiếp các danh sách này lên 62 ứng viên.
3. Giữ cùng phân chia trong từng phép so sánh. Fit imputer và mô hình trên
   Train, chọn ngưỡng bằng Validation, báo cáo FPR, recall phishing, F1 và
   coverage. Không tối ưu theo Test V2. Với V3 chia lại theo miền đăng ký và
   dành riêng tập đánh giá mới có thời điểm thu thập và nhãn xác minh.

## Phạm vi số liệu và cách tái lập

Chạy `python analysis/feature_selection.py` rồi `python -m unittest discover -s tests`
từ gốc repo. Sửa POLICY trong mã khi có bằng chứng mới và tạo lại cả hai tệp.
Mã kiểm tra SHA-256 CSV theo quy ước xuống dòng của từng báo cáo.

- [URL và HTML](FEATURE_SPECIFICATION_47_URL_HTML.md) cung cấp số cặp so sánh,
  tỷ lệ khớp và MAE trên CSV. Điểm tiêu đề dùng thang Backend gốc. Ô trống
  nghĩa là chưa đo hoặc không áp dụng. So sánh bằng 0 nghĩa là không có cặp hợp lệ.
- [RDAP/DNS](FEATURE_SPECIFICATION_19_RDAP_DNS.md) cung cấp số ô trống trên
  CSV. Số 0 mặc định khi lỗi vẫn là giá trị số. Chưa định lượng được sai lệch
  thời gian khi thiếu phản hồi gốc.
- [Kiểm định V2](DATA_LEAKAGE_ANALYSIS.md) cung cấp các cột train_*.
  AUC dùng chiều phân tách tốt hơn, chỉ xét giá trị quan sát. AUC cờ thiếu
  dùng toàn Train. train_high_rho liệt kê các cặp có |ρ| Spearman ≥ 0,9.
  Các tỷ lệ trong CSV nằm trong khoảng 0–1.
