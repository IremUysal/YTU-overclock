import { useState } from 'react'
import { COLORS, THEMES } from './prefs.js'
import { ACTIONS, api, clock, num, tl, useLoad } from './api.js'

export function Rules({ user }) {
  const { data, setData, error } = useLoad('/rules')
  const [fail, setFail] = useState(null)
  const change = (id, body) => api(`/rules/${id}`, 'PATCH', { by: user, ...body }).then((d) => { setData(d); setFail(null) }, (e) => setFail(e.message))
  return (
    <>
      <h1>Kurallar</h1>
      <p className="muted">Kural, sen değiştirene veya kapatana kadar aynı tipteki bütün makinelere uygulanır. Kayıp belirgin artarsa yine sana sorulur.</p>
      {(error || fail) && <p className="error" role="alert">{error || fail}</p>}
      {data?.length === 0 && <p className="card calm">Henüz kural yok. Bir uyarıda karar verirken "Bu kararı kural yap" seçeneğini işaretle.</p>}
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

function Projection({ avoided, decided }) {
  const [machines, setMachines] = useState('10')
  const [events, setEvents] = useState('2')
  const [wrong, setWrong] = useState('30')
  const average = decided ? avoided / decided : 0
  const monthly = average * (Number(machines) || 0) * (Number(events) || 0) * (Number(wrong) || 0) / 100
  return (
    <section className="card">
      <h2>Fabrika genelinde tahmini etki</h2>
      {!decided ? <p className="muted">Hesap için önce bir uyarıda karar ver.</p> : <>
        <p>Karar başına ortalama <b>{tl(average)}</b>. Aşağıdaki üç değer varsayımdır, kendi fabrikana göre değiştir.</p>
        <div className="fields">
          <label>Makine sayısı<input type="number" min="1" max="1000" value={machines} onChange={(e) => setMachines(e.target.value)} /></label>
          <label>Makine başına aylık sorun<input type="number" min="0" max="100" step="any" value={events} onChange={(e) => setEvents(e.target.value)} /></label>
          <label>Sistemsiz yanlış karar (%)<input type="number" min="0" max="100" value={wrong} onChange={(e) => setWrong(e.target.value)} /></label>
        </div>
        <p className="impact"><span><b>{tl(monthly)}</b> ayda</span><span><b>{tl(monthly * 12)}</b> yılda</span></p>
      </>}
      <p className="muted small">Senaryo hesabıdır: simülasyondaki ortalama × makine × sorun sayısı × yanlış karar oranı. Ölçülmüş tasarruf değildir.</p>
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
      <Projection avoided={s.avoided} decided={s.decided} />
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

const FIELDS = [['part_cost', 'Parça maliyeti (TL)'], ['profit', 'Parça başı kazanç (TL)'], ['restart_cost', 'Onarım sonrası başlatma (TL)'], ['wake_cost', 'Beklemeden dönüş (TL)'], ['failure_cost', 'Arıza maliyeti (TL)']]

function MachineName({ m }) {
  const [name, setName] = useState(m.name)
  const [msg, setMsg] = useState(null)
  const save = (e) => {
    e.preventDefault()
    api(`/machines/${m.id}`, 'PATCH', { name }).then(() => setMsg({ ok: 'Kaydedildi' }), (er) => setMsg({ error: er.message }))
  }
  return (
    <form className="rename" onSubmit={save}>
      <label>{m.type_label}<input value={name} maxLength={40} required onChange={(e) => { setName(e.target.value); setMsg(null) }} /></label>
      <button disabled={name.trim() === m.name || !name.trim()}>Adı kaydet</button>
      <span role="status" className={msg?.error ? 'error small' : 'muted small'}>{msg?.error || msg?.ok}</span>
    </form>
  )
}

function Personal({ prefs, setPrefs }) {
  return (
    <section className="card">
      <h2>Görünüm</h2>
      <div className="fields">
        <label>Adın<input value={prefs.name} maxLength={40} autoComplete="given-name" onChange={(e) => setPrefs({ name: e.target.value })} /></label>
        <label>İşletme adı<input value={prefs.company} maxLength={40} autoComplete="organization" onChange={(e) => setPrefs({ company: e.target.value })} /></label>
      </div>
      <fieldset><legend>Renk</legend>
        {Object.entries(COLORS).map(([k, [label, hex]]) => (
          <label key={k} className="pick"><input type="radio" name="color" checked={prefs.color === k} onChange={() => setPrefs({ color: k })} />
            <i style={{ background: hex }} />{label}</label>
        ))}</fieldset>
      <fieldset><legend>Tema</legend>
        {Object.entries(THEMES).map(([k, label]) => (
          <label key={k} className="pick"><input type="radio" name="theme" checked={prefs.theme === k} onChange={() => setPrefs({ theme: k })} />{label}</label>
        ))}</fieldset>
      <label className="check"><input type="checkbox" checked={prefs.demo} onChange={(e) => setPrefs({ demo: e.target.checked })} />Canlı ekranda demo panelini göster</label>
      <p className="muted small">Bu seçimler hemen uygulanır ve bu tarayıcıda saklanır. Verdiğin kararlar adınla kaydedilir.</p>
    </section>
  )
}

export function Settings({ prefs, setPrefs, machines }) {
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
    <>
      <h1>Ayarlar</h1>
      <Personal prefs={prefs} setPrefs={setPrefs} />
      <section className="card"><h2>Makine adları</h2>{machines.map((m) => <MachineName key={m.id} m={m} />)}</section>
      <form className="prices" onSubmit={save}>
      <h2>Fiyatlar</h2>
      <section className="card fields">{field('Elektrik fiyatı (TL/kWh)', data.energy_price, (v) => setData({ ...data, energy_price: v }))}</section>
      <p className="note">Elektrik fiyatı EPDK'nın 4 Nisan 2026 sanayi tarifesidir (alçak gerilim, vergiler hariç). Diğer tutarlar varsayımdır, kendi fabrikanın değerleriyle değiştir. Parça veya metre başı kazanç, satış fiyatından malzemenin çıkmış hâlidir.</p>
      {Object.entries(data.types).map(([t, v]) => (
        <section key={t} className="card"><h2>{meta.types[t]}</h2>
          <div className="fields">{FIELDS.map(([k, label]) => field(label.replace('Parça', meta.units[t] === 'metre' ? 'Metre' : 'Parça'), v[k], (x) => setType(t, k, x)))}</div></section>
      ))}
      <button className="primary">Fiyatları kaydet</button>
      <p role="status" className={msg?.error ? 'error' : 'muted'}>{msg?.error || msg?.ok}</p>
      </form>
    </>
  )
}
