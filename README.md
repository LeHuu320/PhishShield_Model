# PhishShield AI V3.2

PhishShield AI hỗ trợ nhận diện website có dấu hiệu giả mạo. Khi người dùng gửi một đường dẫn công khai, ứng dụng phân tích địa chỉ web, nội dung HTML/DOM và thông tin đăng ký tên miền cùng các bản ghi DNS. Kết quả gồm mức cảnh báo, điểm rủi ro, nguồn đã sử dụng và các yếu tố ảnh hưởng đến dự đoán.

**Phạm vi sử dụng** — Ứng dụng chạy trên máy cá nhân. Điểm rủi ro hỗ trợ người dùng ra quyết định. Điểm thấp không bảo đảm website an toàn.

[Hướng dẫn sử dụng](docs/USER_GUIDE.md) · [Phương pháp và kết quả](docs/V32.md) · [Định nghĩa đặc trưng](docs/AUDIT_V32.md)

## Kiểm tra ứng viên V3.3 trước khi hợp nhất

Nhánh `research/v33-review` bổ sung [báo cáo task 63–77](docs/V33.md) và hai ứng viên LightGBM. **Kết quả chính và lịch sử vẫn dùng V3.2.** V3.3 chưa đạt tiêu chí thay thế trên dữ liệu ngoài.

Để xem hai phiên bản trên cùng một lần thu thập, mở PowerShell ở thư mục cha và chạy trong bản sao riêng.

```powershell
git clone --depth 1 --branch research/v33-review https://github.com/LeHuu320/PhishShield_Model.git PhishShield-V33
cd PhishShield-V33
py -3.14 run_v3.py --setup --compare-v33 --port 8311
```

Mở [ứng dụng đối chiếu](http://127.0.0.1:8311), kiểm tra một liên kết công khai rồi xem **Đối chiếu V3.3** dưới kết quả chính. Main và Page có điểm và giải thích riêng. Khi chỉ đủ nguồn cho Network, ứng dụng chỉ hiển thị điểm V3.2. Lần sau dùng `py -3.14 run_v3.py --compare-v33 --port 8311`. Bỏ `--compare-v33` để chỉ chạy V3.2. Cổng khác vẫn có thể dùng chung cookie trên cùng máy chủ, hãy dùng cửa sổ riêng tư nếu muốn tách lịch sử kiểm tra.

## Tải và cài đặt V3.2 gốc

### 1. Chuẩn bị môi trường

Cài [Python 3.14.2](https://www.python.org/downloads/release/python-3142/) 64-bit và [Node.js 24](https://nodejs.org/) kèm npm. Có thể dùng Python 3.12 với môi trường riêng. [Git](https://git-scm.com/downloads) cần thiết khi tải bằng dòng lệnh. Nếu dùng [VS Code](https://code.visualstudio.com/), mở lại Terminal sau khi cài đặt.

Kiểm tra trên Windows PowerShell.

```powershell
py -3.14 --version
node --version
npm.cmd --version
```

### 2. Lấy mã nguồn

**Tải trực tiếp** — [Tải PhishShield AI V3.2 dạng ZIP](https://github.com/LeHuu320/PhishShield_Model/archive/refs/heads/research/complete-v3.zip). Giải nén, chọn **File → Open Folder** trong VS Code và mở thư mục chứa `run_v3.py`.

**Tải bằng Git** — Mở PowerShell trong thư mục cha và chạy hai lệnh sau.

```powershell
git clone --depth 1 --branch research/complete-v3 https://github.com/LeHuu320/PhishShield_Model.git PhishShield-V32
cd PhishShield-V32
```

Nếu đã có mã nguồn, dừng dịch vụ bằng **Ctrl+C** và kiểm tra `git status`. Khi thư mục làm việc sạch và đang ở nhánh `research/complete-v3`, chạy `git pull --ff-only origin research/complete-v3`. Nếu có thay đổi chưa lưu hoặc đang dùng nhánh khác, có thể tải vào thư mục mới để giữ nguyên công việc hiện tại.

### 3. Cài đặt và khởi động

Trong Terminal tại thư mục chứa `run_v3.py`, chạy lệnh sau lần đầu và sau mỗi lần cập nhật giao diện hoặc thư viện.

```powershell
py -3.14 run_v3.py --setup
```

Trình khởi động tạo môi trường Python, cài thư viện, biên dịch giao diện, kiểm tra mô hình và khởi chạy dịch vụ. Cần kết nối Internet trong bước cài đặt. Các mô hình đã được đóng gói trong [backend/models/v3](backend/models/v3). Chỉ sử dụng tệp mô hình từ nguồn tin cậy.

Mở **[http://127.0.0.1:8310](http://127.0.0.1:8310)** và giữ Terminal hoạt động. Những lần sau chỉ cần chạy `py -3.14 run_v3.py`. Đổi cổng bằng `--port 8311` nếu cổng mặc định đã được sử dụng.

- Trong VS Code, dùng **Python: Select Interpreter** và chọn `.venv-v3-py314\Scripts\python.exe` nếu cần chạy mã thủ công.
- Trên Linux, thay `py -3.14` bằng `python3.14`. Với Python 3.12, dùng `py -3.12` hoặc `python3.12`. Trình khởi động sử dụng thư mục riêng `.venv-v3` cho Python 3.12.

## Kiểm tra website

1. Nhập tên miền hoặc đường dẫn công khai, chẳng hạn `https://example.org/`. Tránh liên kết chứa mã đăng nhập, mã đặt lại mật khẩu hoặc dữ liệu cá nhân.
2. Nhấn **Kiểm tra**. Ứng dụng tự thu thập dữ liệu đa nguồn. Xem kết luận và dòng **Nguồn đã dùng** để biết dữ liệu nào thực sự tham gia dự đoán.
3. Đọc mục **Vì sao có kết quả này?** để xem tối đa hai dấu hiệu nổi bật và ý nghĩa của chúng. Chọn **Xem thêm** nếu còn dấu hiệu khác. Hướng tác động được tính riêng cho mỗi lần kiểm tra bằng TreeSHAP.
4. Mở **Lịch sử** để xem tối đa 100 lượt gần nhất của trình duyệt trong 30 ngày qua. Chọn **Xóa tất cả** và xác nhận để xóa dữ liệu của trình duyệt này.

### Thời gian tải trang

Đối với HTML qua HTTPS, backend chờ tối đa 5 giây để kết nối và tối đa 7 giây giữa các lần đọc dữ liệu. Các bước cùng dùng ngân sách 8 giây cho toàn bộ lượt thu thập, kể cả DNS và chuyển hướng. Trang phản hồi sớm được xử lý ngay. Nếu yêu cầu HTML hết thời gian chờ, xem `collection.html` trong báo cáo chẩn đoán. Trang đã trả HTML nhưng còn phụ thuộc JavaScript có thể có `collection.limited_content` bằng `true` dù tải thành công.

### Dựng DOM khi cần trên nhánh `research/v33-review`

Sau khi cập nhật nhánh, chạy lại `py -3.14 run_v3.py --setup --compare-v33 --port 8311` để cài Playwright, tải Chromium và biên dịch giao diện. Nếu không tải được Chromium, ứng dụng trên Windows sẽ thử Edge hoặc Chrome đã cài. Có thể chỉ định đường dẫn tuyệt đối tới trình duyệt Chromium tin cậy bằng biến môi trường `PHISHSHIELD_CHROMIUM`. Kiểm tra bằng `py -3.14 run_v3.py --check`. Dòng `OK | DOM | Chromium | ngoại tuyến` xác nhận một trang mẫu nội bộ đã chạy JavaScript thành công.

Khi HTML ban đầu rất ít nội dung và có script, hệ thống thử dựng lại trang trong một tiến trình trình duyệt riêng. Phần sau dấu # được giữ cho trình duyệt xử lý. Backend chỉ tải trước các tệp JavaScript cùng nguồn được khai báo trực tiếp. Trình duyệt phát lại chúng ngoại tuyến, đợi nội dung ổn định tối đa 6,5 giây sau khi tài liệu sẵn sàng rồi đóng. Trang có đủ nội dung được xử lý ngay. Nếu không có thêm nội dung sử dụng được, hệ thống giữ quan sát ban đầu. Dự đoán chính, đối chiếu và giải thích đều sử dụng cùng một quan sát.

Khi dòng **Nguồn đã dùng** ghi **nội dung sau khi trang tải thêm**, hệ thống đã dùng DOM mới. Trong JSON chẩn đoán, xem `collection.render`, `collection.render_ms` và `collection.limited_content`. [Điều kiện, giới hạn và kiểm thử](docs/V33.md#dựng-dom-có-điều-kiện).

### Quyền riêng tư và kết nối mạng

Máy chạy ứng dụng truy vấn DNS, gửi tên miền đăng ký đến dịch vụ RDAP và có thể gửi đường dẫn cùng tham số đến website HTTPS đích. Ứng dụng tải HTML qua IPv4 công khai, trên cổng mặc định, theo tối đa hai lần chuyển hướng trong cùng miền đăng ký. Khi cần dựng DOM, backend có thể tải thêm tệp JavaScript. Trình duyệt dùng phiên mới, không dùng cookie đăng nhập cá nhân. Các trang phụ thuộc API, tài nguyên khác nguồn hoặc đăng nhập có thể hiển thị thiếu. Địa chỉ HTTP chỉ được phân tích qua URL và dữ liệu mạng.

Mỗi kết quả trên giao diện được tự động lưu vào SQLite tại `~/.phishshield/history.sqlite3`. Có thể đổi vị trí bằng biến môi trường `PHISHSHIELD_DB`. Bản ghi chứa tên máy chủ, thời điểm UTC, cấu hình, điểm và nhãn nếu có. Lịch sử không lưu đường dẫn đầy đủ, tham số truy vấn hay nội dung trang. Cookie HttpOnly phân tách lịch sử theo trình duyệt. Dữ liệu quá 30 ngày được dọn khi truy cập cơ sở dữ liệu. Muốn xóa ngay, hãy xóa lịch sử trong ứng dụng trước khi xóa cookie.

## Phương pháp phân tích

Lược đồ nghiên cứu bao gồm 66 thuộc tính, trong đó có 19 thuộc tính URL, 28 thuộc tính HTML/DOM và 19 thuộc tính đăng ký tên miền và DNS. RDAP cung cấp thông tin đăng ký tương ứng với nhóm WHOIS. Mô hình chính sử dụng 37 thuộc tính đã chọn, gồm 4 thuộc tính tên miền, 19 thuộc tính HTML và 14 thuộc tính mạng.

Các cấu hình dưới đây đều thuộc V3.2. Hệ thống tự chọn theo dữ liệu thu được.

| Dữ liệu đủ điều kiện | Cấu hình | Thuật toán | Số thuộc tính |
|---|---|---|---:|
| URL, HTML và mạng | `main` | XGBoost | 37 |
| URL và mạng | `network` | LightGBM | 18 |
| URL và HTML | `page` | XGBoost | 23 |
| Chỉ URL | Chưa đủ dữ liệu | Không chấm điểm | — |

Nhóm mạng đủ điều kiện khi có tuổi tên miền hoặc ít nhất một địa chỉ IPv4/IPv6. Một số trường mạng có thể thiếu và được điền bằng trung vị học từ tập huấn luyện. Giao diện chỉ giải thích các giá trị quan sát được. Mỗi cấu hình có ngưỡng riêng. Điểm của hai cấu hình không thể so sánh trực tiếp như cùng một phép đo.

Các mô hình loại bỏ `NoOfExternalRef` và không dùng độ dài đường dẫn con làm đầu vào trực tiếp. Hai trang cùng tên miền vẫn có thể nhận kết quả khác nhau do nội dung HTML hoặc dữ liệu mạng khác nhau.

## Đánh giá thực nghiệm

Từ 235.795 dòng của PhiUSIIL bổ sung WHOIS/DNS, quy trình giữ 235.370 URL phân biệt. Sau khi loại miền hồi quy và lọc theo tín hiệu mạng, 194.936 mẫu được chia theo miền đăng ký thành các tập huấn luyện, chọn cấu hình, hiệu chỉnh, chọn ngưỡng và kiểm thử.

Kết quả của cấu hình `main` trên **30.077 mẫu kiểm thử lịch sử có tín hiệu mạng**, gồm 4.207 mẫu giả mạo và 25.870 mẫu hợp pháp.

| Độ chính xác tổng thể | Precision | Recall | F1 lớp giả mạo | Tỷ lệ báo nhầm |
|---:|---:|---:|---:|---:|
| 99,52% | 98,31% | 98,24% | 98,28% | 0,27% |

Các chỉ số trên chỉ mô tả tập kiểm thử đã chọn. Dữ liệu lịch sử thiếu phản hồi HTML và RDAP/DNS gốc thu đồng thời với nhãn. Khi phát lại tám trang hợp pháp từ dữ liệu lưu trước đây, hệ thống cảnh báo nhầm hai trang. Cần đánh giá độc lập trên dữ liệu thu trực tiếp để ước lượng hiệu quả thực tế. Xem [báo cáo đầy đủ](docs/V32.md), [độ phủ dữ liệu](results/v32/coverage.csv) và [kết quả đối chứng](results/v32/metrics.json).

## Chẩn đoán và kiểm thử

**Kiểm tra ngoại tuyến** — Chạy `py -3.14 run_v3.py --check` sau khi cài đặt. Kết quả mong đợi cho biết cả ba cấu hình có thể dự đoán và giải thích trên dữ liệu mẫu.

```text
OK | V3.2.0 | main 37 | network 18 | page 23 | TreeSHAP
```

**Kiểm tra trực tiếp** — Giữ ứng dụng chạy ở cổng 8310 và mở Terminal thứ hai tại thư mục gốc. Chạy `py -3.14 diagnose_v3.py` để kiểm tra tám trang chủ công khai. Công cụ tạo tệp `PhishShield_Diagnostic_*.json` và cập nhật sau từng trang. Xem `collection`, `configuration`, `inputs` và `error` để phân biệt lỗi kết nối, nguồn thiếu và lỗi dự đoán. Không cần chuyển hướng kết quả bằng dấu `>`.

**Kiểm thử tự động** — Sau khi cài đặt trên Windows, chạy các lệnh sau.

```powershell
.\.venv-v3-py314\Scripts\python.exe -m unittest discover -s tests
cd frontend
node --test
npm.cmd run lint
npm.cmd run build
```

## API cục bộ

[Tài liệu API tương tác](http://127.0.0.1:8310/docs) khả dụng khi ứng dụng đang chạy. Hai yêu cầu POST nhận cùng nội dung JSON `{"url":"https://example.org/"}`.

| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/health` | Kiểm tra mô hình và TreeSHAP ngoại tuyến |
| POST | `/api/history/check` | Phân tích đa nguồn và tự lưu kết quả cho giao diện |
| POST | `/api/v3/predict-url` | Phân tích đa nguồn phục vụ chẩn đoán, tách khỏi lịch sử trình duyệt |
| GET | `/api/history` | Đọc lịch sử theo cookie |
| DELETE | `/api/history` | Xóa lịch sử theo cookie |

## Các phiên bản trước

Theo mặc định, ứng dụng chỉ nạp V3.2. Tài liệu, kết quả và mô hình đối chứng cũ được lưu riêng để tái lập nghiên cứu.

| Phiên bản | Nội dung nghiên cứu |
|---|---|
| [V3.1](docs/V31.md) | Mô hình 39 thuộc tính URL, kiểm tra ảnh hưởng của đường dẫn con và hiệu chỉnh ngưỡng |
| [V3.0](docs/TASKS_14_24_V3.md) | Chuẩn hóa lược đồ, phân chia theo miền và xây dựng mô hình đối chứng URL |
| [V2](docs/REAL_WORLD_ERROR_ANALYSIS.md) | Đánh giá sai lệch giữa huấn luyện và suy luận, phân tích sự phụ thuộc vào số liên kết ngoài |
