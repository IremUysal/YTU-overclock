import { useState } from 'react'
import { api, hours, num, STATUS } from './api.js'

export default function Live({ state, open, pending, toAlerts }) {
  return (
    <>
      {pending > 0
        ? <button className="banner" onClick={toAlerts}>{pending} makine kararınızı bekliyor<span>İncele</span></button>
        : <p className="calm">Karar bekleyen sorun yok.</p>}
      <div className="grid">
        {state.machines.map((m) => (
          <button key={m.id} className={`card machine s-${m.status}`} onClick={() => open(m.id)}>
            <span className="row"><b className="name">{m.name}</b><span className="status">{STATUS[m.status]}</span></span>
            <span className="muted">{m.type_label}, {m.mode.toLocaleLowerCase('tr-TR')}</span>
            <span className="metrics">
              <span><b>{num(m.last?.power_kw)}</b> kW</span>
              <span><b>{num(m.last?.air_m3h, 0)}</b> m³/sa hava</span>
              <span><b>{num(m.last?.temp_c, 0)}</b> °C</span>
            </span>
            {m.alert && <span className="why">{m.alert.cause_label}{m.remaining_min != null && `, yaklaşık ${m.remaining_min} dk kaldı`}</span>}
          </button>
        ))}
      </div>
      <Demo state={state} />
    </>
  )
}

function Demo({ state }) {
  const [machine, setMachine] = useState('pres-1')
  const [fault, setFault] = useState('worn_tool')
  const [left, setLeft] = useState('6')
  const [msg, setMsg] = useState(null)
  const send = (path, body, ok) => api(path, 'POST', body).then(() => setMsg({ ok }), (e) => setMsg({ error: e.message }))
  return (
    <section className="card demo">
      <h2>Demo paneli</h2>
      <p className="muted">1 saniye, simülasyonda 2 dakikadır. Planlı duruşa kalan: <b>{hours(state.planned_min / 60)}</b></p>
      <div className="fields">
        <label>Makine<select value={machine} onChange={(e) => setMachine(e.target.value)}>
          {state.machines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select></label>
        <label>Sorun<select value={fault} onChange={(e) => setFault(e.target.value)}>
          <option value="worn_tool">Aşınmış takım</option><option value="air_leak">Hava kaçağı</option>
          <option value="idle">Boşta çalışma</option><option value="overheat">Tanımadığı bir sorun</option>
        </select></label>
        <button className="primary" onClick={() => send('/simulation/fault', { machine_id: machine, fault }, 'Sorun başladı. Sapma yaklaşık 15 saniye sürerse uyarı açılır.')}>Sorunu başlat</button>
      </div>
      <div className="fields">
        <label>Planlı duruşa kalan saat<select value={left} onChange={(e) => setLeft(e.target.value)}>
          {[1, 2, 4, 6, 8].map((h) => <option key={h} value={h}>{h}</option>)}
        </select></label>
        <button onClick={() => send('/simulation', { planned_hours: Number(left) }, `Planlı duruşa ${left} saat kaldı olarak ayarlandı.`)}>Süreyi ayarla</button>
        <button onClick={() => send('/simulation', { paused: !state.paused }, state.paused ? 'Simülasyon devam ediyor.' : 'Simülasyon duraklatıldı.')}>{state.paused ? 'Sürdür' : 'Duraklat'}</button>
      </div>
      <p role="status" className={msg?.error ? 'error' : 'muted'}>{msg?.error || msg?.ok}</p>
    </section>
  )
}
