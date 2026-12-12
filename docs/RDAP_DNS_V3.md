# Task 12 – Chuẩn hóa RDAP và DNS cho V3

[Module dùng chung](../backend/app/services/rdap_dns_v3.py) nhận kết quả
đã thu thập tại một thời điểm, trả 19 đặc trưng và trạng thái từng nguồn.
Giữ 14 cột ứng viên. Ba cờ HasMXRecord, HasTXTRecord, HasCNAME và hai cờ
RDAPSuccess, DNSSuccess chỉ dùng đối chiếu. Cùng 18 cột URL và 24 cột HTML
của Task 10–11, tổng hiện có 56 ứng viên. Chưa chọn mô hình triển khai.

## Kiểm tra dữ liệu lịch sử

[Thống kê Train V2](../results/rdap_dns_v3/train_v2.csv) theo đúng phân chia
của Task 04, đếm theo dòng, không phải số tên miền duy nhất.

| Chỉ số | Phishing | Hợp pháp |
|---|---:|---:|
| Số dòng | 60.567 | 80.910 |
| RDAPSuccess = 0 | 33.134 | 25.364 |
| DNSSuccess = 0, cả sáu số đếm bằng 0 | 24.856 | 2.384 |
| DNSSuccess = 1, cả sáu số đếm bằng 0 | 173 | 129 |
| Tuổi cập nhật âm | 4.597 | 763 |
| Thời hạn còn lại âm | 175 | 131 |

Cả 27.240 dòng có DNSSuccess = 0 đều ghi sáu số đếm bằng 0. Thêm 302
dòng có cùng sáu số 0 dù ít nhất một truy vấn phản hồi hợp lệ. Không thể
khôi phục trạng thái từng loại bản ghi từ CSV. Không tự đổi các số 0 cũ
thành giá trị thiếu hay gán kết quả tra cứu mới cho nhãn lịch sử.

Tỷ lệ DNSSuccess = 0 giữa hai lớp là 41,04% và 2,95%. Đây là liên hệ trong
dữ liệu, chưa xác định nguyên nhân. Cần đánh giá riêng theo thời điểm và
mức độ đầy đủ vì mô hình vẫn có thể học từ mẫu thiếu sau khi bỏ cờ.
Ba cờ MX, TXT, CNAME không có dòng nào khác phép kiểm tra số đếm tương
ứng lớn hơn 0. Giữ số đếm để giảm trùng lặp.

## Quy ước RDAP

- Dùng miền đăng ký theo PSL ngoại tuyến của tldextract 5.4.0, không gồm
  hậu tố private, chuẩn hóa IDNA và bỏ dấu chấm cuối. DNS dùng hostname
  thực, kể cả www. IP không áp dụng cả hai. Host không xác định được miền
  đăng ký vẫn có thể có quan sát DNS.
- RDAPSuccess bằng 1 khi có đối tượng domain khớp ldhName hoặc unicodeName
  với miền đăng ký. Nếu thiếu phản hồi, sai đối tượng, lệch miền hoặc không
  áp dụng, bảy giá trị còn lại để trống. Chỉ đưa phản hồi RDAP thành công
  vào trường rdap. Truy vấn lỗi dùng null. Trạng thái unavailable không
  phân biệt lỗi HTTP và timeout khi nguồn không cung cấp thông tin đó.
- Mọi mốc cần múi giờ, chuyển về UTC, lấy phần ngày theo timedelta.days.
  DomainAgeDays tính từ registration sớm nhất tới thời điểm quan sát.
  DomainUpdatedAgeDays dùng last changed mới nhất đã xảy ra, không dùng
  last update of RDAP database. Bỏ ngày đăng ký hoặc cập nhật tương lai.
  DomainExpirationDays lấy expiration hoặc expiry muộn nhất trừ thời điểm
  quan sát. Giữ số âm khi hết hạn. Bỏ ngày cập nhật hoặc hết hạn trước
  đăng ký. Không tự suy đoán mốc thiếu hoặc cắt ngưỡng theo nhãn.
- HasRegistrar xét role registrar trong entities cấp đầu. RDAPNameServerCount
  đếm ldhName phân biệt sau chuẩn hóa. DomainStatusCount đếm chuỗi trạng thái
  phân biệt, bỏ khoảng trắng biên và không phân biệt hoa thường. Danh sách
  rỗng cho 0, thiếu danh sách để trống. HasDNSSEC chỉ nhận boolean từ
  secureDNS.delegationSigned. Không đồng nhất thiếu với false.

## Quy ước DNS

| Loại | Cột số đếm | Cờ suy ra nếu có số đếm |
|---|---|---|
| A | NumberOfIPv4 | — |
| AAAA | NumberOfIPv6 | — |
| NS | DNSNameServerCount | — |
| MX | MXRecordCount | HasMXRecord |
| TXT | TXTRecordCount | HasTXTRecord |
| CNAME | CNAMERecordCount | HasCNAME |

Với ok, lấy số bản ghi trong câu trả lời. Với no_data (NoAnswer), số
đếm và cờ bằng 0. Với nxdomain, timeout, no_nameservers, error, invalid,
not_observed hoặc not_applicable, để trống số đếm và cờ. DNSSuccess bằng
1 khi ít nhất một loại là ok hoặc no_data. AverageTTL lấy trung bình
các TTL nguyên không âm đã quan sát, mỗi tập bản ghi có trọng số ngang
nhau. TTL bằng 0 hợp lệ. Không có TTL hợp lệ thì để trống.

## Dùng chung cho Backend và huấn luyện

Hàm from_responses nhận URL, thời điểm quan sát, đối tượng RDAP và ánh xạ
loại DNS tới câu trả lời hoặc ngoại lệ dnspython. Dùng trước khi Backend
V2 rút gọn kết quả thành số đếm. Hàm dns_record chỉ giữ trạng thái, số
đếm và TTL. Hàm extract_rdap_dns_v3 xử lý cùng dữ liệu đã lưu ngoại tuyến.
Không cần truy vấn mạng khi chạy thử. Không lưu phản hồi chứa thông tin
liên hệ. Không dùng mã bản ghi, thời gian hay trạng thái làm đặc trưng.

[Ví dụ JSONL](../tests/fixtures/rdap_dns_v3.jsonl) là bốn tình huống giả
lập có đầy đủ phản hồi, thiếu một phần, lỗi và địa chỉ IP. Mỗi dòng có
case duy nhất, url, utc và các trường rdap, records nếu có. Giữ lại các
trường RDAP cần cho công thức, không kèm dữ liệu cá nhân. Chạy từ gốc repo
sau khi cài requirements.txt.

```bash
python analysis/rdap_dns_v3.py
python analysis/rdap_dns_v3.py --source observations.jsonl --output /tmp/network_v3
OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 python -m unittest discover -s tests
```

Lệnh đầu tái tạo [19 cột và trạng thái](../results/rdap_dns_v3/observations.csv),
[14 ứng viên](../results/rdap_dns_v3/candidates.csv) trên dữ liệu giả lập
và thống kê Train V2 riêng. Lệnh hai dành cho tệp riêng theo cùng định dạng.
Chưa đo độ chính xác V3, chưa thay đổi API hoặc mô hình V2.
