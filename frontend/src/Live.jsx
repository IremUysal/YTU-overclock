import { useEffect, useState } from 'react'
import { api, hours, num, STATUS } from './api.js'
import Gauge from './Gauge.jsx'

const GAUGES = { power: ['Güç', 'kW', 1], air: ['Basınçlı hava', 'm³/sa', 0], temp: ['Sıcaklık', '°C', 0], vibration: ['Titreşim', 'mm/s', 1],
  kwh_per_part: ['Parça başına enerji', 'kWh', 3], scrap_rate: ['Fire oranı', '%', 1], idle_ratio: ['Boşta geçen süre', '%', 0] }

function greeting() {
  const h = new Date().getHours()
  return h < 5 ? 'İyi geceler' : h < 12 ? 'Günaydın' : h < 18 ? 'İyi günler' : 'İyi akşamlar'
}

function useRanges(ids) {
  const [ranges, setRanges] = useState({})
  useEffect(() => {
    ids.split(',').forEach((id) => api(`/machines/${id}`).then((d) => setRanges((r) => ({ ...r, [id]: d.ranges })), () => {}))
  }, [ids])
  return ranges
}

export default function Live({ state, prefs, open, pending, go }) {
  const ranges = useRanges(state.machines.map((m) => m.id).join(','))
  const fine = state.machines.filter((m) => m.status === 'optimal').length
  const name = prefs.name.trim()
  return (
    <>
      <section className="intro">
        <div>
          <h1>{greeting()}{name && `, ${name}`}</h1>
          <p>{fine === state.machines.length ? 'Bütün makineler optimum aralıkta çalışıyor.' : `${state.machines.length} makineden ${fine} tanesi optimum aralıkta.`}
            {!name && <> <button className="link" onClick={() => go('settings')}>Adını ekle</button></>}</p>
        </div>
        <div className="shift">
          <span className="row"><span>Planlı duruşa kalan</span><b>{hours(state.planned_min / 60)}</b></span>
          <span className="track"><i style={{ width: `${Math.min(100 - (state.planned_min / 480) * 100, 100)}%` }} /></span>
        </div>
      </section>
      {pending > 0 && <button className="banner" onClick={() => go('alerts')}>{pending} makine kararını bekliyor<span>Uyarıyı incele</span></button>}
      <div className="machines">
        {state.machines.map((m) => <Machine key={m.id} m={m} ranges={ranges[m.id]} open={() => open(m.id)} />)}
      </div>
      {prefs.demo && <Demo state={state} />}
    </>
  )
}

function Machine({ m, ranges, open }) {
  // Sorun varken ibre, en çok sapan göstergeye geçer.
  const running = !['stopped', 'standby'].includes(m.status)
  const key = (running && m.alert?.signals[0]?.key) || 'power'
  const [label, unit, digits] = GAUGES[key]
  const value = key === 'power' ? m.last?.power_kw : m.features?.[key]
  return (
    <button className={`card machine s-${m.status}`} onClick={open}>
      <Gauge label={key === 'kwh_per_part' && m.unit === 'metre' ? 'Metre başına enerji' : label} unit={unit} digits={digits} value={value} range={ranges?.[key]} />
      <span className="about">
        <b className="name">{m.name}</b>
        <span className="muted">{m.type_label}, {m.mode.toLocaleLowerCase('tr-TR')}</span>
        <span className="status">{STATUS[m.status]}</span>
        {m.alert ? <span className="why">{m.alert.cause_label}{m.remaining_min != null && `, yaklaşık ${m.remaining_min} dk kaldı`}</span>
          : <span className="muted small">{num(m.last?.air_m3h, 0)} m³/sa hava, {num(m.last?.temp_c, 0)} °C</span>}
      </span>
    </button>
  )
}

function Demo({ state }) {
  const [machine, setMachine] = useState('apre-1')
  const [fault, setFault] = useState('worn_tool')
  const [left, setLeft] = useState('6')
  const [msg, setMsg] = useState(null)
  const [asking, setAsking] = useState(false)
  const send = (path, body, ok) => api(path, 'POST', body).then(() => setMsg({ ok }), (e) => setMsg({ error: e.message }))
  return (
    <section className="card demo">
      <h2>Demo paneli</h2>
      <p className="muted">Sunum için sorun başlat. 1 saniye, simülasyonda 2 dakikadır.</p>
      <div className="fields">
        <label>Makine<select value={machine} onChange={(e) => setMachine(e.target.value)}>
          {state.machines.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
        </select></label>
        <label>Sorun<select value={fault} onChange={(e) => setFault(e.target.value)}>
          <option value="worn_tool">Aşınmış parça</option><option value="air_leak">Hava kaçağı</option>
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
      {asking ? (
        <div className="confirm">
          <p>Raporlar, uyarılar ve kurallar silinir. Fiyatlar ve makine adları kalır. Geri alınamaz.</p>
          <button className="danger" onClick={() => { setAsking(false); send('/simulation/restart', undefined, 'Simülasyon sıfırdan başladı.') }}>Evet, sıfırla</button>
          <button onClick={() => setAsking(false)}>Vazgeç</button>
        </div>
      ) : <button className="link" onClick={() => setAsking(true)}>Simülasyonu sıfırla</button>}
      <p role="status" className={msg?.error ? 'error' : 'muted'}>{msg?.error || msg?.ok}</p>
    </section>
  )
}
