# PhishShield AI – Feature Specification & Audit (19 RDAP/DNS)

> Phạm vi: 8 thuộc tính RDAP + 11 thuộc tính DNS = 19 thuộc tính.
> Đối chiếu ba nguồn: notebook TrichXuatDacTrung_WHOIS_DNS.ipynb, Backend phishshield_feature_extractor.py, và các cột trong PhiUSIIL_Extended_WHOIS_DNS.csv.
> Kết luận: Backend nhìn chung giữ cùng logic tính toán với notebook thu thập ban đầu; các khác biệt vận hành và thời điểm truy vấn vẫn có thể tạo ra feature values khác nhau.

## 1. Kết luận điều hành

- Notebook và Backend có cùng 19 tên cột, cùng thứ tự: 8 RDAP rồi 11 DNS.
- Các phép tính RDAP/DNS cốt lõi trong Backend tương đối sát notebook gốc: tính tuổi theo event RDAP, đếm entity/name server/status, truy vấn A/AAAA/NS/MX/TXT/CNAME, tính TTL trung bình.
- **Parity theo công thức không đồng nghĩa parity theo giá trị**: dữ liệu RDAP/DNS thay đổi theo thời gian, DNS TTL biến thiên, dữ liệu RDAP có thể bị ẩn/thiếu, và kết quả phụ thuộc thời điểm, resolver, timeout, retry.
- Backend dùng Public Suffix List offline (suffix_list_urls=()), trong khi notebook dùng cấu hình tldextract mặc định. Hai môi trường có thể dùng phiên bản PSL khác nhau hoặc dữ liệu suffix khác nhau khi xác định registered domain.
- Khi DNS query lỗi, các trường số lượng được đặt 0 và DNSSuccess phản ánh trạng thái một phần. Vì vậy 0 có thể biểu thị “không có record” hoặc “không truy vấn thành công”; cần đọc kèm DNSSuccess.

## 2. Đặc tả 8 thuộc tính RDAP

| # | Tên cột | Công thức Backend | So với notebook | Lưu ý |
|---:|---|---|---|---|
| 1 | DomainAgeDays | (now_utc - registration_event_date).days | Cùng logic | Giá trị tăng theo thời gian; cần ghi thời điểm thu thập. |
| 2 | DomainUpdatedAgeDays | (now_utc - last_changed_or_last_update_date).days | Cùng logic | RDAP event có thể không cung cấp mốc cập nhật. |
| 3 | DomainExpirationDays | (expiration_event_date - now_utc).days | Cùng logic | Có thể âm nếu domain đã hết hạn; không ép về 0. |
| 4 | HasRegistrar | 1 nếu entity có role registrar | Cùng logic | RDAP server có thể ẩn entity hoặc không cung cấp role. |
| 5 | RDAPNameServerCount | len(nameservers) | Cùng logic | Cần thống nhất xử lý nameserver trùng/null. |
| 6 | DomainStatusCount | len(status) | Cùng logic | Đếm số status string được trả về, không đánh giá mức độ an toàn. |
| 7 | HasDNSSEC | 1 nếu secureDNS.delegationSigned is True | Cùng logic | Thiếu secureDNS không đồng nghĩa có cấu hình DNSSEC sai. |
| 8 | RDAPSuccess | 1 nếu nhận được payload dict HTTP 200 | Gần tương đương | Backend kiểm tra payload kiểu dict; notebook kiểm tra truthy data. |

### Registered domain và PSL

Notebook:
- Chuẩn hóa domain bằng strip, lowercase, bỏ dấu chấm cuối.
- Dùng tldextract.TLDExtract(include_psl_private_domains=False).
- Lấy top_domain_under_registry_suffix.
- Chuyển IDN sang punycode.

Backend:
- Dùng cùng nguyên tắc và cùng thuộc tính registered domain.
- Tạo extractor với suffix_list_urls=() để tránh tải PSL khi runtime.

**Rủi ro cần kiểm tra:** snapshot PSL và cấu hình offline có thể khác với môi trường notebook lúc thu thập. Cần pin phiên bản tldextract/PSL và tạo unit tests cho co.uk, com.au, private suffix, IDN và hostname chỉ có public suffix.

## 3. Đặc tả 11 thuộc tính DNS

| # | Tên cột | Công thức Backend | So với notebook | Lưu ý |
|---:|---|---|---|---|
| 1 | NumberOfIPv4 | Số record A trả về | Cùng logic | Số IP có thể thay đổi do load balancing/CDN. |
| 2 | NumberOfIPv6 | Số record AAAA trả về | Cùng logic | Không có AAAA không có nghĩa website độc hại. |
| 3 | DNSNameServerCount | Số record NS trả về | Cùng logic | Phụ thuộc resolver và delegation. |
| 4 | HasMXRecord | int(MXRecordCount > 0) | Cùng logic | MX không phải điều kiện bắt buộc của website. |
| 5 | MXRecordCount | Số record MX | Cùng logic | Có thể thay đổi khi quản trị mail. |
| 6 | HasTXTRecord | int(TXTRecordCount > 0) | Cùng logic | TXT có thể chứa SPF, DKIM, verification và nhiều nội dung khác. |
| 7 | TXTRecordCount | Số record TXT | Cùng logic | Một record TXT có thể có nhiều string segment; thư viện trả lời cần được giữ phiên bản. |
| 8 | HasCNAME | int(CNAMERecordCount > 0) | Cùng logic | DNS CNAME có quy tắc không thể đồng tồn tại với một số record khác ở cùng owner name. |
| 9 | CNAMERecordCount | Số record CNAME | Cùng logic | Kết quả phụ thuộc alias/flattening của DNS provider. |
| 10 | AverageTTL | Trung bình TTL của các rrset A, AAAA, NS, MX, TXT, CNAME có TTL | Cùng logic | Là trung bình TTL theo từng rrset được truy vấn, không phải trung bình từng record. |
| 11 | DNSSuccess | 1 nếu ít nhất một trong sáu truy vấn được coi là thành công | Cùng logic | Đây là cờ thành công một phần, không phải tất cả sáu truy vấn đều thành công. |

### Quy tắc xử lý DNS exception

Cả notebook và Backend có logic tương đương:
- Có answer: count = số record, lấy TTL nếu rrset tồn tại, success = True.
- NoAnswer: count = 0, TTL = None, success = True (resolver phản hồi hợp lệ nhưng không có loại record đó).
- NXDOMAIN, NoNameservers, timeout hoặc exception khác: count = 0, TTL = None, success = False.

**Hệ quả:** MXRecordCount=0 có thể do domain không có MX hoặc do query thất bại. Phải xem DNSSuccess và log truy vấn để phân biệt; không dùng count 0 đơn độc như bằng chứng phishing.

## 4. Khác biệt và rủi ro cần xử lý

### P0 – Feature values thay đổi theo thời gian

DomainAgeDays, DomainUpdatedAgeDays, DomainExpirationDays được tính theo thời điểm hiện tại. Dataset lưu giá trị tại thời điểm từng domain được thu thập; Backend tính lại tại thời điểm người dùng kiểm tra. Đây là drift tự nhiên nhưng có thể ảnh hưởng phân phối đầu vào. Cần:
- Ghi feature_extraction_timestamp và thời điểm truy vấn RDAP.
- Kiểm tra phân phối các feature tuổi domain giữa train và dữ liệu runtime.
- Đánh giá lại mô hình trên tập URL mới có nhãn.
- Không cố đóng băng tuổi domain về thời điểm cũ nếu mục tiêu là phát hiện real-time.

### P1 – PSL offline so với notebook

Pin phiên bản tldextract và nguồn PSL. Tạo test fixtures để bảo đảm registered domain nhất quán. Không cho phép mỗi máy tự cập nhật PSL không kiểm soát.

### P1 – IP literal

Backend bỏ qua RDAP/DNS khi hostname là IP literal; notebook cũ vẫn thử truy vấn RDAP sẽ trả None và có thể thử DNS query theo tên IP. Cần test riêng và xác định rõ quy tắc chuẩn hóa đầu vào.

### P1 – RDAP retry policy

Notebook retry 429/5xx và cả một số lỗi request; Backend retry 429/5xx và RequestException, nhưng không retry mọi lỗi payload. Đây là khác biệt vận hành, không nhất thiết sai; cần thống nhất timeout/retry budget để latency dự đoán ổn định.

### P1 – DNS failure và dữ liệu missing

Backend trả 0 cho record counts trong trường hợp query exception, cùng lúc DNSSuccess=0. Cách này giống notebook nhưng làm count 0 có hai ý nghĩa. Không tự đổi 0 thành None nếu chưa huấn luyện lại; thay đổi semantics sẽ làm lệch phân phối feature.

### P2 – TTL và cache

TTL có thể biến thiên giữa lần truy vấn do cache/authoritative server. Không kỳ vọng exact match giữa hai thời điểm khác nhau. Khi đánh giá parity cần dùng cùng timestamp/response snapshot hoặc so sánh trong tolerance.

## 5. Đề xuất kiểm chứng

1. Đối chiếu 19 tên cột và thứ tự với CSV (đã thấy các cột này trong header).
2. Dùng fixture RDAP JSON cố định để kiểm thử 8 feature RDAP, bao gồm event thiếu, timezone, entity không có registrar, secureDNS thiếu và domain hết hạn.
3. Dùng mock DNS resolver để kiểm thử A/AAAA/NS/MX/TXT/CNAME, NoAnswer, NXDOMAIN, timeout và NoNameservers.
4. Đóng băng thời gian (now_utc) trong unit test tuổi domain để kết quả xác định.
5. So sánh PSL/registered domain của notebook và Backend trên các suffix đa nhãn, IDN, private suffix.
6. Trên dữ liệu thật, báo cáo missingness và phân phối của 19 feature theo thời gian thu thập; không so exact TTL nếu không có snapshot.
7. Thêm logging metadata (không nhất thiết đưa vào model): RDAP success/status, DNS success theo từng loại record, query timestamp, timeout/retry, PSL version.

## 6. Tiêu chí chấp nhận

- 19 cột đúng tên, đúng thứ tự và đúng kiểu dữ liệu.
- Unit tests xác nhận logic RDAP/DNS và các trường hợp lỗi.
- Phiên bản PSL và dependency được pin.
- Missingness, query failure và timestamp được theo dõi rõ.
- Đánh giá drift trên URL mới trước khi triển khai mô hình.
- Không diễn giải DNSSEC, MX, TXT, CNAME hoặc số nameserver như tín hiệu kết luận độc lập về phishing.

## 7. Task 03 — Kiểm định toàn bộ CSV mở rộng

Từ thư mục gốc chạy `python backend/scripts/audit_rdap_dns.py` và
`python -m unittest discover -s tests`. Script đọc khai báo cột bằng AST,
không thực thi notebook, không truy vấn mạng. Tên và thứ tự cả 19 cột khớp
giữa notebook, Backend và CSV. [Mã băm và schema](../results/audit/rdap_dns_metadata.json).

### Kết quả theo nhãn

| Chỉ số trên từng dòng | Phishing (100.945) | Hợp pháp (134.850) |
|---|---:|---:|
| RDAPSuccess = 1 | 44,91% | 68,38% |
| DNSSuccess = 1 | 59,24% | 97,07% |
| Cả hai bằng 1 | 40,93% | 67,04% |
| Cả hai bằng 0 | 36,78% | 1,59% |
| RDAP thành công nhưng thiếu tuổi | 41 | 200 |
| DNS thành công nhưng cả sáu số đếm bằng 0 | 288 | 210 |
| Trung vị tuổi miền có dữ liệu (ngày) | 3.507 | 7.210 |

[Bảng kiểm tra](../results/audit/rdap_dns_checks.csv) có hai đơn vị. Với
`row`, mỗi URL trong CSV được tính một lần. Với `domain`, mỗi Domain chuẩn hóa
được tính một lần trong từng nhóm, lấy dòng đầu cho phép so hostname. Không
gộp các tên miền con. Cả 220.086 Domain có đúng một vector RDAP/DNS mỗi miền.
54 miền có cả hai nhãn nên không cộng số miền giữa hai lớp. Có 36 dòng nhãn 0
khác nhau giữa Domain dùng để ghép và hostname phân tích từ URL. Cần kiểm tra
từng URL trước khi thay nhãn hoặc khóa ghép ở Task 04.

Khi tính theo miền, hai cờ cùng bằng 0 ở 32.528/85.290 miền phishing (38,14%)
và 2.141/134.850 miền hợp pháp (1,59%). Chênh lệch vẫn lớn sau khi giảm ảnh hưởng
của URL lặp. Ở Task 08, so sánh có và không có RDAP/DNS, báo cáo riêng từng
tổ hợp cờ. Bỏ hai cờ vẫn có thể để lại thông tin tương tự qua giá trị thiếu và
các số đếm bằng 0.

### Dữ liệu thiếu và đối chiếu mã

- [Phân phối](../results/audit/rdap_dns_quality.csv) tính trên các giá trị có dữ liệu.
  [Tỷ lệ thiếu](../results/audit/rdap_dns_missing_analysis.csv) dùng mẫu số
  `rows` trong từng nhóm nhãn và trạng thái. Thiếu 98.482 DomainAgeDays,
  98.289 DomainUpdatedAgeDays, 100.647 DomainExpirationDays và 45.595 AverageTTL.
  15 cột khác không có ô trống nhưng có thể mang số 0 mặc định.
- Cả hai phía dùng sự kiện hợp lệ đầu tiên và thời điểm UTC hiện tại. Sự kiện
  cập nhật cơ sở dữ liệu RDAP có thể được chọn thay cho lần đổi thông tin miền.
  Notebook coi từ điển rỗng là thất bại, Backend coi là thành công. Không thể
  đếm số lần gặp phản hồi này nếu không có phản hồi gốc.
- DNS dùng hostname, RDAP dùng miền đăng ký. Notebook có thể cập nhật PSL,
  Backend dùng bản đóng gói. Backend bỏ qua truy vấn DNS cho IP trực tiếp,
  notebook gọi hàm DNS với Domain. Kiểm thử dùng phản hồi giả lập.
- Cả hai tính NoAnswer là phản hồi thành công, timeout là thất bại. Chỉ cần
  một truy vấn thành công để bật DNSSuccess. Vì vậy 498 dòng thành công không
  có bản ghi vẫn thiếu TTL. Không thấy sai lệch giữa ba cờ MX/TXT/CNAME và
  số đếm, giữa sự hiện diện TTL và bản ghi, hoặc DNS thất bại nhưng có bản ghi.

### Giới hạn thời gian

Có 8.816 dòng DomainUpdatedAgeDays bằng −1. Phép lấy số ngày tròn có thể cho
−1 ngay cả khi mốc sự kiện chỉ nằm sau thời điểm tham chiếu vài giây.
DomainExpirationDays âm ở 535 dòng và vượt 36.525 ngày ở 3 dòng, tối đa
357.182 ngày. Giữ nguyên các giá trị để đối chứng. Cần kiểm tra mốc UTC và
loại sự kiện trước khi xử lý ngoại lệ.

CSV không lưu thời điểm thu thập từng phản hồi hay trạng thái từng loại DNS.
Không thể xác định mức sai lệch theo thời gian hoặc khẳng định website đã
ngừng hoạt động. Khi thu thập lại, lưu thời điểm quan sát URL và nhãn, thời
điểm RDAP/DNS, trạng thái từng truy vấn, phiên bản PSL và sự kiện được chọn.
