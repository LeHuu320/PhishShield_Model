# Đối chiếu V3.1 và hợp đồng dữ liệu V3.2 (43–50)

V3.1 ở dd53e84 chỉ nạp 39 biến URL. Điểm 19,59% được xếp vào vùng xem xét do hai mốc 10,26% và 76,93%. Trên 2.000 URL ngoài, 946 cần xem xét. Mục tiêu của V3.2 là thử nghiệm mô hình chính ba nguồn, tách riêng chất lượng dữ liệu và điểm cảnh báo.

## Định nghĩa và lựa chọn

- [19 URL và 28 HTML gốc](FEATURE_SPECIFICATION_47_URL_HTML.md), [19 biến mạng gốc](FEATURE_SPECIFICATION_19_RDAP_DNS.md) ghi lại công thức cũ và những điểm chưa biết. [Bảng kiểm toán](../results/v32/audit66.csv) thống kê số giá trị quan sát, phân biệt, nhỏ nhất, lớn nhất, thiếu và cột được sử dụng của cả 66 thuộc tính.
- Đầu vào mới dùng [18 công thức URL](URL_FEATURES_V3.md) và một công thức thay thế CharContinuationRate. Bỏ giao thức và dấu / cuối, tính tổng độ dài chuỗi liên tiếp dài nhất của từng nhóm chữ ASCII, chữ số ASCII và ký tự còn lại, chia cho độ dài còn lại (mẫu số tối thiểu 1). Chỉ dùng để nghiên cứu. Không khẳng định khôi phục đúng công thức gốc. Hai mô hình mới chỉ lấy DomainLength, IsDomainIP, TLDLength và NoOfSubDomain vì các URL hợp pháp PhiUSIIL lệch về trang chủ. Mô hình URL dự phòng vẫn xét đường dẫn.
- [28 công thức HTML](HTML_FEATURES_V3.md) dùng HTML tĩnh, không chạy JavaScript. Bỏ 4 chỉ số kích thước và khớp tiêu đề, 2 biến chuyển hướng, 3 biến đếm tham chiếu kể cả NoOfExternalRef. Còn 19 biến. Không có trang thì toàn bộ nhóm HTML thiếu, không gán 0.
- [19 công thức RDAP/DNS](RDAP_DNS_V3.md) dùng dữ liệu đăng ký từ RDAP và 6 loại bản ghi DNS. Hai cờ thành công và ba cờ tồn tại bản ghi chỉ dùng chẩn đoán. 14 cột còn lại được chọn. RDAP dùng miền đăng ký, DNS dùng hostname gốc. Nếu nguồn lịch sử có cờ thất bại, bỏ cả nhóm giá trị điền 0 của nguồn đó. Bỏ ngày cập nhật âm. TTL thiếu khác với TTL bằng 0.
- [Hàm ghép](../backend/app/services/feature_pipeline_v3.py) sinh Row.full 66 cột từ cùng quan sát, giữ hợp đồng 56 cột cũ cho các kiểm thử trước. [Lược đồ chọn cột](../backend/app/services/multisource_v3.py) cố định thứ tự cho huấn luyện và suy luận. Thiếu dữ liệu mạng hữu ích thì dùng page nếu có HTML hợp lệ, nếu không thì dùng URL. Có tuổi miền hoặc ít nhất một địa chỉ IP thì xét network, thêm HTML hợp lệ thì xét main. Chỉ điền trung vị huấn luyện cho giá trị thiếu trong các cấu hình đủ điều kiện.

## Giới hạn bằng chứng

Tập PhiUSIIL_Extended_WHOIS_DNS có 235.795 dòng. 98.241 dòng RDAP và 45.097 dòng DNS báo thất bại. Không có HTML và phản hồi RDAP/DNS gốc đồng thời với nhãn. Do đó đây là **thí nghiệm lịch sử**, tách khỏi quy trình kiểm chứng đồng thời của Task 14. Không ghép nội dung trang hiện tại với nhãn cũ. Chỉ có thể tính lại 18 cột URL từ chuỗi gốc. Đối chứng 66/65 cột giữ CharContinuationRate của CSV. Các biến HTML và mạng lịch sử có thể khác công thức mới. Biến tuổi miền và khả năng phân giải DNS có thể phản ánh thời gian thu sau khi trang bị gỡ.

Tái sử dụng chỉ mục tách miền của V3.0, loại URL trùng hoặc mâu thuẫn và toàn bộ miền của 8 ca hồi quy. Kiểm tra lại bằng miền đăng ký. Sau khi lọc còn 194.936 mẫu có tín hiệu mạng. [Độ phủ theo lớp](../results/v32/coverage.csv) là bắt buộc khi diễn giải kết quả. Tập test thiếu tín hiệu mạng có 4.962 phishing và 448 hợp pháp, nên chỉ báo cáo kết quả trên phần có mạng sẽ thiên lệch. Không cộng số miền giữa các nhóm vì một miền có thể có nhiều trạng thái. Không dùng kết quả thực nghiệm lịch sử để tuyên bố chất lượng triển khai.
