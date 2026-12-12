# Task 27 · Kiểm thử hệ thống

Ngày 12/12/2026, chạy từ gốc repo với Python 3.12, OMP_NUM_THREADS=2,
OPENBLAS_NUM_THREADS=1 và python -m unittest discover -s tests.
82 kiểm thử đạt sau Task 26, gồm hai kiểm thử mới kiểm tra loại miền,
nhãn xung đột, chỉ mục và tính lại ma trận nhầm lẫn từ dự đoán.

| Phạm vi | Kết quả |
|---|---|
| Đặc trưng và pipeline | Năm kịch bản giả lập khớp 280 vị trí kể cả ô trống |
| Huấn luyện | Tách miền, nhãn, chọn ngưỡng và hiệu chỉnh được kiểm thử |
| API | Kiểm tra URL, lỗi 422, quá tải 503, quá thời gian 504, cache, TreeSHAP |
| Hồi quy | 8/8 trang chủ đúng theo nhãn kỳ vọng |
| Tốc độ | [Đo Task 24](TASKS_14_24_V3.md) trên TestClient, không phải tải thực |
| Nguồn ngoài | [Task 26](EXTERNAL_TEST.md) không đạt Accuracy, F1 và FPR |

Kết quả kiểm thử phần mềm chỉ xác nhận chương trình thực hiện đúng phép đo.
Không thông qua triển khai tự động. Network và Main V3 chỉ được kiểm thử
định tuyến bằng mô hình giả lập. Cảnh báo scikit-learn của bộ LightGBM cũ
về tên cột vẫn xuất hiện trong kiểm thử hồi quy V2.

## Sau Task 30

85/85 kiểm thử Python đạt. Ba kiểm thử bổ sung kiểm tra tách hai trình
duyệt, xóa, hết hạn, lựa chọn lưu và quyền xem số liệu. npm run lint và
npm run build đạt. Kiểm thử Chromium với Vite, FastAPI và SQLite tạm đã
chạy qua nhập example.org bằng V3, xem tám dòng TreeSHAP, lưu, xem lịch sử,
mở dashboard và xóa. Chiều rộng 390 px không tràn ngang ở màn hình kiểm tra.
Không thử tải hàng loạt website qua V2.
