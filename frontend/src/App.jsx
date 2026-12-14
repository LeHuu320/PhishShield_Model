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

const profiles = {main:'URL + HTML + mạng',network:'URL + mạng',page:'URL + HTML',url:'Chỉ URL'}
const sources = {url:'URL',html:'HTML/DOM',rdap:'WHOIS (RDAP)',dns:'DNS'}

function Result({ result: r }) {
  if (r.phishing_probability == null) return <section className="panel" role="status">Không đủ dữ liệu để kết luận. Hãy kiểm tra lại nguồn của đường dẫn.</section>
  const danger = r.verdict === 'alert'
  const review = r.verdict === 'review'
  return <section className="panel" aria-live="polite">
    <div className="row"><div><small>{r.model_name} · V{r.model_version} · {profiles[r.configuration]}</small>
      <h2 className={danger?'danger':review?'':'ok'}>{danger?'Có dấu hiệu đáng ngờ':review?'Dưới ngưỡng cảnh báo · Cần xác minh':'Chưa phát hiện dấu hiệu giả mạo'}</h2></div>
      <div className="score"><b>{pct(r.phishing_probability)}</b>Điểm phishing</div></div>
    <div className="meter"><div style={{width:pctCSS(r.phishing_probability),background:danger?'#c04a2f':review?'#996000':'#058472'}}/><i style={{left:pctCSS(r.threshold)}}/></div>
    <p>{r.review_threshold < r.threshold && 'Kiểm tra thêm từ '+pct(r.review_threshold)+' · '}Cảnh báo từ {pct(r.threshold)} · {r.feature_count} đặc trưng.</p>
    <h3>Dữ liệu dùng để tính điểm</h3>
    {Object.entries(sources).map(([key,name])=>{
      const item = r.inputs?.[key]
      return <div className="factor" key={key}><span>{name}</span><b>{item ? item.observed+'/'+item.total+' quan sát được' : 'Không dùng'}</b></div>
    })}
    {r.collection && <p>HTML {r.collection.html==='ok'?'đã đọc':'chưa đọc được'} · RDAP {r.collection.rdap==='ok'?'có phản hồi':'thiếu dữ liệu'} · DNS {Object.values(r.collection.dns).filter(x=>['ok','no_data'].includes(x)).length}/6 truy vấn có phản hồi.</p>}
    {r.collection && r.configuration!=='main' && <p className="notice">Đang dùng mô hình dự phòng. {r.collection.html!=='ok'?'Thiếu HTML sử dụng được. ':''}{['page','url'].includes(r.configuration)?'Thiếu dữ liệu mạng đủ điều kiện. ':''}Xem các nguồn thực tế ở trên.</p>}
    {Object.values(r.inputs||{}).some(x=>x.observed<x.total) && <p>Một số giá trị thiếu được thay bằng trung vị của tập huấn luyện.</p>}
    <p className="notice">Điểm mô hình không xác nhận website an toàn. Hãy đối chiếu tên miền với nguồn chính thức trước khi nhập thông tin.</p>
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
  const [result,setResult]=useState(null)
  const [error,setError]=useState('')
  const [multi,setMulti]=useState(true)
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
      const {data}=await axios.post(save?'/api/history/check':'/api/v3/predict-url',{url:value,collect_public:multi},{timeout:multi?19000:8000})
      if (data.verdict === 'unavailable') {
        setError('V3 chưa nạp được mô hình. Kiểm tra Terminal của Backend và chạy run_v3.py --check.')
        return
      }
      if (!profiles[data.configuration] || data.model_version !== (data.configuration==='url'?'3.1.0':'3.2.0') || (multi && !data.collection)) {
        setError('Sai phiên bản Backend. Mở lại ứng dụng từ địa chỉ do run_v3.py cung cấp.')
        return
      }
      setResult(data)
    } catch(err) {
      setError(({404:'Không tìm thấy API V3. Kiểm tra phiên bản Backend.',422:'Địa chỉ không hợp lệ.',503:'Dịch vụ đang bận.',504:'Quá thời gian dự đoán.'})[err.response?.status] || 'Không thể hoàn tất kiểm tra. Vui lòng thử lại sau.')
    } finally {setBusy(false)}
  }
  return <>
    <section className="hero">
      <Illustration/>
      <div className="intro"><div className="eyebrow">PHISHSHIELD <span/> PHÂN TÍCH WEBSITE</div>
        <h1>Kiểm tra đường dẫn</h1>
        <p>{multi?'Kiểm tra trang công khai bằng URL, HTML và dữ liệu mạng.':'Chỉ phân tích địa chỉ, không tải trang.'}</p>
      </div>
      <form onSubmit={submit}>
        <label className="consent"><input type="checkbox" checked={multi} disabled={busy} onChange={e=>{setMulti(e.target.checked);setResult(null);setError('')}}/> Phân tích đa nguồn</label>
        {multi && <p className="consent">Khi bấm kiểm tra, máy bạn sẽ truy vấn DNS, gửi tên miền tới RDAP và truy cập trang HTTPS. Chỉ nhập liên kết công khai, không chứa thông tin riêng tư.</p>}
        <div className="search"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true"><path d="M10 13a5 5 0 0 0 7 0l4-4a5 5 0 0 0-7-7l-2 2M14 11a5 5 0 0 0-7 0l-4 4a5 5 0 0 0 7 7l2-2"/></svg>
          <input aria-label="Địa chỉ website" placeholder="https://example.org" type="text" inputMode="url" autoComplete="off" maxLength={2048} required value={url} disabled={busy} onChange={e=>{setUrl(e.target.value);setResult(null);setError('')}}/>
          <button disabled={busy}>{busy?'Đang phân tích…':'Kiểm tra  →'}</button>
        </div>
        <label className="consent"><input type="checkbox" disabled={busy} checked={save} onChange={e=>setSave(e.target.checked)}/> Lưu tên miền và kết quả trong 30 ngày</label>
      </form>
    </section>
    {error && <p role="alert" className="notice">{error}</p>}
    <p className="notice"><strong>V3.2 đang thử nghiệm.</strong> Khi thiếu dữ liệu, ứng dụng có thể chuyển sang mô hình dự phòng. Kết quả có thể báo nhầm hoặc bỏ sót trang giả mạo.</p>
    {result?.saved===false&&<p role="alert" className="notice">Có kết quả nhưng chưa lưu được lịch sử.</p>}
    {result?.saved===true&&<p role="status">Đã lưu kết quả vào lịch sử.</p>}
    {result && <Result result={result}/>}
    <section className="info"><h2>Trước khi kiểm tra</h2><div className="grid">
      <article><small>01 · DỮ LIỆU</small><h3>Xem nguồn dữ liệu</h3><p>Trang cần đăng nhập hoặc JavaScript có thể thiếu nội dung. Chế độ chỉ URL không kết nối đến trang.</p></article>
      <article><small>02 · RIÊNG TƯ</small><h3>Loại bỏ dữ liệu riêng tư</h3><p>Không gửi đường dẫn đặt lại mật khẩu, liên kết đăng nhập cá nhân hoặc URL có mã truy cập.</p></article>
      <article><small>03 · KẾT QUẢ</small><h3>Đọc điểm và lý do</h3><p>So sánh điểm với ngưỡng cảnh báo. Mở phần giải thích để xem yếu tố ảnh hưởng.</p></article>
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
