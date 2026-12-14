import {useEffect,useState} from 'react'
import axios from 'axios'

export default function History(){
  const [rows,setRows]=useState(null)
  const [error,setError]=useState('')
  useEffect(()=>{
    const controller=new AbortController()
    axios.get('/api/history',{signal:controller.signal}).then(r=>setRows(r.data))
      .catch(e=>{if(!axios.isCancel(e))setError('Không tải được lịch sử.')})
    return ()=>controller.abort()
  },[])
  async function clear(){
    if(!window.confirm('Xóa tất cả lượt đã lưu của trình duyệt này?'))return
    try{await axios.delete('/api/history');setRows([]);setError('')}
    catch{setError('Chưa thể xóa lịch sử.')}
  }
  return <section className="panel history">
    <div className="row"><h1>Lịch sử kiểm tra</h1>{rows?.length>0&&<button className="clear" onClick={clear}>Xóa tất cả</button>}</div>
    <p>Hiển thị tối đa 100 lượt gần nhất của trình duyệt này trong 30 ngày qua.</p>
    {error&&<p className="notice" role="alert">{error}</p>}
    {!rows&&!error&&<p>Đang tải…</p>}
    {rows?.length===0&&<p className="factor">Chưa có lượt kiểm tra nào.</p>}
    {rows?.map(r=><div className="factor" key={r.id}>
      <div><strong>{r.host}</strong><br/><small>{r.mode.split('-')[0].toUpperCase()} · {new Date(r.created.replace(' ','T')+'Z').toLocaleString('vi-VN')}</small></div>
      <b className={r.prediction==null?"review":r.prediction===0?"alert":"below"}>
        {r.prediction==null?(r.score==null?"Chưa có điểm":"Cần xác minh"):r.prediction===0?"Cảnh báo":"Dưới ngưỡng cảnh báo"}
        {r.score!=null && " · "+(100*r.score).toLocaleString("vi-VN",{maximumFractionDigits:2})+"%"}
      </b>
    </div>)}
  </section>
}
