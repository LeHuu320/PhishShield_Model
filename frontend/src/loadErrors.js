export function missingPage(reason) {
  const messages = {
    https_required: 'Ứng dụng chỉ đọc nội dung qua HTTPS. Hãy dùng địa chỉ HTTPS chính thức nếu có.',
    dns_timeout: 'Hết thời gian tra cứu tên miền. Hãy kiểm tra kết nối mạng và thử lại.',
    dns_not_found: 'Không tìm thấy tên miền. Hãy kiểm tra chính tả trong đường dẫn.',
    http_404: 'Trang không tồn tại hoặc đã được di chuyển (HTTP 404). Hãy kiểm tra lại đường dẫn.',
    empty: 'Máy chủ trả về trang trống. Hãy thử lại sau.',
    no_tags: 'Nội dung nhận được không chứa trang HTML để phân tích.',
    fetch_error: 'Quá trình tải trang bị gián đoạn. Hãy thử lại sau.',
    parse_error: 'PhishShield không đọc được nội dung trang này.',
    dns_error: 'Không tìm được địa chỉ IPv4 của trang qua DNS. Hãy kiểm tra kết nối mạng và thử lại.',
    timeout: 'Trang chưa trả đủ nội dung trong thời gian chờ. Hãy thử lại sau.',
    tls_error: 'Không thiết lập được kết nối HTTPS bảo mật với trang.',
    connection_error: 'Không kết nối được với máy chủ của trang. Hãy thử lại sau.',
    challenge: 'Trang yêu cầu xác minh hoặc từ chối trình kiểm tra tự động.',
    too_large: 'Nội dung trang vượt giới hạn dung lượng của trình kiểm tra.',
    redirect_blocked: 'Trang chuyển đến địa chỉ mà trình kiểm tra không thể truy cập.',
    redirect_limit: 'Trang chuyển hướng quá nhiều lần.',
    blocked_address: 'Ứng dụng chỉ kiểm tra các địa chỉ mạng công khai.',
    not_html: 'Máy chủ trả về tệp không phải trang HTML.',
    invalid_encoding: 'Không giải nén được nội dung trang. Hãy thử lại sau.',
    unsupported_encoding: 'Trang dùng định dạng nén mà ứng dụng chưa hỗ trợ.',
    http_403: 'Máy chủ từ chối yêu cầu của PhishShield (HTTP 403).',
    http_429: 'Máy chủ giới hạn số lần truy cập. Hãy thử lại sau (HTTP 429).',
  }
  if (Object.hasOwn(messages, reason)) return messages[reason]
  if (/^http_\d{3}$/.test(reason)) return `Máy chủ trả về mã HTTP ${reason.slice(5)}. Hãy kiểm tra lại đường dẫn.`
  return 'Chưa đọc được nội dung HTML hợp lệ. Hãy kiểm tra đường dẫn và thử lại sau.'
}

export function requestError(error) {
  const status = error.response?.status
  if (status === 504 || status === 408 || ['ECONNABORTED','ETIMEDOUT'].includes(error.code))
    return 'Đã hết thời gian kiểm tra. Chưa có kết luận về đường dẫn này. Hãy thử lại sau.'
  if (status === 422) return 'Hãy nhập địa chỉ website công khai hợp lệ.'
  if (status === 503) return 'Dịch vụ đang bận. Hãy thử lại sau.'
  if (!error.response) return 'Không kết nối được với PhishShield. Hãy kiểm tra ứng dụng đang chạy rồi thử lại.'
  return 'PhishShield chưa thể hoàn tất kiểm tra. Hãy thử lại sau.'
}
