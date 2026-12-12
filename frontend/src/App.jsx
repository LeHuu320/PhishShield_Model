import Dashboard from './Dashboard'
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

function Result({ result: r }) {
  if (r.prediction == null) return <section className="panel" role="status">Không đủ dữ liệu để kết luận. Hãy kiểm tra lại nguồn của đường dẫn.</section>
  const danger = r.prediction === 0
  return <section className="panel" aria-live="polite">
    <div className="row"><div><small>{r.model_name} · {r.configuration === 'url' ? 'V3 · Chỉ URL' : 'V2 · Đa nguồn'}</small>
      <h2 className={danger?'danger':'ok'}>{danger?'Có dấu hiệu đáng ngờ':'Điểm dưới ngưỡng cảnh báo'}</h2></div>
      <div className="score"><b>{pct(r.phishing_probability)}</b>Điểm phishing</div></div>
    <div className="meter"><div style={{width:pctCSS(r.phishing_probability),background:danger?'#c04a2f':'#058472'}}/><i style={{left:pctCSS(r.threshold ?? r.decision_threshold)}}/></div>
    <p>Ngưỡng cảnh báo {pct(r.threshold ?? r.decision_threshold)}. {r.quality && 'Dữ liệu một phần · '+r.quality.available+'/56 đặc trưng.'}</p>
    <p className="notice">{r.needs_manual_review && 'Cần kiểm tra thêm. '}Điểm mô hình không xác nhận website an toàn. Hãy đối chiếu tên miền với nguồn chính thức trước khi nhập thông tin.</p>
    {r.explanation?.length>0 && <details><summary>Vì sao có kết quả này? · TreeSHAP</summary>
      <p>{r.explanation_note}</p>
      {r.explanation.map(f=><div key={f.feature} className="factor">
        <span>{f.display_name} <small>{f.imputed?'(đã điền thiếu)':''}</small></span>
        <b className={f.contribution<0?'danger':'ok'}>{f.contribution>0?'+':''}{f.contribution.toFixed(3)}</b>
      </div>)}
    </details>}
  </section>
}

function pctCSS(n) { return (n*100)+'%' }

function Checker() {
  const [url,setUrl]=useState('')
  const [mode,setMode]=useState('v2')
  const [result,setResult]=useState(null)
  const [error,setError]=useState('')
  const [save,setSave]=useState(false)
  const [busy,setBusy]=useState(false)
  async function submit(e) {
    e.preventDefault()
    setResult(null)
    setError('')
    const raw=url.trim()
    const value=raw.includes('://')?raw:'https://'+raw
    try {
      const parsed=new URL(value)
      if(!['https:','http:'].includes(parsed.protocol)||!parsed.hostname.includes('.')||parsed.username||parsed.password||/\s/.test(raw)) throw Error()
    } catch {setError('Hãy nhập địa chỉ HTTP hoặc HTTPS đầy đủ, không chứa thông tin đăng nhập.');return}
    setBusy(true)
    try {
      const {data}=await axios.post(save?'/api/history/check?mode='+mode:mode==='v3'?'/api/v3/predict-url':'/api/predict-url',{url:value},{timeout:mode==='v3'?8000:90000})
      setResult(data)
    } catch(err) {
      setError(({422:'Địa chỉ không hợp lệ.',503:'Dịch vụ đang bận.',504:'Quá thời gian dự đoán.'})[err.response?.status] || 'Không thể hoàn tất kiểm tra. Vui lòng thử lại sau.')
    } finally {setBusy(false)}
  }
  return <>
    <section className="hero">
      <Illustration/>
      <div className="intro"><div className="eyebrow">PHISHSHIELD <span/> PHÂN TÍCH WEBSITE</div>
        <h1>Kiểm tra đường dẫn</h1>
        <p>Nhận diện dấu hiệu giả mạo trước khi bạn truy cập.</p>
      </div>
      <form onSubmit={submit}>
        <div className="search"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2"/></svg>
          <input aria-label="Địa chỉ website" placeholder="https://example.org" type="text" inputMode="url" autoComplete="off" maxLength={2048} required value={url} disabled={busy} onChange={e=>{setUrl(e.target.value);setResult(null);setError('')}}/>
          <button disabled={busy}>{busy?'Đang phân tích…':'Kiểm tra  →'}</button>
        </div>
        <div className="choices">{[['v2','V2 · Đa nguồn'],['v3','V3 · Chỉ URL']].map(([key,text])=>
          <label key={key}><input type="radio" name="mode" checked={mode===key} disabled={busy} onChange={()=>{setMode(key);setResult(null);setError('')}}/>{text}</label>)}</div>
        <label className="consent"><input type="checkbox" disabled={busy} checked={save} onChange={e=>setSave(e.target.checked)}/> Lưu tên miền và kết quả trong 30 ngày</label>
      </form>
    </section>
    {error && <p role="alert" className="notice">{error}</p>}
    {mode==='v3' && <p className="notice"><strong>V3 đang thử nghiệm.</strong> Trên tập ngoài, mô hình cảnh báo nhầm 521/700 URL hợp pháp, gồm cả 360 URL có đường dẫn con. Chỉ dùng kết quả để tham khảo.</p>}
    {result?.saved===false&&<p role="alert" className="notice">Có kết quả nhưng chưa lưu được lịch sử.</p>}
    {result?.saved===true&&<p role="status">Đã lưu kết quả vào lịch sử.</p>}
    {result && <Result result={result}/>}
    <section className="info"><h2>Trước khi kiểm tra</h2><div className="grid">
      <article><small>01 · DỮ LIỆU</small><h3>{mode==='v3'?'Chỉ đọc địa chỉ':'Phân tích đa nguồn'}</h3><p>{mode==='v3'?'V3 đọc 18 đặc trưng từ URL, không tải trang.':'V2 có thể truy cập trang để phân tích HTML, tên miền và dữ liệu mạng.'}</p></article>
      <article><small>02 · RIÊNG TƯ</small><h3>Loại bỏ dữ liệu riêng tư</h3><p>Không gửi đường dẫn đặt lại mật khẩu, liên kết đăng nhập cá nhân hoặc URL có mã truy cập.</p></article>
      <article><small>03 · KẾT QUẢ</small><h3>Đọc điểm và lý do</h3><p>So sánh điểm với ngưỡng của từng mô hình. Mở phần giải thích để xem yếu tố ảnh hưởng.</p></article>
    </div></section>
  </>
}

export default function App() {
  const [tab,setTab]=useState('Kiểm tra')
  const tabs=['Kiểm tra','Lịch sử','Quản trị']
  return <><header><div className="wrap row">
    <div className="brand"><Shield/>PhishShield <span>AI</span></div>
    <nav>{tabs.map(t=><button key={t} aria-current={tab===t?'page':undefined} onClick={()=>setTab(t)}>{t}</button>)}</nav>
  </div></header>
  <main className="wrap">{tab==='Kiểm tra'?<Checker/>:tab==='Lịch sử'?<History/>:<Dashboard/>}</main>
  <footer className="wrap">PhishShield AI · Bản nghiên cứu</footer></>
}
