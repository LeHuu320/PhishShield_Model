# PhishShield AI

**V3.2 cho nghiên cứu cục bộ.** Mô hình chính XGBoost dùng 37 đặc trưng
của URL, HTML/DOM tĩnh và dữ liệu đăng ký miền RDAP cùng DNS. Hệ thống
chọn mô hình theo dữ liệu quan sát được. Không cần cài hoặc chạy V2.

| Cấu hình hiển thị | Dữ liệu | Mô hình | Cột |
|---|---|---|---:|
| main | URL, HTML, mạng | XGBoost 3.2 | 37 |
| network | URL, mạng | LightGBM 3.2 | 18 |
| page | URL, HTML | XGBoost 3.2 | 23 |
| url | Chỉ URL | XGBoost 3.1 | 39 |

**Giới hạn.** 98,28% F1 phishing của main chỉ đo trên 30.077 mẫu lịch sử có
tín hiệu mạng. Chưa có tập ngoài đủ cả ba nguồn đồng thời để xác nhận hiệu
quả thực tế. Bản phát lại 8 trang hợp pháp có hai cảnh báo nhầm. Không
dùng để tự động chặn hoặc xác nhận an toàn. Xem [báo cáo Task 43–62](docs/V32.md)
và [kiểm toán 66 thuộc tính](docs/AUDIT_V32.md).

## Chạy V3.2 trong VS Code trên Windows

Nếu đang ở nhánh `research/complete-v3` và `git status` cho biết thư mục
sạch, chạy trong Terminal tại thư mục gốc, sau khi dừng dịch vụ cũ bằng Ctrl+C.

```powershell
git pull --ff-only origin research/complete-v3
py -3.14 run_v3.py --setup
```

Dùng Python 3.14.2 (64-bit) và Node.js 24. Để giữ nguyên thư mục đang làm việc, mở
PowerShell ở thư mục cha rồi lấy bản V3.2 vào thư mục mới.

```powershell
git clone --depth 1 --branch research/complete-v3 https://github.com/LeHuu320/PhishShield_Model.git PhishShield-V32
cd PhishShield-V32
py -3.14 run_v3.py --setup
```

Lần đầu cần mạng để cài thư viện trong
`.venv-v3-py314` và chạy npm ci, npm run build. Chạy lại --setup khi cập nhật thư
viện hoặc giao diện. Không cần kích hoạt môi trường hay huấn luyện lại.

Nếu dùng VS Code, vào **Python: Select Interpreter** và chọn
`.venv-v3-py314\Scripts\python.exe` sau lần cài đầu. Kiểm tra riêng bằng
`py -3.14 run_v3.py --check`. Nếu lệnh `py` không có sẵn, dùng `python`
thay cho `py -3.14` sau khi xác nhận `python --version` là 3.14.2.

Python 3.12 vẫn dùng được với `py -3.12 run_v3.py --setup` và môi trường
`.venv-v3` riêng. Trình khởi động kiểm tra phiên bản trước khi cài vào môi
trường đã tồn tại. Hai phiên bản dùng chung mô hình và giao diện.

Đợi dòng `OK | V3.2.0 | main 37 | network 18 | page 23 | url 39 | TreeSHAP` và thông báo Uvicorn,
rồi mở [ứng dụng](http://127.0.0.1:8310). Cả API và giao diện dùng chung
cổng. Dừng bằng Ctrl+C. Các lần sau dùng `py -3.14 run_v3.py`.
Dùng `--port 8311` nếu cổng bận, hoặc `--check` để chỉ kiểm tra rồi thoát.

- [Kiểm tra Backend](http://127.0.0.1:8310/api/health) phải có version
  3.2.0, model.configuration bằng main, feature_count 37 và bốn cấu hình
  trong models. Kiểm tra này dùng mẫu ngoại tuyến, không kiểm tra Internet.
- Nếu còn tùy chọn V2, kiểm tra lại nhánh và địa chỉ trên trình duyệt.
  Không dùng cửa sổ Vite cũ ở cổng 5173 khi chạy theo cách này.
- Bản cài mới với pandas 3.1.2 và XGBoost 3.1.3 đã tái hiện lỗi mất tên cột
  lúc dự đoán. Dùng --setup để cài NumPy 2.3.5 và đúng bản pandas
  (2.3.3 với Python 3.14, 2.2.3 với Python 3.12).
  Nếu báo sai mã băm mô hình, lấy lại toàn bộ tệp
  cùng phiên bản trong backend/models/v3. Không bỏ qua kiểm tra mã băm.
- Kết quả review có điểm số và giải thích là trạng thái cần xác minh.
  Trạng thái unavailable báo lỗi mô hình. Ứng dụng không chuyển về V2.

## Kiểm tra thu thập trên Windows

Giữ Backend V3.2 đang chạy. Trong Terminal thứ hai tại thư mục có tệp
`diagnose_v3.py`, chạy `py -3.14 diagnose_v3.py`. Nếu đổi cổng, thêm
`--port 8311` hoặc số cổng thực tế. Không cần kích hoạt môi trường ảo.

Công cụ gọi API cục bộ với collect_public bật cho tám trang chủ công khai
trong bộ hồi quy. Backend có thể truy vấn DNS, RDAP và tải HTML. Công cụ
không lưu vào lịch sử. Mỗi lượt tạo một tệp PhishShield_Diagnostic có dấu
thời gian UTC cạnh tệp Python. Đường dẫn xuất hiện trong Terminal.
Kết quả được ghi sau từng trang, kể cả khi API trả lỗi. Trạng thái finished
chỉ xác nhận hoàn tất các lời gọi API. Xem collection và inputs để biết
nguồn nào thực sự phản hồi, vì main vẫn có thể thiếu một phần dữ liệu mạng.

## Chạy riêng Backend và Frontend khi phát triển

Dùng Python 3.14.2 hoặc 3.12, Node.js 24 và hai cửa sổ terminal. Từ thư mục gốc:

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

- Giao diện mặc định chọn **Phân tích đa nguồn**. Khi bạn bấm kiểm tra,
  máy chạy Backend truy vấn DNS, gửi tên miền đăng ký tới dịch vụ RDAP và
  có thể tải trang HTTPS công khai. Không nhập URL chứa token hay dữ liệu cá nhân.
  Bỏ chọn trước khi gửi để chỉ phân tích chuỗi URL.
- POST /api/v3/predict-url nhận `{"url":"https://example.org/","collect_public":true}`.
  API mặc định chỉ đọc URL nếu thiếu cờ. Chế độ đa nguồn chỉ chấp nhận tên
  miền công khai, cổng mặc định. HTTP không tải HTML. Chỉ tải HTTPS qua
  IPv4 công khai, không chạy JavaScript, tối đa hai chuyển hướng nội miền.
  Không dùng cache URL cho kết quả thu trực tiếp.
- Đọc configuration, inputs, collection, model_version và verdict để kiểm
  tra mô hình, số cột thực đo, trạng thái nguồn và kết quả. Hiển thị
  39 cột là đang dùng dự phòng URL. [Cách hiểu điểm](docs/USER_GUIDE.md).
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
