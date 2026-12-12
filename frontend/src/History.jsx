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
  return <section className="panel">
    <div className="row"><h2>Lịch sử kiểm tra</h2>{rows?.length>0&&<button onClick={clear}>Xóa tất cả</button>}</div>
    <p>Tối đa 100 lượt V3.1 gần nhất trên trình duyệt này trong 30 ngày qua.</p>
    {error&&<p className="notice" role="alert">{error}</p>}
    {!rows&&!error&&<p>Đang tải…</p>}
    {rows?.length===0&&<p className="notice">Chưa có lượt đã lưu. Chọn lưu lịch sử trước khi kiểm tra.</p>}
    {rows?.map(r=><div className="factor" key={r.id}>
      <div><strong>{r.host}</strong><br/><small>{r.mode.toUpperCase()} · {new Date(r.created.replace(' ','T')+'Z').toLocaleString('vi-VN')}</small></div>
      <b className={r.prediction===0?'danger':'ok'}>{r.prediction==null?(r.score==null?'Chưa đủ dữ liệu':'Cần xác minh'):(r.prediction===0?'Cảnh báo':'Dưới ngưỡng')+' · '+(100*r.score).toFixed(1)+'%'}</b>
    </div>)}
  </section>
}
