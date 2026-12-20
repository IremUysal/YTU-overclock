import { useEffect, useState } from 'react'
import { num, STATUS, useLoad } from './api.js'

const CHARTS = [['power', 'Güç', 'kW', 1], ['air', 'Basınçlı hava', 'm³/saat', 0], ['kwh_per_part', 'Parça başına enerji', 'kWh', 3],
  ['scrap_rate', 'Fire oranı', '%', 1], ['temp', 'Sıcaklık', '°C', 0], ['vibration', 'Titreşim', 'mm/s', 1]]

export default function Detail({ machine: m, minute, back, toAlert }) {
  const { data, error } = useLoad(`/machines/${m.id}`)
  const [points, setPoints] = useState([])
  useEffect(() => { if (data) setPoints(data.history) }, [data])
  useEffect(() => {
    if (m.point) setPoints((p) => (p.at(-1)?.minute === m.point.minute ? p : [...p.slice(-119), m.point]))
  }, [minute]) // eslint-disable-line

  return (
    <>
      <button className="link" onClick={back}>Tüm makineler</button>
      <div className={`card head s-${m.status}`}>
        <span className="row"><h1>{m.name}</h1><span className="status">{STATUS[m.status]}</span></span>
        <p className="muted">{m.type_label}, {m.mode.toLocaleLowerCase('tr-TR')}. Veri: {m.source === 'device' ? 'retrofit cihazı' : 'simülasyon'}</p>
        {m.alert && <button className="primary" onClick={toAlert}>{m.alert.cause_label}: uyarıyı aç</button>}
      </div>
      <p className="legend"><i />Optimum aralık</p>
      {error && <p className="error">{error}</p>}
      <div className="grid">
        {data && CHARTS.map(([k, label, unit, d]) => (
          <Chart key={k} label={k === 'kwh_per_part' && m.unit === 'metre' ? 'Metre başına enerji' : label} unit={unit} digits={d} range={data.ranges[k]} values={points.map((p) => p[k])} />
        ))}
      </div>
    </>
  )
}

function Chart({ label, unit, digits, range, values }) {
  const W = 320, H = 96
  const known = values.filter((v) => v != null)
  const max = Math.max(range.high * 1.25, ...known) * 1.05 || 1
  const x = (i) => ((120 - values.length + i) / 119) * W
  const y = (v) => H - (v / max) * H
  let path = '', pen = false
  values.forEach((v, i) => {
    if (v == null) { pen = false; return }
    path += `${pen ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`
    pen = true
  })
  const last = values.at(-1)
  const over = last > range.high
  return (
    <figure className="card chart">
      <figcaption className="row"><span>{label}</span><b className={over ? 'over' : ''}>{num(last, digits)} {unit}{over && ' yüksek'}</b></figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" role="img"
        aria-label={`${label}: son değer ${num(last, digits)} ${unit}, optimum üst sınır ${num(range.high, digits)}`}>
        <rect x="0" width={W} y={y(range.high)} height={Math.max(y(range.low) - y(range.high), 1)} className="band" />
        <path d={path} className={over ? 'line over' : 'line'} vectorEffect="non-scaling-stroke" />
      </svg>
      <small className="muted">Optimum: {num(range.low, digits)} – {num(range.high, digits)} {unit}</small>
    </figure>
  )
}
