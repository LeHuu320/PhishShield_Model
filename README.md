# PhishShield AI V3.4

PhishShield AI hỗ trợ nhận diện website có dấu hiệu giả mạo. Khi người dùng gửi một đường dẫn công khai, ứng dụng phân tích địa chỉ web, nội dung HTML/DOM và thông tin đăng ký tên miền cùng các bản ghi DNS. Kết quả gồm mức cảnh báo, điểm rủi ro, nguồn đã sử dụng và các yếu tố ảnh hưởng đến dự đoán.

**Phạm vi sử dụng** — Ứng dụng chạy trên máy cá nhân. Điểm rủi ro hỗ trợ người dùng ra quyết định. Điểm thấp không bảo đảm website an toàn.

[Hướng dẫn sử dụng](docs/USER_GUIDE.md) · [Phương pháp và kết quả](docs/V33.md) · [Định nghĩa đặc trưng](docs/AUDIT_V32.md)

## Tải và cài đặt

### 1. Chuẩn bị môi trường

Cài [Python 3.14.2](https://www.python.org/downloads/release/python-3142/) 64-bit và [Node.js 24](https://nodejs.org/) kèm npm. Có thể dùng Python 3.12 với môi trường riêng. [Git](https://git-scm.com/downloads) cần thiết khi tải bằng dòng lệnh. Nếu dùng [VS Code](https://code.visualstudio.com/), mở lại Terminal sau khi cài đặt.

Kiểm tra trên Windows PowerShell.

```powershell
py -3.14 --version
node --version
npm.cmd --version
```

### 2. Lấy mã nguồn

**Tải trực tiếp** — [Tải PhishShield AI V3.4 dạng ZIP](https://github.com/LeHuu320/PhishShield_Model/archive/refs/heads/main.zip). Giải nén, chọn **File → Open Folder** trong VS Code và mở thư mục chứa `run_v3.py`.

**Tải bằng Git** — Mở PowerShell trong thư mục cha và chạy hai lệnh sau.

```powershell
git clone --depth 1 --branch main https://github.com/LeHuu320/PhishShield_Model.git PhishShield-V33-Main
cd PhishShield-V33-Main
```

### 2a. Cập nhật từ phiên bản cũ

Dừng ứng dụng bằng **Ctrl+C**. Nếu đang ở nhánh `main` và `git status` cho biết thư mục làm việc sạch, chạy `git pull --ff-only origin main`. Nếu trước đó chỉ tải nhánh đối chiếu hoặc đang có thay đổi cục bộ, dùng lệnh tải ở trên với một thư mục mới. Lịch sử mặc định nằm ngoài thư mục dự án. Dùng lại cùng tài khoản hệ điều hành, trình duyệt và địa chỉ máy chủ để đọc các lượt đã lưu.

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

Đối với HTML qua HTTPS, backend chờ tối đa 5 giây để kết nối và tối đa 7 giây giữa các lần đọc dữ liệu. Toàn bộ lượt thu thập có hạn chờ chung 15 giây, kể cả DNS và chuyển hướng. Khi kết nối bị gián đoạn hoặc hết thời gian kết nối hay đọc HTML, hệ thống tự thử lại một lần nếu còn ít nhất 1 giây. Hệ thống không tự thử lại khi gặp lỗi chứng thư HTTPS hoặc nhận mã lỗi HTTP như 403, 404 và 429. Hạn chờ của API là 35 giây, của giao diện và công cụ chẩn đoán là 40 giây. Trang phản hồi sớm được xử lý ngay. Nếu yêu cầu HTML hết thời gian chờ, xem `collection.html` trong báo cáo chẩn đoán. Trang đã trả HTML nhưng còn phụ thuộc JavaScript có thể có `collection.limited_content` bằng `true` dù tải thành công.

### Dựng DOM khi cần

Chạy `py -3.14 run_v3.py --setup` để cài Playwright, tải Chromium và biên dịch giao diện. Nếu không tải được Chromium, ứng dụng trên Windows sẽ thử Edge hoặc Chrome đã cài. Có thể chỉ định đường dẫn tuyệt đối tới trình duyệt Chromium tin cậy bằng biến môi trường `PHISHSHIELD_CHROMIUM`. Kiểm tra bằng `py -3.14 run_v3.py --check`. Dòng `OK | DOM | Chromium | ngoại tuyến` xác nhận một trang mẫu nội bộ đã chạy JavaScript thành công.

Khi HTML ban đầu rất ít nội dung và có script, hệ thống thử dựng lại trang trong một tiến trình trình duyệt riêng. Phần sau dấu # được giữ cho trình duyệt xử lý. Backend chỉ tải trước các tệp JavaScript cùng nguồn được khai báo trực tiếp. Trình duyệt phát lại chúng ngoại tuyến, đợi nội dung ổn định tối đa 6,5 giây sau khi tài liệu sẵn sàng rồi đóng. Trang có đủ nội dung được xử lý ngay. Nếu không có thêm nội dung sử dụng được, hệ thống giữ quan sát ban đầu. Dự đoán và giải thích đều sử dụng cùng một quan sát.

Khi dòng **Nguồn đã dùng** ghi **nội dung sau khi trang tải thêm**, hệ thống đã dùng DOM mới. Trong JSON chẩn đoán, xem `collection.render`, `collection.render_ms` và `collection.limited_content`. [Điều kiện, giới hạn và kiểm thử](docs/V33.md#dựng-dom-có-điều-kiện).

### Quyền riêng tư và kết nối mạng

Máy chạy ứng dụng truy vấn DNS, gửi tên miền đăng ký đến dịch vụ RDAP và có thể gửi đường dẫn cùng tham số đến website HTTPS đích. Ứng dụng tải HTML qua IPv4 công khai, trên cổng mặc định, theo tối đa hai lần chuyển hướng trong cùng miền đăng ký. Khi cần dựng DOM, backend có thể tải thêm tệp JavaScript. Trình duyệt dùng phiên mới, không dùng cookie đăng nhập cá nhân. Các trang phụ thuộc API, tài nguyên khác nguồn hoặc đăng nhập có thể hiển thị thiếu. Địa chỉ HTTP không có HTML đủ điều kiện để chấm điểm.

Mỗi kết quả trên giao diện được tự động lưu vào SQLite tại `~/.phishshield/history.sqlite3`. Có thể đổi vị trí bằng biến môi trường `PHISHSHIELD_DB`. Bản ghi chứa tên máy chủ, thời điểm UTC, cấu hình, điểm và nhãn nếu có. Lịch sử không lưu đường dẫn đầy đủ, tham số truy vấn hay nội dung trang. Cookie HttpOnly phân tách lịch sử theo trình duyệt. Dữ liệu quá 30 ngày được dọn khi truy cập cơ sở dữ liệu. Muốn xóa ngay, hãy xóa lịch sử trong ứng dụng trước khi xóa cookie.

## Phương pháp phân tích

Lược đồ nghiên cứu bao gồm 66 thuộc tính, trong đó có 19 thuộc tính URL, 28 thuộc tính HTML/DOM và 19 thuộc tính đăng ký tên miền và DNS. RDAP cung cấp thông tin đăng ký tương ứng với nhóm WHOIS. Mô hình chính sử dụng 37 thuộc tính đã chọn, gồm 4 thuộc tính tên miền, 19 thuộc tính HTML và 14 thuộc tính mạng.

Ứng dụng luôn thử thu thập cả ba nhóm. Mỗi lượt có một kết quả. PhishShield AI V3.4 giữ nguyên trọng số và ngưỡng cảnh báo của mô hình V3.3. Hai mô hình LightGBM sử dụng [danh mục đặc trưng và ngưỡng đã hiệu chỉnh](backend/models/v3/registry.json).

| Dữ liệu sử dụng | Cấu hình | Số thuộc tính | Ngưỡng quyết định gần đúng |
|---|---|---:|---|
| Tên miền trong URL, HTML/DOM và RDAP hoặc DNS đủ điều kiện | Main | 37 | Cảnh báo từ 48,21% |
| Tên miền trong URL và HTML/DOM khi thiếu dữ liệu mạng | Page | 9 | Cần xác minh từ 42,01%, cảnh báo từ 52,66% |
| Không có HTML hợp lệ, kể cả khi có DNS | Chưa thể kiểm tra đường dẫn | — | Không trả điểm |

Page sử dụng 4 thuộc tính tên miền cùng số ảnh, số script, số iframe, sự hiện diện của tiêu đề và ô mật khẩu. Khi dùng Page, hãy kiểm tra thêm địa chỉ qua kênh chính thức.

Nhóm mạng đủ điều kiện khi có tuổi tên miền hoặc ít nhất một địa chỉ IPv4/IPv6. Một số trường mạng có thể thiếu và được điền bằng trung vị học từ tập huấn luyện. Giao diện chỉ giải thích các giá trị quan sát được. Mỗi cấu hình có ngưỡng riêng. Điểm của hai cấu hình không thể so sánh trực tiếp như cùng một phép đo.

Các mô hình loại bỏ `NoOfExternalRef` và không dùng độ dài đường dẫn con làm đầu vào trực tiếp. Hai trang cùng tên miền vẫn có thể nhận kết quả khác nhau do nội dung HTML hoặc dữ liệu mạng khác nhau.

## Đánh giá thực nghiệm

Từ 235.795 dòng của PhiUSIIL bổ sung WHOIS/DNS, quy trình giữ 235.370 URL phân biệt. Sau khi loại miền hồi quy và lọc theo tín hiệu mạng, 194.936 mẫu được chia theo miền đăng ký thành các tập huấn luyện, chọn cấu hình, hiệu chỉnh, chọn ngưỡng và kiểm thử.

Kết quả của cấu hình `main` trên **30.077 mẫu kiểm thử lịch sử có tín hiệu mạng**, gồm 4.207 mẫu giả mạo và 25.870 mẫu hợp pháp.

| Độ chính xác tổng thể | Precision | Recall | F1 lớp giả mạo | Tỷ lệ báo nhầm |
|---:|---:|---:|---:|---:|
| 99,59% | 98,83% | 98,24% | 98,53% | 0,19% |

Trên cùng tập lịch sử, số cảnh báo nhầm giảm từ 71 xuống 49 so với V3.2, số mẫu giả mạo bị bỏ sót vẫn là 74. Tập này đã được dùng trong quá trình phân tích lỗi. Chưa có tập kiểm thử độc lập thu đồng thời cả ba nguồn để ước lượng hiệu quả của Main trong thực tế.

Trên **2.330 miền tách khỏi huấn luyện** từ nguồn bổ sung, Page phát hiện 133 trong 220 mẫu giả mạo (recall 60,45%), cảnh báo nhầm 173 trong 2.110 mẫu hợp pháp (8,20%). Nguồn này cũng cung cấp các miền khác cho huấn luyện Page. Hai tập kiểm thử có thành phần khác nhau. Xem [thiết kế thí nghiệm](docs/V33.md) và [bảng kết quả](results/v33/comparison.csv).

## Chẩn đoán và kiểm thử

**Kiểm tra ngoại tuyến** — Chạy `py -3.14 run_v3.py --check` sau khi cài đặt. Kết quả mong đợi cho biết cả hai cấu hình có thể dự đoán và giải thích trên dữ liệu mẫu.

```text
OK | V3.4.0 | main 37 | page 9 | TreeSHAP
OK | DOM | Chromium | ngoại tuyến
```

**Kiểm tra trực tiếp** — Giữ ứng dụng chạy ở cổng 8310 và mở Terminal thứ hai tại thư mục gốc. Chạy `py -3.14 diagnose_v3.py` để kiểm tra 10 trang chủ công khai, bắt đầu với Tiền Phong và Steam Community. Công cụ tạo tệp `PhishShield_Diagnostic_*.json` và cập nhật sau từng trang. Xem `collection`, `configuration`, `inputs` và `error` để phân biệt lỗi kết nối, nguồn thiếu và lỗi dự đoán. Không cần chuyển hướng kết quả bằng dấu `>`.

Khi chưa có điểm, xem `collection.html`. Trường `collection.html_attempts` cho biết số lần thử tải HTML (1 hoặc 2), bằng 0 nếu URL không dùng HTTPS và bằng `null` nếu không xác định được số lần thử khi kết thúc thu thập. Trình duyệt cá nhân và PhishShield có thể nhận phản hồi khác nhau. Ứng dụng không dùng phiên đăng nhập của người dùng.

| Mã trong báo cáo | Ý nghĩa |
|---|---|
| `dns_timeout`, `dns_not_found` | Hết thời gian tra cứu DNS hoặc tên miền không tồn tại |
| `http_404` | Máy chủ không tìm thấy trang được yêu cầu |
| `dns_error`, `connection_error`, `tls_error`, `timeout` | Không lấy được IPv4, lỗi kết nối, lỗi HTTPS hoặc hết thời gian chờ |
| `http_403`, `http_429`, `challenge` | Máy chủ từ chối, giới hạn truy cập hoặc yêu cầu xác minh |
| `too_large` | Dữ liệu truyền hoặc nội dung HTML sau giải nén vượt 1.500.000 byte |
| `unsupported_encoding`, `invalid_encoding` | Kiểu nén chưa hỗ trợ hoặc dữ liệu nén không hợp lệ. Bộ tải hỗ trợ HTML không nén, gzip và deflate |
| `redirect_blocked`, `redirect_limit` | Chuyển hướng không hợp lệ hoặc quá hai lần |
| `ok` | Đã trích xuất HTML. Xem thêm `collection.render` để biết trạng thái dựng DOM |

**Kiểm thử tự động** — Sau khi cài đặt trên Windows, chạy các lệnh sau.

```powershell
.\.venv-v3-py314\Scripts\python.exe -m unittest discover -s tests
cd frontend
node --test
npm.cmd run lint
npm.cmd run build
```

## API cục bộ

Trường `version` của `/api/health` và `app_version` của kết quả kiểm tra cho biết phiên bản ứng dụng (3.4.0). Trường `model_version` cho biết phiên bản mô hình (3.3.0). Lịch sử hiển thị phiên bản ứng dụng tại thời điểm kiểm tra và giữ nguyên nhãn của các lượt cũ.

[Tài liệu API tương tác](http://127.0.0.1:8310/docs) khả dụng khi ứng dụng đang chạy. Hai yêu cầu POST nhận cùng nội dung JSON `{"url":"https://example.org/"}`.

| Phương thức | Đường dẫn | Chức năng |
|---|---|---|
| GET | `/api/health` | Kiểm tra mô hình và TreeSHAP ngoại tuyến |
| POST | `/api/history/check` | Phân tích đa nguồn và tự lưu kết quả cho giao diện |
| POST | `/api/v3/predict-url` | Phân tích đa nguồn phục vụ chẩn đoán, tách khỏi lịch sử trình duyệt |
| GET | `/api/history` | Đọc lịch sử theo cookie |
| DELETE | `/api/history` | Xóa lịch sử theo cookie |

## Dữ liệu nghiên cứu và kết quả lưu trữ

Ứng dụng chỉ nạp Main và Page từ `backend/models/v3/`. Thư mục `results/v33/` chứa kết quả đánh giá hiện hành. Các tệp đối chứng và mã băm còn lại trong `results/` phục vụ huấn luyện, tái lập thí nghiệm hoặc kiểm thử ngoại tuyến.

Các báo cáo tự sinh và mô hình cũ đã gỡ vẫn có trong [bản lưu trước khi tinh giản](https://github.com/LeHuu320/PhishShield_Model/tree/d787acbbadd2c46a127ac23c896d2f053a8e8574). Để chạy lại toàn bộ thí nghiệm cũ, dùng lệnh sau trong bản sao Git có đầy đủ lịch sử. Git sẽ tạo thư mục riêng bên cạnh dự án hiện tại.

```powershell
git worktree add --detach ../PhishShield-archive d787acbbadd2c46a127ac23c896d2f053a8e8574
```

## Lịch sử thay đổi phiên bản

| Phiên bản | Thay đổi chính |
|---|---|
| V3.4.0 · hiện hành | Hỗ trợ HTML nén, thử lại một lần khi kết nối gặp lỗi tạm thời và thông báo nguyên nhân khi tải trang thất bại. Lịch sử ghi “Chưa có điểm” khi thiếu HTML hợp lệ. Tách phiên bản ứng dụng và mô hình, dọn tệp mẫu và báo cáo cũ. |
| [V3.3.0](docs/V33.md) | Dùng LightGBM cho Main và Page, bổ sung dữ liệu mô phỏng trang thiếu nội dung, dựng DOM có điều kiện và giải thích bằng TreeSHAP. Gỡ chế độ đối chiếu và cấu hình Network. |
| [V3.2](docs/V32.md) | Tích hợp URL, HTML/DOM, RDAP và DNS. Tự chọn Main, Network hoặc Page, loại số liên kết ngoài khỏi đầu vào và tự lưu lịch sử. Các gói cũ chỉ dùng để [tái lập nghiên cứu](results/v32/baseline). |
| [V3.1](docs/V31.md) | Mô hình 39 thuộc tính URL, kiểm tra ảnh hưởng của đường dẫn con và hiệu chỉnh ngưỡng |
| [V3.0](docs/TASKS_14_24_V3.md) | Chuẩn hóa lược đồ, phân chia theo miền và xây dựng mô hình đối chứng URL |
| [V2](docs/REAL_WORLD_ERROR_ANALYSIS.md) | Đánh giá sai lệch giữa huấn luyện và suy luận, phân tích sự phụ thuộc vào số liên kết ngoài |
