const format = n => n.toLocaleString('vi-VN', { maximumFractionDigits: 1 })
const has = item => n => n ? 'Trang có ' + item : 'PhishShield chưa thấy ' + item + ' trong phần trang đọc được'
const count = item => n => n ? 'PhishShield tìm thấy ' + format(n) + ' ' + item : has(item)(0)
const records = item => n => n ? 'Tra cứu được ' + format(n) + ' ' + item : 'Không tìm thấy ' + item
const age = n => n >= 730 ? 'khoảng ' + Math.floor(n / 365) + ' năm'
  : n >= 365 ? (n === 365 ? 'một năm' : 'hơn một năm')
  : n >= 60 ? 'khoảng ' + Math.round(n / 30) + ' tháng' : n ? n + ' ngày' : 'chưa đầy một ngày'

// Mỗi mục tách quan sát khỏi lời giải thích. Hướng tác động do TreeSHAP cung cấp.
const address = 'Hãy so sánh toàn bộ tên miền với địa chỉ chính thức, kể cả các chữ và dấu chấm.'
const layout = 'Những đoạn mã này có thể giúp hiển thị menu hoặc tải thêm nội dung. PhishShield chỉ đếm chúng mà không chạy thử.'
const network = 'Đây là thông tin về cách kết nối với website. Nó không xác nhận ai sở hữu website.'
const registration = 'Đây là thông tin đăng ký địa chỉ web. Chủ sở hữu hoặc nội dung trang có thể đã thay đổi.'
const topic = 'Từ ngữ này cho biết chủ đề của trang. Cả trang thật và trang giả đều có thể dùng những từ này.'
const form = 'Biểu mẫu cũng thường gặp trên trang hợp pháp. Hãy kiểm tra địa chỉ trước khi gửi thông tin.'

export const descriptions = {
  DomainLength: [n => 'Tên miền dài ' + n + ' ký tự', address],
  IsDomainIP: [n => n ? 'Đường dẫn dùng dãy số thay cho tên miền' : 'Đường dẫn dùng tên miền', address],
  TLDLength: [n => 'Đuôi tên miền dài ' + n + ' ký tự', 'Đây là phần cuối của tên miền, chẳng hạn như .com hoặc .edu.vn.'],
  NoOfSubDomain: [n => n ? 'Địa chỉ có ' + n + ' cấp tên miền phụ' : 'Địa chỉ không có tên miền phụ', 'Ví dụ, trong mail.example.org, “mail” là phần phụ. Hãy kiểm tra cả phần tên miền chính phía sau.'],
  HasTitle: [has('tiêu đề'), 'Tiêu đề là dòng chữ trên thẻ trình duyệt. Trang giả cũng có thể sao chép tiêu đề của trang thật.'],
  HasFavicon: [has('biểu tượng trên thẻ trình duyệt'), 'Biểu tượng quen thuộc có thể bị sao chép. Hãy đối chiếu cả địa chỉ web.'],
  Robots: [has('chỉ dẫn cho công cụ tìm kiếm'), 'Chủ trang dùng chỉ dẫn này để yêu cầu công cụ tìm kiếm hiển thị hoặc ẩn trang.'],
  IsResponsive: [has('thiết lập hiển thị trên điện thoại'), 'Thiết lập này giúp trang vừa với màn hình nhỏ.'],
  HasDescription: [has('đoạn giới thiệu cho công cụ tìm kiếm'), 'Đoạn giới thiệu này có thể xuất hiện dưới tên trang trong kết quả tìm kiếm.'],
  NoOfPopup: [count('lệnh mở cửa sổ mới'), 'Đây là khả năng mở thêm cửa sổ. PhishShield không chạy các lệnh đó.'],
  NoOfiFrame: [count('khung nhúng nội dung'), 'Khung nhúng có thể hiển thị video, bản đồ hoặc một trang khác ngay trên trang này.'],
  HasExternalFormSubmit: [has('biểu mẫu gửi thông tin đến tên miền khác'), 'Nơi nhận thông tin có thể là dịch vụ bên ngoài. Hãy kiểm tra nơi nhận trước khi gửi.'],
  HasSocialNet: [has('liên kết đến mạng xã hội'), 'Liên kết mạng xã hội có thể bị sao chép và không xác nhận danh tính chủ trang.'],
  HasSubmitButton: [has('nút gửi thông tin'), form],
  HasHiddenFields: [has('ô dữ liệu ẩn trong biểu mẫu'), 'Trang web thường dùng ô ẩn để gửi kèm thông tin như mã đơn hàng.'],
  HasPasswordField: [has('ô nhập mật khẩu'), 'Cả trang đăng nhập thật và trang giả đều có thể yêu cầu mật khẩu. Hãy mở ứng dụng chính thức nếu bạn chưa chắc về đường dẫn.'],
  Bank: [has('từ ngữ liên quan đến ngân hàng'), topic],
  Pay: [has('từ ngữ liên quan đến thanh toán'), topic],
  Crypto: [has('từ ngữ liên quan đến tiền mã hóa'), topic],
  HasCopyrightInfo: [has('dòng thông báo bản quyền'), 'Dòng bản quyền thường nằm ở cuối trang và có thể bị sao chép.'],
  NoOfImage: [count('hình ảnh'), 'PhishShield chỉ đếm ảnh trong phần trang tải về ban đầu. Số ảnh bạn thấy khi mở trang có thể khác.'],
  NoOfCSS: [count('phần định dạng giao diện'), 'Các phần này quy định màu sắc, kiểu chữ và bố cục của trang.'],
  NoOfJS: [count('đoạn mã giúp trang tương tác với người dùng'), layout],
  DomainAgeDays: [n => 'Tên miền đã được đăng ký ' + age(n), 'Đây là tuổi của địa chỉ web. Nội dung hiện tại có thể mới hơn nhiều.'],
  DomainUpdatedAgeDays: [n => 'Hồ sơ tên miền được cập nhật cách đây ' + age(n), 'Ngày cập nhật hồ sơ có thể khác ngày sửa nội dung trang.'],
  DomainExpirationDays: [n => n < 0 ? 'Ngày hết hạn trong hồ sơ tên miền đã qua' : 'Tên miền còn ' + age(n) + ' đến ngày hết hạn', 'Mốc này áp dụng cho việc đăng ký tên miền. Chủ trang có thể tiếp tục gia hạn.'],
  HasRegistrar: [n => n ? 'Hồ sơ có ghi đơn vị đăng ký tên miền' : 'Hồ sơ không ghi đơn vị đăng ký tên miền', 'Đây là đơn vị cung cấp dịch vụ đăng ký. Người vận hành website có thể là bên khác.'],
  RDAPNameServerCount: [n => 'Hồ sơ ghi nhận ' + n + ' máy chủ quản lý tên miền', network],
  DomainStatusCount: [n => 'Hồ sơ tên miền có ' + n + ' trạng thái đăng ký', registration],
  HasDNSSEC: [n => n ? 'Hồ sơ có ghi nhận chữ ký số của dữ liệu tên miền' : 'Hồ sơ không ghi nhận chữ ký số của dữ liệu tên miền', 'Chữ ký này giúp kiểm tra thông tin định tuyến tới website, không xác thực nội dung trang.'],
  NumberOfIPv4: [records('địa chỉ mạng dạng IPv4'), network],
  NumberOfIPv6: [records('địa chỉ mạng dạng IPv6'), network],
  DNSNameServerCount: [records('máy chủ quản lý tên miền'), network],
  MXRecordCount: [records('chỉ dẫn nhận email cho tên miền'), 'Thông tin này cho biết email gửi tới tên miền sẽ được chuyển đi đâu.'],
  TXTRecordCount: [records('mục thông tin dạng văn bản của tên miền'), 'Chủ tên miền có thể dùng các mục này để xác minh quyền quản lý hoặc thiết lập email.'],
  CNAMERecordCount: [records('tên thay thế cho địa chỉ web'), 'Nhiều website dùng tên thay thế để kết nối với dịch vụ lưu trữ.'],
  AverageTTL: [n => 'Thông tin kết nối được lưu tạm trung bình ' + (n >= 60 ? format(n/60) + ' phút' : format(n) + ' giây'), 'Đây là thời gian máy tính có thể dùng lại địa chỉ mạng trước khi tra cứu lại.'],
}

export function factors(items = []) {
  const rows = []
  // API trả các yếu tố theo độ lớn tuyệt đối của đóng góp, từ cao xuống thấp.
  for (const { feature, direction, observed, imputed } of items) {
    if (imputed || !Number.isFinite(observed) || !Object.hasOwn(descriptions, feature)) continue
    if (!['phishing', 'legitimate'].includes(direction)) continue
    const [describe, context] = descriptions[feature]
    rows.push({ feature, direction, observation: describe(observed) + '.', context })
  }
  // Nếu có cả hai hướng, giữ yếu tố nổi bật nhất của mỗi hướng.
  const opposite = rows.find(row => row.direction !== rows[0].direction)
  const highlights = opposite ? [rows[0], opposite] : rows.slice(0, 2)
  return { highlights, remaining: rows.filter(row => !highlights.includes(row)) }
}
