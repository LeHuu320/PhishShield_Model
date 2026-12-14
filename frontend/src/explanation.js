const format = n => n.toLocaleString('vi-VN', { maximumFractionDigits: 1 })
const has = item => n => n ? 'Trang có ' + item : 'Không tìm thấy ' + item + ' trên trang'
const count = item => n => n ? 'Trang có ' + format(n) + ' ' + item : 'Không tìm thấy ' + item + ' trên trang'
const records = item => n => n ? 'Tra cứu được ' + format(n) + ' ' + item : 'Không tìm thấy ' + item

// Chỉ diễn giải quan sát thực tế. Hướng tác động đến từ TreeSHAP của từng lần kiểm tra.
export const descriptions = {
  DomainLength: n => 'Tên miền có ' + format(n) + ' ký tự',
  IsDomainIP: n => n ? 'Đường dẫn dùng trực tiếp địa chỉ IP' : 'Đường dẫn sử dụng tên miền',
  TLDLength: n => 'Phần đuôi tên miền có ' + format(n) + ' ký tự',
  NoOfSubDomain: n => n ? 'Địa chỉ có ' + format(n) + ' cấp tên miền phụ' : 'Địa chỉ không có tên miền phụ',
  HasTitle: has('tiêu đề'),
  HasFavicon: has('biểu tượng trên thẻ trình duyệt'),
  Robots: has('chỉ dẫn cho công cụ tìm kiếm'),
  IsResponsive: has('thiết lập hiển thị theo kích thước màn hình'),
  HasDescription: has('đoạn mô tả ngắn cho công cụ tìm kiếm'),
  NoOfPopup: count('lệnh mở cửa sổ mới'),
  NoOfiFrame: count('khung nhúng nội dung'),
  HasExternalFormSubmit: has('biểu mẫu gửi dữ liệu sang tên miền khác'),
  HasSocialNet: has('liên kết đến mạng xã hội'),
  HasSubmitButton: has('nút gửi thông tin'),
  HasHiddenFields: has('trường dữ liệu ẩn trong biểu mẫu'),
  HasPasswordField: has('ô nhập mật khẩu'),
  Bank: has('từ khóa về ngân hàng'),
  Pay: has('từ khóa về thanh toán'),
  Crypto: has('từ khóa về tiền mã hóa'),
  HasCopyrightInfo: has('thông tin bản quyền'),
  NoOfImage: count('hình ảnh'),
  NoOfCSS: count('thành phần định dạng giao diện'),
  NoOfJS: count('đoạn mã điều khiển hoạt động của trang'),
  DomainAgeDays: n => n ? 'Tên miền được đăng ký cách đây ' + format(n) + ' ngày' : 'Tên miền được đăng ký chưa đầy một ngày',
  DomainUpdatedAgeDays: n => 'Thông tin tên miền được cập nhật lần cuối cách đây ' + format(n) + ' ngày',
  DomainExpirationDays: n => n < 0 ? 'Ngày hết hạn ghi trong hồ sơ đã qua' : 'Hồ sơ ghi nhận tên miền còn khoảng ' + format(n) + ' ngày đến hạn',
  HasRegistrar: n => n ? 'Hồ sơ có tên đơn vị đăng ký tên miền' : 'Hồ sơ không nêu đơn vị đăng ký tên miền',
  RDAPNameServerCount: n => 'Hồ sơ tên miền ghi nhận ' + format(n) + ' máy chủ quản lý địa chỉ',
  DomainStatusCount: n => 'Hồ sơ tên miền ghi nhận ' + format(n) + ' trạng thái đăng ký',
  HasDNSSEC: n => n ? 'Hồ sơ ghi nhận chữ ký số để xác thực dữ liệu tên miền' : 'Hồ sơ không ghi nhận chữ ký số để xác thực dữ liệu tên miền',
  NumberOfIPv4: records('địa chỉ mạng IPv4'),
  NumberOfIPv6: records('địa chỉ mạng IPv6'),
  DNSNameServerCount: records('máy chủ quản lý tên miền'),
  MXRecordCount: records('bản ghi định tuyến thư điện tử'),
  TXTRecordCount: records('bản ghi dạng văn bản của tên miền'),
  CNAMERecordCount: records('bản ghi bí danh của địa chỉ web'),
  AverageTTL: n => 'Thời gian lưu tạm thông tin địa chỉ mạng trung bình là ' + format(n) + ' giây',
}

export function factors(items = []) {
  const groups = { phishing: [], legitimate: [] }
  for (const { feature, direction, observed, imputed } of items) {
    if (imputed || !Number.isFinite(observed) || !Object.hasOwn(descriptions, feature)) continue
    if (Object.hasOwn(groups, direction)) groups[direction].push(descriptions[feature](observed) + '.')
  }
  return groups
}
