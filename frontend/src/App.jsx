
import { useState } from 'react'
import axios from 'axios'
import './App.css'

function App() {
  const [url, setUrl] = useState('')
  const [message, setMessage] = useState('')
  const [result, setResult] = useState(null)
  const [loading, setLoading] = useState(false)

  // Xử lý yêu cầu kiểm tra website
  const handleSubmit = async (event) => {
    event.preventDefault()

    setMessage('')
    setResult(null)

    if (!url.trim()) {
      setMessage('Vui lòng nhập URL website cần kiểm tra.')
      return
    }

    // Tự bổ sung giao thức HTTPS nếu người dùng chưa nhập
    let normalizedUrl = url.trim()

    if (!/^https?:\/\//i.test(normalizedUrl)) {
      normalizedUrl = `https://${normalizedUrl}`
    }

    // Kiểm tra định dạng URL
    try {
      const parsedUrl = new URL(normalizedUrl)

        if (!['http:', 'https:'].includes(parsedUrl.protocol)) {
          setMessage('URL không hợp lệ. Vui lòng nhập địa chỉ website HTTP hoặc HTTPS.')
          return
        }

        // Kiểm tra tên miền có cấu trúc hợp lệ cơ bản
        if (
          !parsedUrl.hostname.includes('.') ||
          parsedUrl.hostname.startsWith('.') ||
          parsedUrl.hostname.endsWith('.')
        ) {
          setMessage('Tên miền không hợp lệ. Vui lòng nhập địa chỉ website đầy đủ.')
          return
        }
      } catch {
      setMessage('URL không hợp lệ. Vui lòng kiểm tra lại địa chỉ website.')
      return
    }

    try {
      setLoading(true)

      // Gửi URL đến Backend để phân tích
      const response = await axios.post('/api/predict-url', {
        url: normalizedUrl,
      })

      setResult(response.data)
    } catch (error) {
      console.error('Lỗi khi kiểm tra website:', error)

      if (error.response) {
        setMessage(
          error.response.data?.detail ||
          'Không thể phân tích website. Vui lòng thử lại.'
        )
      } else if (error.request) {
        setMessage(
          'Không thể kết nối đến Backend. Vui lòng kiểm tra máy chủ FastAPI.'
        )
      } else {
        setMessage('Đã xảy ra lỗi. Vui lòng thử lại.')
      }
    } finally {
      setLoading(false)
    }
  }

  // Định dạng xác suất thành phần trăm
  const formatPercent = (value) => {
    return `${(Number(value) * 100).toFixed(2)}%`
  }

  // Chuyển mức rủi ro thành nội dung hiển thị
  const getRiskInfo = (riskLevel) => {
    switch (riskLevel) {
      case 'High':
        return {
          label: 'Cao',
          className: 'risk-high',
          description: 'Website có mức độ rủi ro cao. Không nên tiếp tục truy cập hoặc cung cấp thông tin cá nhân.',
        }
      case 'Medium':
        return {
          label: 'Trung bình',
          className: 'risk-medium',
          description: 'Website có một số dấu hiệu đáng ngờ. Bạn nên thận trọng khi truy cập.',
        }
      default:
        return {
          label: 'Thấp',
          className: 'risk-low',
          description: 'Mô hình đánh giá website có mức độ rủi ro thấp.',
        }
    }
  }

  return (
    <div className="app">
      {/* Thanh điều hướng */}
      <header className="navbar">
        <a href="/" className="brand">
          <span className="brand-icon">🛡</span>
          <span>PhishShield <strong>AI</strong></span>
        </a>

        <nav className="nav-links">
          <a href="#home">Trang chủ</a>
          <a href="#features">Tính năng</a>
          <a href="#about">Giới thiệu</a>
        </nav>

        <span className="security-status">
          <span className="status-dot"></span>
          AI Protection
        </span>
      </header>

      <main>
        {/* Khu vực giới thiệu và nhập URL */}
        <section className="hero" id="home">
          <div className="hero-content">
            <div className="hero-badge">
              <span>✦</span> AI-POWERED WEBSITE SECURITY
            </div>

            <h1>
              Bảo vệ bạn trước
              <br />
              <span>website lừa đảo</span>
            </h1>

            <p className="hero-description">
              PhishShield AI ứng dụng trí tuệ nhân tạo để phân tích
              và phát hiện các website có dấu hiệu lừa đảo,
              giúp bạn an tâm hơn khi truy cập Internet.
            </p>

            <form className="url-form" onSubmit={handleSubmit}>
              <label htmlFor="website-url">
                Nhập địa chỉ website cần kiểm tra
              </label>

              <div className="input-group">
                <span className="input-icon">🔗</span>

                <input
                  id="website-url"
                  type="text"
                  value={url}
                  onChange={(event) => {
                    setUrl(event.target.value)
                    setMessage('')
                    setResult(null)
                  }}
                  placeholder="Ví dụ: https://example.com"
                  disabled={loading}
                />

                <button type="submit" disabled={loading}>
                  {loading ? 'Đang phân tích...' : 'Kiểm tra website'}
                  {!loading && <span> →</span>}
                </button>
              </div>

              {message && (
                <p className="form-message" role="alert">
                  {message}
                </p>
              )}
            </form>

            {/* Kết quả phân tích từ Backend */}
            {result && (
              <div className={`result-card ${result.prediction === 0 ? 'result-phishing' : 'result-legitimate'}`}>
                <div className="result-header">
                  <div>
                    <span className="result-label">KẾT QUẢ PHÂN TÍCH</span>
                    <h2>
                      {result.prediction === 0
                        ? '⚠️ Website có dấu hiệu lừa đảo'
                        : '✓ Website hợp lệ'}
                    </h2>
                  </div>

                  <span className={`risk-badge ${getRiskInfo(result.risk_level).className}`}>
                    Rủi ro {getRiskInfo(result.risk_level).label}
                  </span>
                </div>

                <p className="result-url">
                  <strong>URL:</strong> {result.url}
                </p>

                <p className="risk-description">
                  {getRiskInfo(result.risk_level).description}
                </p>

                {result.model_disagreement && (
                  <div className="xai-warning" role="alert">
                    Hai mô hình chính và dự phòng đưa ra kết luận khác nhau. Hãy xem đây là trường hợp cần kiểm tra thủ công; hệ thống không tự động ghi đè kết quả mô hình chính.
                  </div>
                )}

                {result.explanation?.length > 0 && (
                  <section className="explanation-section" aria-label="Giải thích quyết định AI">
                    <h3>Vì sao AI đưa ra kết luận này?</h3>
                    <p className="explanation-note">
                      Các yếu tố dưới đây được xếp theo mức đóng góp vào quyết định của mô hình (TreeSHAP), không phải bằng chứng chắc chắn hay quan hệ nhân quả.
                    </p>
                    <ul className="explanation-list">
                      {result.explanation.map((item) => (
                        <li key={item.feature} className="explanation-item">
                          <div>
                            <strong className={item.direction === 'phishing' ? 'shap-phishing' : item.direction === 'legitimate' ? 'shap-legitimate' : ''}>
                              {item.display_name}
                            </strong>
                            <span className="explanation-value">Giá trị: {Number(item.value).toLocaleString('vi-VN', { maximumFractionDigits: 3 })}</span>
                          </div>
                          <span className={item.direction === 'phishing' ? 'shap-phishing' : 'shap-legitimate'}>
                            {item.direction === 'phishing' ? 'Tăng xu hướng Phishing' : item.direction === 'legitimate' ? 'Tăng xu hướng hợp lệ' : 'Trung tính'}
                          </span>
                        </li>
                      ))}
                    </ul>
                  </section>
                )}

                {result.needs_manual_review && (
                  <p className="review-note">
                    Khuyến nghị: xác minh tên miền, nhà cung cấp và đường dẫn bằng kênh chính thức trước khi nhập thông tin nhạy cảm.
                  </p>
                )}

                {result.prediction === 0 && (
                  <p className="review-note review-danger">
                    Không đăng nhập, không tải tệp và không cung cấp mật khẩu, mã OTP hoặc thông tin thanh toán trên website này.
                  </p>
                )}

                <div className="probability-list">
                  <div className="probability-item">
                    <div className="probability-heading">
                      <span>Xác suất lừa đảo</span>
                      <strong>{formatPercent(result.phishing_probability)}</strong>
                    </div>
                    <div className="probability-track">
                      <div
                        className="probability-fill phishing-fill"
                        style={{
                          width: `${Number(result.phishing_probability) * 100}%`,
                        }}
                      ></div>
                    </div>
                  </div>

                  <div className="probability-item">
                    <div className="probability-heading">
                      <span>Xác suất hợp lệ</span>
                      <strong>{formatPercent(result.legitimate_probability)}</strong>
                    </div>
                    <div className="probability-track">
                      <div
                        className="probability-fill legitimate-fill"
                        style={{
                          width: `${Number(result.legitimate_probability) * 100}%`,
                        }}
                      ></div>
                    </div>
                  </div>
                </div>

                <div className="result-footer">
                  <span>Mô hình: {result.model_name}</span>
                  <span>Phân loại: {result.label}</span>
                </div>
              </div>
            )}

            <div className="hero-note">
              <span>✓</span>
              Phân tích tự động bằng mô hình Machine Learning
            </div>
          </div>

          <div className="hero-visual">
            <div className="shield-circle">
              <div className="shield-symbol">🛡️</div>
              <div className="orbit orbit-one"></div>
              <div className="orbit orbit-two"></div>
              <span className="floating-icon icon-one">🔒</span>
              <span className="floating-icon icon-two">✓</span>
              <span className="floating-icon icon-three">🌐</span>
            </div>
            <div className="visual-caption">
              <span className="status-dot"></span>
              Intelligent Website Protection
            </div>
          </div>
        </section>

        {/* Khu vực giới thiệu quy trình */}
        <section className="process-section" id="features">
          <div className="section-heading">
            <span className="section-label">HOW IT WORKS</span>
            <h2>Quy trình phân tích website</h2>
            <p>
              Hệ thống tự động thu thập và phân tích các đặc trưng
              để đánh giá mức độ an toàn của website.
            </p>
          </div>

          <div className="process-grid">
            <article className="process-card">
              <div className="process-icon blue">🌐</div>
              <span className="step-number">01</span>
              <h3>Tiếp nhận URL</h3>
              <p>
                Người dùng cung cấp địa chỉ website cần kiểm tra.
              </p>
            </article>

            <article className="process-card">
              <div className="process-icon purple">🔍</div>
              <span className="step-number">02</span>
              <h3>Trích xuất đặc trưng</h3>
              <p>
                Phân tích 66 đặc trưng thuộc URL/Domain,
                HTML/DOM và RDAP/DNS.
              </p>
            </article>

            <article className="process-card">
              <div className="process-icon green">🛡️</div>
              <span className="step-number">03</span>
              <h3>Dự đoán bằng AI</h3>
              <p>
                Mô hình XGBoost đánh giá và phân loại website.
              </p>
            </article>
          </div>
        </section>

        {/* Khu vực giới thiệu hệ thống */}
        <section className="about-section" id="about">
          <div>
            <span className="section-label">ABOUT PHISHSHIELD AI</span>
            <h2>Phát hiện sớm, bảo vệ an toàn</h2>
          </div>

          <div className="feature-tags">
            <span>URL / Domain</span>
            <span>HTML / DOM</span>
            <span>RDAP / DNS</span>
            <span>Machine Learning</span>
            <span>Explainable AI</span>
          </div>
        </section>
      </main>

      <footer className="footer">
        <span>🛡 PhishShield AI</span>
        <p>Hệ thống hỗ trợ phát hiện website lừa đảo bằng Machine Learning.</p>
      </footer>
    </div>
  )
}

export default App
