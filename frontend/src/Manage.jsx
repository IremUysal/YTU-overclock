import { useState } from 'react'
import { ACTIONS, api, clock, num, tl, useLoad } from './api.js'

export function Rules({ user }) {
  const { data, setData, error } = useLoad('/rules')
  const [fail, setFail] = useState(null)
  const change = (id, body) => api(`/rules/${id}`, 'PATCH', { by: user, ...body }).then((d) => { setData(d); setFail(null) }, (e) => setFail(e.message))
  return (
    <>
      <h1>Kurallar</h1>
      <p className="muted">Kural, siz değiştirene veya kapatana kadar aynı tipteki bütün makinelere uygulanır. Kayıp belirgin artarsa yine size sorulur.</p>
      {(error || fail) && <p className="error" role="alert">{error || fail}</p>}
      {data?.length === 0 && <p className="card calm">Henüz kural yok. Bir uyarıda karar verirken "Bu kararı kural yap" seçeneğini işaretleyin.</p>}
      {data?.map((r) => (
        <article key={r.id} className={`card ${r.active ? '' : 'off'}`}>
          <p className="muted">Kural #{r.id}{!r.active && ', kapalı'}</p>
          <h2>{r.type_label}: {r.cause_label}</h2>
          <div className="fields">
            <label>Karar<select value={r.action} onChange={(e) => change(r.id, { action: e.target.value })}>
              {Object.entries(ACTIONS).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select></label>
            <button onClick={() => change(r.id, { active: !r.active })}>{r.active ? 'Kuralı kapat' : 'Kuralı aç'}</button>
          </div>
          <p className="muted small">{r.created_by} oluşturdu. Otomatik uygulama: {r.applied}</p>
          <details><summary className="more">Geçmişi göster</summary><Log rows={r.log} /></details>
        </article>
      ))}
    </>
  )
}

const Log = ({ rows }) => (
  <ul className="log">{rows.map((e, i) => <li key={i}><time>{clock(e.ts)}</time><span>{e.text}<small>{e.who}</small></span></li>)}</ul>
)

// Sayılar research/cnc_bulgusu.py ile üretildi, canlı veri değildir.
const CNC = [['Kesim yaparken', 0.176], ['Kesim yapmazken', 0.174]]

function RealData() {
  return (
    <section className="card real">
      <h2>Gerçek veri bulgusu</h2>
      <p>Gerçek bir CNC tezgâhı, sürenin <b>%27,5'inde</b> kesim yapmıyordu. Mil motoru bu sırada neredeyse aynı gücü çekti.</p>
      {CNC.map(([label, kw]) => (
        <div key={label} className="measure">
          <span className="row"><span>{label}</span><b>{num(kw, 3)} kW</b></span>
          <span className="bar"><i style={{ width: `${(kw / 0.176) * 100}%` }} /></span>
        </div>
      ))}
      <p>Bu yüzden kit, enerjinin yanında üretimi de ölçer.</p>
      <p className="muted small">Laboratuvar verisidir. Kesim dışı sürenin bir kısmı zorunlu harekettir, tamamı israf sayılmaz. Kaynak: CNC Mill Tool Wear, Michigan Üniversitesi SMART Lab, 18 deney.</p>
    </section>
  )
}

const RESULT = { pending: 'Karar bekliyor', active: 'Sürüyor', resolved: 'Giderildi', closed: 'Kapandı' }

export function Report({ minute }) {
  const { data, error } = useLoad('/report', Math.floor(minute / 6))
  if (error) return <p className="error">{error}</p>
  if (!data) return <p className="muted">Rapor yükleniyor…</p>
  const s = data.summary
  return (
    <>
      <h1>Rapor</h1>
      <section className="card total">
        <b>{tl(s.avoided)}</b>
        <p>Önlenen tahmini kayıp. Seçilen kararların, diğer seçeneğe göre farkının toplamıdır; ölçülmüş tasarruf değildir.</p>
      </section>
      <p className="counts"><span><b>{s.total}</b> uyarı</span><span><b>{s.by_rule}</b> kuralla çözüldü</span><span><b>{s.pending}</b> karar bekliyor</span></p>
      <RealData />
      <section className="card">
        <h2>Uyarı geçmişi</h2>
        {data.alerts.length === 0 ? <p className="muted">Henüz uyarı açılmadı. Makineler optimum aralıkta çalışıyor.</p> : (
          <table className="history"><thead><tr><th>Makine</th><th>Sorun</th><th>Karar</th><th>Durum</th></tr></thead>
            <tbody>{data.alerts.map((a) => (
              <tr key={a.id}><td>{a.machine}<small>{clock(a.created)}</small></td><td>{a.cause_label}</td>
                <td>{a.action ? ACTIONS[a.action] : '–'}<small>{a.decided_by}</small></td><td>{RESULT[a.status]}</td></tr>
            ))}</tbody></table>
        )}
      </section>
      <section className="card"><h2>Olay kaydı</h2><Log rows={data.events} /></section>
    </>
  )
}

const FIELDS = [['part_cost', 'Parça maliyeti (TL)'], ['profit', 'Parça başı kâr (TL)'], ['restart_cost', 'Yeniden başlatma (TL)'], ['failure_cost', 'Arıza maliyeti (TL)']]

export function Settings({ user, setUser }) {
  const { data, setData, error } = useLoad('/settings')
  const meta = useLoad('/meta').data
  const [msg, setMsg] = useState(null)
  if (error) return <p className="error">{error}</p>
  if (!data || !meta) return <p className="muted">Ayarlar yükleniyor…</p>
  const setType = (t, k, v) => setData({ ...data, types: { ...data.types, [t]: { ...data.types[t], [k]: v } } })
  const save = (e) => {
    e.preventDefault()
    const types = Object.fromEntries(Object.entries(data.types).map(([t, v]) => [t, Object.fromEntries(Object.entries(v).map(([k, x]) => [k, Number(x)]))]))
    api('/settings', 'PUT', { energy_price: Number(data.energy_price), types }).then(() => setMsg({ ok: 'Kaydedildi. Açık uyarılar yeni fiyatlarla hesaplanır.' }), (er) => setMsg({ error: er.message }))
  }
  const field = (label, value, on) => (
    <label key={label}>{label}<input type="number" min="0" step="any" required inputMode="decimal" value={value} onChange={(e) => on(e.target.value)} /></label>
  )
  return (
    <form onSubmit={save}>
      <h1>Ayarlar</h1>
      <section className="card fields"><label>Karar veren kişi<input value={user} maxLength={40} onChange={(e) => setUser(e.target.value)} /></label>
        {field('Elektrik fiyatı (TL/kWh)', data.energy_price, (v) => setData({ ...data, energy_price: v }))}</section>
      <p className="note">Başlangıç fiyatları örnektir. Kendi fabrikanızın değerleriyle değiştirin.</p>
      {Object.entries(data.types).map(([t, v]) => (
        <section key={t} className="card"><h2>{meta.types[t]}</h2>
          <div className="fields">{FIELDS.map(([k, label]) => field(label, v[k], (x) => setType(t, k, x)))}</div></section>
      ))}
      <button className="primary">Fiyatları kaydet</button>
      <p role="status" className={msg?.error ? 'error' : 'muted'}>{msg?.error || msg?.ok}</p>
    </form>
  )
}
