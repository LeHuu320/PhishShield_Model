import { factors } from "./explanation"
import { useState } from 'react'
import axios from 'axios'
import './App.css'
import History from './History'

function Shield({ size = 34 }) {
  return <svg width={size} height={size} viewBox="0 0 100 100" fill="none" aria-hidden="true">
    <path d="M50 5 87 20V48Q87 76 50 96Q13 76 13 48V20Z" fill="currentColor"/>
    <path d="M50 15V84Q78 68 78 48V26Z" fill="white" opacity=".22"/>
    <path d="m32 49 13 13 24-28" stroke="white" strokeWidth="8" strokeLinecap="round" strokeLinejoin="round"/>
  </svg>
}

function Illustration() {
  return <div className="radar" aria-hidden="true">
    <svg viewBox="0 0 400 360">
      {[58,90,124,164,206].map((r,i) => <circle key={r} cx="200" cy="180" r={r} fill="none" stroke="#7ef7cf" opacity={.38-i*.06} strokeDasharray={i%2?'3 6':'none'}/>)}
      <path d="M200 0V360M0 180H400M40 20L360 340M40 340L360 20" stroke="#8befdb" opacity=".12"/>
      <path d="M200 180L316 64A164 164 0 0 1 364 180Z" fill="#54e7cd" opacity=".09"/>
      {[[84,64],[288,268],[110,180],[316,64],[200,304],[36,180]].map(([x,y])=><g key={x}><circle cx={x} cy={y} r="10" fill="#63ffcf" opacity=".15"/><circle cx={x} cy={y} r="4" fill="#7dffd7"/></g>)}
    </svg>
    <Shield size={142}/>
  </div>
}

const pct = n => (100*n).toLocaleString('vi-VN',{maximumFractionDigits:2})+'%'

const sources = {url:'địa chỉ web',html:'nội dung trang',rdap:'đăng ký tên miền',dns:'dữ liệu DNS'}
const outcomes = {
  alert: ['Có dấu hiệu giả mạo','Không nhập mật khẩu, mã xác thực hoặc thông tin thanh toán.'],
  review: ['Cần xác minh thêm','Hãy đối chiếu tên miền với địa chỉ do tổ chức công bố.'],
  below: ['Chưa phát hiện dấu hiệu giả mạo','Hãy kiểm tra kỹ tên miền trước khi cung cấp thông tin cá nhân.'],
}

function Reasons({ rows }) {
  return <ul className="reasons">{rows.map(({feature,direction,observation,context}) =>
    <li key={feature}>
      <span className={direction}>{direction === 'phishing' ? '↑ Tăng điểm' : '↓ Giảm điểm'}</span>
      <div><strong>{observation}</strong><p>{context}</p></div>
    </li>
  )}</ul>
}

function Explanation({ items }) {
  const { highlights, remaining } = factors(items)
  if (!highlights.length) return null
  return <section className="explanation">
    <h3>Vì sao có kết quả này?</h3>
    <p>Mỗi dấu hiệu có thể làm tăng hoặc giảm điểm rủi ro trong lần kiểm tra này.</p>
    <Reasons rows={highlights}/>
    {remaining.length > 0 && <details>
      <summary>Xem thêm {remaining.length} dấu hiệu</summary>
      <Reasons rows={remaining}/>
    </details>}
  </section>
}

function missingPage(reason) {
  const messages = {
    https_required: 'Ứng dụng chỉ đọc nội dung qua HTTPS. Hãy dùng địa chỉ HTTPS chính thức nếu có.',
    dns_error: 'Không tìm được địa chỉ mạng của trang qua DNS. Hãy kiểm tra kết nối mạng và thử lại.',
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

function Result({ result: r }) {
  if (r.verdict === 'insufficient_data') return <section className="panel" role="status">
    <h2>Chưa đủ dữ liệu để chấm điểm</h2>
    <p>{r.collection?.limited_content ? 'Trang chưa hiển thị đủ nội dung và thiếu dữ liệu tên miền để xác minh.' : missingPage(r.collection?.html)}</p></section>
  const [title, advice] = outcomes[r.verdict]
  const used = Object.keys(sources).filter(k=>r.inputs?.[k]?.observed > 0).map(k=>
    k==='html' && r.collection?.render==='rendered' ? 'nội dung sau khi trang tải thêm' : sources[k])
  return <section className={'panel '+r.verdict} aria-live="polite">
    <div className="row"><div><h2>{title}</h2><p>{advice}</p></div>
      <div className="score"><b>{pct(r.phishing_probability)}</b>{r.preliminary ? "Điểm sơ bộ" : "Điểm rủi ro"}</div></div>
    <div className="meter" aria-hidden="true"><div style={{width:(100*r.phishing_probability)+'%'}}/></div>
    <p>V{r.model_version} · Nguồn đã dùng: {used.join(', ')}.</p>
    {r.configuration === 'network' && <p className="notice">
      {r.collection?.limited_content ? 'Trang chưa hiển thị đủ nội dung.' : missingPage(r.collection?.html)} Điểm sơ bộ chưa tính nội dung trang. Hãy xác minh trước khi đăng nhập.
    </p>}
    {r.configuration !== 'network' && r.collection?.limited_content && <p className="notice">{r.model_version === '3.5.0' ? 'Trang chưa tải đủ. PhishShield chỉ tính các dấu hiệu đọc được và chưa thể kết luận.' : 'PhishShield chỉ đọc được phần nội dung ban đầu. Trang có thể hiển thị thêm thông tin khi bạn mở trong trình duyệt.'}</p>}
    {r.configuration === 'page' && <p className="notice">Thiếu dữ liệu đăng ký tên miền và DNS. Hãy đối chiếu địa chỉ với nguồn chính thức.</p>}
    <Explanation items={r.explanation}/>
  </section>
}

function Sources() {
  const items = [
    ['Địa chỉ web','Phân tích cấu trúc tên miền và các tên miền phụ.','M2 12h20M12 2a15 15 0 0 1 0 20 15 15 0 0 1 0-20M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0'],
    ['Nội dung trang','Xem xét biểu mẫu, hình ảnh và các thành phần trên trang.','M3 4h18v16H3zM3 9h18M6 6.5h1m2 0h1M7 13h10M7 16h6'],
    ['Thông tin tên miền','Tra cứu hồ sơ đăng ký tên miền và địa chỉ mạng qua DNS.','M3 3h18v7H3zM3 14h18v7H3zM7 6.5h1M7 17.5h1M16 6.5h2M16 17.5h2']
  ]
  return <section className="grid" aria-label="Nguồn phân tích">{items.map(([title,description,d])=>
    <article key={title}><svg width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round" strokeLinecap="round" aria-hidden="true"><path d={d}/></svg>
      <h2>{title}</h2><p>{description}</p></article>)}</section>
}

function Checker({ busy, setBusy }) {
  const [url,setUrl]=useState('')
  const [result,setResult]=useState(null)
  const [error,setError]=useState('')
  async function submit(e) {
    e.preventDefault()
    if (busy) return
    setBusy(true)
    setResult(null)
    setError('')
    try {
      const {data} = await axios.post('/api/history/check',{url:url.trim()},{timeout:40000})
      if (data.verdict === 'unavailable') {
        setError('Dịch vụ chấm điểm chưa sẵn sàng. Hãy thử lại sau.')
      } else if (!['3.3.0','3.4.0','3.5.0'].includes(data.model_version) || !data.collection ||
        (data.verdict !== 'insufficient_data' && (!['main','page','network'].includes(data.configuration) ||
        !Object.hasOwn(outcomes,data.verdict) || !Number.isFinite(data.phishing_probability)))) {
        setError('Không nhận được kết quả hợp lệ. Hãy khởi động lại ứng dụng.')
      } else setResult(data)
    } catch(err) {
      setError(({422:'Hãy nhập địa chỉ website công khai hợp lệ.',503:'Dịch vụ đang bận.',504:'Quá thời gian kiểm tra.'})[err.response?.status] || 'Không thể kiểm tra. Vui lòng thử lại sau.')
    } finally {setBusy(false)}
  }
  return <>
    <section className="hero">
      <Illustration/>
      <div className="intro"><div className="eyebrow">PHÂN TÍCH ĐA NGUỒN</div>
        <h1>Kiểm tra đường dẫn</h1>
        <p>Nhận diện dấu hiệu giả mạo trước khi truy cập website.</p>
      </div>
      <form onSubmit={submit}>
        <div className="search"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2"/></svg>
          <input aria-label="Địa chỉ website" placeholder="https://example.org" type="text" inputMode="url" autoComplete="off" spellCheck="false" maxLength={2048} required value={url} disabled={busy} onChange={e=>{setUrl(e.target.value);setResult(null);setError('')}}/>
          <button disabled={busy}>{busy?'Đang phân tích…':'Kiểm tra →'}</button>
        </div>
        <p className="privacy">Chỉ nhập liên kết công khai. Hệ thống truy cập trang HTTPS, tra cứu tên miền và tự lưu tên miền cùng kết quả trong 30 ngày.</p>
      </form>
    </section>
    {error && <p role="alert" className="notice">{error}</p>}
    {result?.saved===false&&<p role="alert" className="notice">Không thể lưu lượt kiểm tra vào lịch sử.</p>}
    {result ? <Result result={result}/> : <Sources/>}
  </>
}

export default function App() {
  const [tab,setTab]=useState('Kiểm tra')
  const [busy,setBusy]=useState(false)
  return <><header><div className="wrap row">
    <div className="brand"><Shield/>PhishShield <span>AI</span></div>
    <nav aria-label="Điều hướng">{['Kiểm tra','Lịch sử'].map(t=><button key={t} disabled={busy} aria-current={tab===t?'page':undefined} onClick={()=>setTab(t)}>{t}</button>)}</nav>
  </div></header>
  <main className="wrap"><div hidden={tab!=='Kiểm tra'}><Checker busy={busy} setBusy={setBusy}/></div>{tab==='Lịch sử'&&<History/>}</main>
  <footer className="wrap row"><strong>PhishShield AI</strong><span>Phân tích đa nguồn</span></footer></>
}
