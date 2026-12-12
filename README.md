# PhishShield AI

Ứng dụng nghiên cứu V3.1 dùng XGBoost và TreeSHAP trên 39 đặc trưng URL.
Chỉ chạy thử cục bộ. **Chưa đủ tin cậy để chặn tự động hoặc xác nhận an toàn.**
Trên 2.000 URL ngoài, chỉ 583/1.000 mẫu phishing được cảnh báo và
34/1.000 URL hợp pháp bị báo nhầm. 946 URL cần xác minh thêm.
Xem [đánh giá V3.1 và cách tái lập](docs/V31.md).

## Chạy thử trên máy cá nhân

Dùng Python 3.12, Node.js 24 và hai cửa sổ terminal. Từ thư mục gốc:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

Trên PowerShell thay dòng kích hoạt bằng `.venv\Scripts\Activate.ps1`.
Muốn bật thống kê, đặt biến môi trường PHISHSHIELD_ADMIN_TOKEN riêng trên
máy chủ trước khi khởi động. Không ghi mã thật vào mã nguồn hoặc frontend.

```bash
cd frontend
npm ci
npm run dev -- --host 127.0.0.1
```

Mở [ứng dụng](http://127.0.0.1:5173) hoặc [Swagger](http://127.0.0.1:8000/docs).
Vite chuyển /api đến cổng 8000. Chỉ chạy thử cục bộ. Môi trường triển khai
cần kiểm soát truy cập, HTTPS và đánh giá lại với dữ liệu độc lập.

## Chức năng

- POST /api/v3/predict-url chỉ đọc URL. Đọc trường verdict để phân biệt
  alert, review, below và unavailable. Hai cấu hình mạng và HTML chưa có
  mô hình được kiểm chứng. GET /api/health kiểm tra mô hình URL.
- Lịch sử mặc định tắt. Khi chọn lưu, POST /api/history/check
  lưu hostname, thời gian UTC, phiên bản, điểm và nhãn. Mã phiên
  dùng cookie HttpOnly theo trình duyệt. GET và DELETE /api/history để xem
  hoặc xóa. Tối đa 100 lượt gần nhất được hiển thị. Dọn dữ liệu quá 30 ngày
  khi mở cơ sở dữ liệu. Đổi nơi lưu bằng PHISHSHIELD_DB, mặc định
  ~/.phishshield/history.sqlite3. Xóa cookie không xóa ngay dữ liệu máy chủ.
- GET /api/admin/stats chỉ trả số liệu gộp cho mã quản trị hợp lệ. Không
  cấu hình mã thì dashboard bị tắt. Chưa hỗ trợ tài khoản đồng bộ nhiều máy.

## Kiểm thử và tái lập

```bash
python -m unittest discover -s tests
python -m analysis.v3.verify  # kiểm tra đối chứng V3.0
cd frontend
npm run lint
npm run build
```

Các tài liệu Task 01–32 bên dưới phản ánh nghiên cứu cũ, kể cả hình giao diện.

- [Task 01–05, kiểm toán](docs/FEATURE_SELECTION_REPORT.md) và
  [Task 06–09, phân tích lỗi](docs/REAL_WORLD_ERROR_ANALYSIS.md).
- [Task 10–13, pipeline 56 cột](docs/FEATURE_PIPELINE_V3.md).
- [Task 14–24, dữ liệu, huấn luyện và FastAPI](docs/TASKS_14_24_V3.md).
- [Task 25–26, dữ liệu ngoài](docs/EXTERNAL_TEST.md) và [Task 27, kiểm thử](docs/TEST_REPORT.md).
- [Hướng dẫn sử dụng](docs/USER_GUIDE.md) và [báo cáo cuối đợt](docs/deliverables/README.md).

Mã nghiên cứu nằm tại analysis/, mô hình V3 tại backend/models/v3/,
kết quả tại results/. Chỉ nạp joblib từ nguồn tin cậy. Không mở các URL
trong dataset. Dữ liệu ngoài dùng chỉ mục và nhãn dẫn xuất theo CC BY 4.0,
xem thông tin tác giả và DOI trong báo cáo Task 25. Không đưa dữ liệu
người dùng, mã quản trị hoặc cơ sở dữ liệu ứng dụng vào Git.
