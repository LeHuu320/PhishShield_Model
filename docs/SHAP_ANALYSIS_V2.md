# Task 07 — TreeSHAP trên Validation V2

**LineOfCode đứng đầu cả ba mô hình theo trung bình |SHAP|.** Trên XGBoost,
NoOfExternalRef đứng đầu gain, thứ 3 theo SHAP và thứ 11 theo mức giảm F1
khi hoán vị. IsHTTPS đứng thứ 4 theo SHAP nhưng đầu tiên khi hoán vị. Chưa
có cơ sở để coi số liên kết ngoài là nguyên nhân duy nhất của cảnh báo sai.

| Tỷ trọng SHAP | XGBoost | LightGBM | Random Forest |
|---|---:|---:|---:|
| URL | 29,27% | 27,46% | 24,93% |
| HTML/DOM | 67,12% | 69,61% | 72,42% |
| RDAP/DNS | 3,61% | 2,93% | 2,66% |
| Riêng sáu cột quy mô HTML | 54,82% | 60,02% | 53,96% |
| Riêng NoOfExternalRef | 10,20% | 11,36% | 10,45% |

![So sánh SHAP](../results/v2/shap_summary.png)

[Đối chiếu Task 06](../results/v2/shap_importance.csv) ·
[Nhóm đặc trưng](../results/v2/shap_groups.csv) ·
[Theo kết quả phân loại](../results/v2/shap_by_outcome.csv)

## Kiểm tra dự đoán và dữ liệu thiếu

Mỗi mô hình có 47.159 dự đoán. Cả ba tái tạo đúng mọi nhãn, sai số xác suất
lớn nhất 2,82 × 10⁻⁷. XGBoost có 2 FP và 0 FN, LightGBM có 1 FP và 1 FN,
Random Forest có 2 FP và 3 FN. Tổng 9 lỗi trên 6 bản ghi phân biệt. Cả ba
cùng cảnh báo nhầm dòng 203597 dù đủ dữ liệu. Ở dòng 95626, LightGBM và RF
bỏ sót, còn điểm XGBoost 39,74% chỉ vừa vượt ngưỡng 39,5%. Cần theo dõi
các mẫu này khi thử nghiệm thay đổi nhóm HTML, không chỉnh ngưỡng theo từng dòng.

[Giá trị điền và cờ thiếu](../results/v2/shap_imputation.csv) được thống kê
riêng cho bốn cột. Trên XGBoost, 9.117 hàng thiếu AverageTTL được điền 1.872.
Trung bình đóng góp có dấu của cờ thiếu là −0,0483 log-odds trên nhóm này.
Hai cờ thiếu DomainUpdatedAgeDays và DomainExpirationDays có đóng góp bằng
0 ở XGBoost. Đây là phân tích các giá trị đã điền, không biết dự đoán sẽ
thay đổi bao nhiêu nếu thu thập được dữ liệu thật.

[Kiểm tra cộng SHAP](../results/v2/shap_validation.csv) ·
[Danh sách ví dụ](../results/v2/shap_cases.csv) ·
[Chi tiết từng đóng góp](../results/v2/shap_error_analysis.csv)

## Hai cảnh báo nhầm của XGBoost

Cùng một đặc trưng có thể tác động theo hai hướng. Dấu dương đẩy điểm về
lớp hợp pháp (1), dấu âm về phishing (0). Số bản ghi tính từ 1 sau tiêu đề
CSV mở rộng. Các ví dụ dùng độ dài và số đếm trong CSV tại thời điểm tạo dữ
liệu. Không suy ra quy tắc theo số lượng liên kết hoặc nguyên nhân lỗi ở
YouTube, ChatGPT, Dân trí hay TDMU từ hai ví dụ này.

| Bản ghi | Điểm phishing | Số ô điền | LineOfCode | NoOfSelfRef | NoOfExternalRef |
|---|---:|---:|---:|---:|---:|
| 33049 | 53,30% | 4 | −2,538 | −2,193 | +1,938 |
| 203597 | 57,93% | 0 | +3,213 | −1,090 | −2,530 |

Cả hai vượt ngưỡng 39,5%. Dòng 33049 có 7 liên kết ngoài, đóng góp này
làm giảm điểm phishing. Dòng 203597 có 3 liên kết ngoài, đóng góp này
làm tăng điểm phishing. Đã đối chiếu 70 giá trị chưa gộp của mỗi dòng với
hàm explain_prediction trong Backend, sai lệch tối đa bằng 0. Biểu đồ chỉ
hiện 8 đóng góp lớn nhất nên không cộng riêng chúng để tái tạo điểm.

![Hai cảnh báo nhầm](../results/v2/shap_false_positives.png)

## Phương pháp và giới hạn

- Chỉ giải thích Validation. Dùng hai bundle V2 tin cậy và tái huấn luyện
  Random Forest với cấu hình Task 06 trên Train. Không chọn lại ngưỡng.
- Dùng TreeSHAP theo đường đi trên cây qua pred_contribs của XGBoost,
  pred_contrib của LightGBM và shap.TreeExplainer cho Random Forest.
  Kiểm tra xác suất lớp 1 bằng sigmoid của giá trị nền cộng tổng đóng góp
  ở hai mô hình boosting. Với Random Forest, tổng đã ở thang xác suất.
  Tất cả nhãn sau tái tạo phải khớp dự đoán trực tiếp.
- Cộng có dấu cờ thiếu với cột mẹ trước khi lấy trị tuyệt đối. Tỷ trọng
  của mỗi cột bằng trung bình trị tuyệt đối chia tổng của 66 trung bình.
  Cột share của nhóm là tổng tỷ trọng từng cột. net_mean_abs lấy trị tuyệt
  đối sau khi cộng có dấu trong nhóm, nên có thể thấp hơn do triệt tiêu.
  links và html_size nằm trong HTML, không cộng thêm vào ba nhóm chính.
- TP, TN tính trên toàn bộ dự đoán đúng của từng lớp trong bảng theo nhóm.
  Bảng ví dụ giữ một TP và một TN gần ngưỡng nhất mỗi mô hình và tất cả
  FP, FN. Không tạo mẫu giả cho nhóm rỗng. Bảng chi tiết dùng 8 cột có
  đóng góp tuyệt đối lớn nhất mỗi ví dụ. Giá trị input_used là đầu vào sau
  xử lý. Khi imputed đúng, đó là trung vị Train chứ không phải quan sát.
- Gain, hoán vị và SHAP trả lời ba câu hỏi khác nhau về chất lượng phép
  chia, độ nhạy F1 và đóng góp vào từng đầu ra. Không so trực tiếp độ lớn
  log-odds với xác suất. Không coi SHAP là tác động nhân quả. Các biến
  tương quan có thể chia sẻ tín hiệu và tập V2 có giới hạn trùng miền.

## Tái lập

Từ gốc repo trong môi trường Task 06, cài thêm
`python -m pip install -r analysis/requirements-shap.txt`. Chạy
`python analysis/shap_analysis_v2.py` hoặc notebook cùng tên. Kiểm tra
bằng `python -m unittest discover -s tests`. Kết quả ở results/v2/shap_*.
Không ghi model RF hay ma trận SHAP từng dòng vào Git.
