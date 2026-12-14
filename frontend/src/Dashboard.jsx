import {useState} from 'react'
import axios from 'axios'

export default function Dashboard(){
  const [stats,setStats]=useState(null)
  const [error,setError]=useState('')
  async function load(event){
    event.preventDefault()
    const form=event.currentTarget
    const token=form.elements.token.value.trim()
    form.reset()
    setError('')
    try{
      const {data}=await axios.get('/api/admin/stats',{headers:{Authorization:'Bearer '+token}})
      setStats(data)
    }catch(e){
      setError(e.response?.status===503?'Máy chủ chưa bật dashboard.':'Không tải được thống kê. Kiểm tra quyền truy cập.')
    }
  }
  const peak=Math.max(1,...(stats?.days||[]).map(d=>d.total))
  return <>
    <section className="panel">
      <div className="row"><h2>Thống kê quản trị</h2>{stats&&<button onClick={()=>setStats(null)}>Đóng báo cáo</button>}</div>
      <p>Chỉ tính các lượt tự nguyện lưu trong 30 ngày gần nhất. Số cảnh báo không phải số website lừa đảo đã xác minh.</p>
      {!stats&&<form className="admin" onSubmit={load}>
        <input name="token" type="password" aria-label="Mã quản trị" required autoComplete="off" placeholder="Mã quản trị"/>
        <button>Xem báo cáo</button>
      </form>}
      {error&&<p className="notice" role="alert">{error}</p>}
    </section>
    {stats&&<>
      <div className="grid">{[['LƯỢT ĐÃ LƯU',stats.total],['CẢNH BÁO',stats.flagged],['CHƯA KẾT LUẬN',stats.inconclusive]].map(([title,n])=>
        <article key={title}><small>{title}</small><h2>{n.toLocaleString('vi-VN')}</h2></article>)}</div>
      <section className="panel"><h2>Lượt kiểm tra theo ngày</h2>
        <p>UTC · Ba nguồn {stats.main_model} · URL và mạng {stats.network_model} · URL và HTML {stats.page_model} · Chỉ URL {stats.url_model}</p>
        {!stats.total&&<p className="notice">Chưa có dữ liệu.</p>}
        {stats.days.map(d=><div className="day" key={d.day}>
          <span>{d.day}</span><div><div style={{width:100*d.total/peak+'%'}}/></div>
          <b>{d.total} lượt · {d.flagged} cảnh báo</b></div>)}
      </section></>}
  </>
}
