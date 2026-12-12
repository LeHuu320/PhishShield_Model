# Task 11 – Chuẩn hóa HTML tĩnh cho V3

[Module dùng chung](../backend/app/services/html_features_v3.py) tính 28 giá trị.
Tạm giữ 24 cột ứng viên để thử nghiệm. Hai số đo dòng và hai điểm tiêu đề
chỉ dùng để phân tích. Quyết định này cần được kiểm định lại bằng dữ liệu có
nhãn hai lớp. Không thay pipeline V2 hoặc dùng vector V3 với mô hình cũ.

## Đối chiếu tám trang ngày 12/12/2026

Cả tám trang công khai trả HTML với HTTP 200. Mỗi cặp V2 và V3 dùng cùng
nội dung trong lượt này, không chạy JavaScript, không đăng nhập, không đọc
robots.txt. Khi phát lại phản hồi, 28 giá trị V3 của mỗi trang khớp giữa
hàm xử lý cho Backend và hàm xử lý ngoại tuyến. Đây là kiểm tra tính nhất
quán của hai luồng, chưa kiểm tra độ chính xác phân loại.

| Trang | Nội bộ V2 → V3 | Ngoài V2 → V3 | Rỗng V3 | Bỏ qua V3 |
|---|---:|---:|---:|---:|
| YouTube | 13 → 13 | 1 → 1 | 0 | 0 |
| ChatGPT | 0 → 0 | 0 → 0 | 0 | 0 |
| Dân trí | 722 → 713 | 11 → 11 | 0 | 9 |
| Đăng ký môn học TDMU | 0 → 0 | 0 → 0 | 0 | 0 |
| Google | 9 → 11 | 3 → 1 | 0 | 0 |
| Wikipedia | 0 → 359 | 382 → 23 | 4 | 0 |
| GitHub | 130 → 130 | 16 → 16 | 3 | 0 |
| TDMU | 248 → 248 | 12 → 12 | 37 | 0 |

Wikipedia có 359 liên kết được phân loại lại vì các tên miền phụ cùng
miền đăng ký. ChatGPT và trang đăng ký môn học TDMU vẫn có 0 liên kết
ngoài. Số 0 có thể xuất hiện trên trang hợp pháp. Cần so sánh mô hình
có và không có nhóm liên kết trên bộ dữ liệu mới.

Chỉ SHA-256 của TC004 và TC006 trùng Task 09. Không ghép giá trị mới
với các vector mạng hoặc nhãn lịch sử để huấn luyện. Repo lưu [thông tin
lần thu](../results/html_v3/snapshots.csv), [28 cột đối chứng](../results/html_v3/vectors.csv)
và [24 cột ứng viên](../results/html_v3/candidates.csv). Không lưu HTML,
cookie hay URL con. Không thể tái tạo nguyên bản HTML từ mã băm.

## Quy ước V3

- Dùng BeautifulSoup 4.15.0 với html.parser. Đầu vào là văn bản đã giải mã theo
  encoding của bản lưu. Dùng URL cuối. Với URL HTTP(S), so miền đăng ký
  theo PSL ngoại tuyến của tldextract 5.4.0, không gồm hậu tố private như
  Task 10. Với IP hoặc hậu tố chưa biết, so toàn host. Các khách hàng của
  cùng dịch vụ lưu trữ do đó có thể bị gộp chung.
- NoOfSelfRef, NoOfExternalRef và NoOfEmptyRef đếm từng thẻ a hoặc area,
  kể cả lặp. Thiếu href, chuỗi trắng hoặc # là rỗng. Phân giải đích theo
  base[href] đầu tiên nếu hợp lệ, mặc định theo URL cuối. So với miền
  trang cuối. Đích ngoài HTTP(S) hoặc không phân giải được ghi ở ignored_refs.
  HasSocialNet xét miền đích trong SOCIAL_HOSTS. HasExternalFormSubmit
  xét action của form, thiếu hoặc rỗng dùng chính trang hiện tại.
- NoOfURLRedirect đếm số bước HTTP, NoOfSelfRedirect đếm bước cùng miền.
  Lịch sử chưa biết cho hai giá trị thiếu, danh sách rỗng cho hai số 0.
- HasTitle yêu cầu title đầu tiên có văn bản. DomainTitleMatchScore lấy
  số token chung chia số token của nhãn miền đăng ký trước hậu tố.
  URLTitleMatchScore bổ sung token đường dẫn đã giải mã, bỏ query và
  fragment. Tách chữ và số theo Unicode NFC, casefold, bỏ token lặp.
  Tập nguồn rỗng cho điểm 0. Điểm nằm trong [0,1]. Khác biệt ngôn ngữ,
  dấu và cách tách từ có thể làm giảm điểm.
- LineOfCode và LargestLineLength đo số dòng và số ký tự dòng dài nhất
  sau khi đổi CRLF và CR thành LF, bỏ một LF cuối. Đây là hai chỉ báo
  nhạy với định dạng mã nguồn, không đưa vào 24 cột ứng viên.
- Robots, IsResponsive và HasDescription lần lượt xét meta robots,
  viewport và description có content không rỗng. HasFavicon xét link có
  href và token rel icon, apple-touch-icon hoặc mask-icon. NoOfCSS đếm
  style và link stylesheet có href. NoOfJS, NoOfImage và NoOfiFrame đếm
  script, img và iframe. NoOfPopup chỉ đếm mẫu window.open trong script.
- HasSubmitButton xét input submit/image và button mặc định hoặc submit.
  HasHiddenFields và HasPasswordField xét type của input. Bank, Pay, Crypto
  dùng từ khóa tiếng Anh kèm ranh giới từ trên văn bản trích xuất.
  HasCopyrightInfo xét ©, copyright hoặc all rights reserved. Các chỉ báo
  tĩnh này không xác minh thao tác người dùng hay nội dung sau khi chạy JS.

## Xử lý thiếu và cách chạy

Hàm observe_url_v3 dùng bộ tải hiện có. Nếu đã có kết quả từ _safe_fetch,
gọi from_response để tránh tải lại. Khi gặp fetch_error, http_error,
not_html, empty, no_tags, invalid_url hoặc invalid_history, trả trạng thái
riêng và 28 giá trị None. Giữ ô thiếu khi xuất CSV. Trạng thái ok chỉ cho
biết có HTML phân tích được, không xác nhận nội dung đầy đủ hay an toàn.

[Script ngoại tuyến](../analysis/html_v3.py) đọc mỗi cặp MA.html và MA.json.
Tên MA là mã bản ghi duy nhất. JSON chứa URL cuối, thời gian UTC, encoding,
mã HTTP, loại nội dung và lịch sử gồm các cặp URL trước và sau từng bước.

```json
{"url":"https://example.org/","utc":"2026-12-12T10:00:00Z","encoding":"utf-8","status":200,"content_type":"text/html","history":[]}
```

Từ thư mục gốc sau khi cài requirements.txt, thay SNAPSHOTS bằng đường dẫn
thư mục bản lưu. Lệnh đầu dùng cho tập bất kỳ, kể cả dòng có JSON nhưng
thiếu HTML. Lệnh thứ hai yêu cầu đúng TC001 đến TC008, không chuyển hướng.
Lệnh kiểm thử chạy độc lập với HTML gốc.

```bash
python analysis/html_v3.py SNAPSHOTS --export-only --output /tmp/html_train
python analysis/html_v3.py SNAPSHOTS --output /tmp/html_compare
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
```

Không dùng case, utc, status hay sha256 làm đầu vào mô hình. Dataset
PhiUSIIL trong repo thiếu HTML gốc cùng thời điểm gán nhãn. Chưa thể tính
lại toàn bộ nhóm HTML hoặc đo FP/FN V3 chỉ từ các cột số có sẵn.
