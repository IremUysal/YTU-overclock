import { useState } from 'react'
import { ACTIONS, api, clock, hours, num, tl } from './api.js'

const digits = (v) => (v < 1 ? 3 : v < 10 ? 2 : 0)

export default function Alerts({ machines, user }) {
  const list = machines.filter((m) => m.alert).sort((a, b) => (b.alert.status === 'pending') - (a.alert.status === 'pending'))
  return (
    <>
      <h1>Uyarılar</h1>
      {list.length === 0 && <p className="card calm">Açık uyarı yok. Bütün makineler optimum aralıkta veya izleniyor.</p>}
      {list.map((m) => <Alert key={m.alert.id} m={m} a={m.alert} user={user} />)}
    </>
  )
}

function Alert({ m, a, user }) {
  const [rule, setRule] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const send = (path, body) => {
    setBusy(true); setError(null)
    api(path, 'POST', body).catch((e) => setError(e.message)).finally(() => setBusy(false))
  }
  const { cont, stop } = a.loss
  const top = Math.max(cont.total, stop.total, 1)
  const idle = a.cause === 'idle'
  const pending = a.status === 'pending'
  const options = ['continue', 'stop', 'hold']
  const cheaperStop = a.loss.cheaper === 'stop'

  return (
    <article className={`card alert ${pending ? 'pending' : ''}`}>
      <p className="muted">{a.machine}, {a.type_label}, {clock(a.created)}</p>
      <h2>{a.cause_label}</h2>
      {a.confidence != null && <p>Neden tahmini güveni: <b>%{num(a.confidence * 100, 0)}</b> <span className="muted small">(model simülasyon verisiyle eğitildi)</span></p>}
      <ul className="signals">
        {a.signals.slice(0, 4).map((s) => (
          <li key={s.key}><span>{s.label}</span><span><b>{num(s.value, digits(s.value))}</b> {s.unit} <span className="muted">normal {num(s.normal, digits(s.normal))}</span></span></li>
        ))}
      </ul>
      {a.note && <p className="note">{a.note}</p>}

      <h3>Tahmini kayıp</h3>
      <div className="options">
      <Option title={idle ? 'Boşta açık kalırsa' : 'Bu hâlde devam edilirse'} data={cont} top={top} best={!cheaperStop}
        sub={idle ? `Tahmini bekleme: ${hours(cont.hours)}` : `Planlı duruşa kadar: ${hours(cont.hours)}`} />
      <Option title={idle ? 'Beklemeye alınırsa' : 'Durdurulup onarılırsa'} data={stop} top={top} best={cheaperStop}
        sub={idle ? 'Üretim zaten durmuş, yalnızca yeniden başlatma kaybı olur'
          : `Üretim duruşu: ${hours(stop.low_h)} – ${hours(stop.high_h)}, kayıp ${tl(stop.low)} – ${tl(stop.high)}`} />
      </div>
      <p className="muted small">Onarım süresi {a.history_count} geçmiş kayıttan tahmin edildi. Tutarlar Ayarlar'daki fiyatlarla hesaplanır.</p>

      {pending ? (
        <>
          <p className="advice">{a.recommendation
            ? <>Öneri: <b>{ACTIONS[a.recommendation]}</b>. Tahmini fark <b>{tl(a.loss.difference)}</b>, diğer seçenekten %{num((a.loss.difference / top) * 100, 0)} daha az kayıp.</>
            : 'Neden bilinmediği için öneri verilmiyor. Makineyi kontrol ettir.'}</p>
          {a.cause !== 'unknown' && (
            <label className="check"><input type="checkbox" checked={rule} onChange={(e) => setRule(e.target.checked)} />
              <span>Bu kararı kural yap. Aynı tipteki (<b>{a.type_label.toLocaleLowerCase('tr-TR')}</b>) bütün makinelerde bu sorunda uygulanır.</span></label>
          )}
          <div className="actions">
            {options.map((x) => (
              <button key={x} disabled={busy} className={x === a.recommendation ? 'primary' : ''}
                onClick={() => send(`/alerts/${a.id}/decision`, { action: x, by: user, make_rule: rule })}>{ACTIONS[x]}</button>
            ))}
          </div>
        </>
      ) : (
        <div className="decided">
          <p><b>{ACTIONS[a.action]}</b> kararı verildi. Karar: {a.decided_by}{m.remaining_min != null && `. Üretime dönüşe yaklaşık ${m.remaining_min} dk.`}</p>
          <button disabled={busy} onClick={() => send(`/alerts/${a.id}/resolve`, { by: user })}>Sorun giderildi</button>
        </div>
      )}
      {error && <p className="error" role="alert">{error}</p>}
    </article>
  )
}

function Option({ title, sub, data, top, best }) {
  return (
    <details className={`option ${best ? 'best' : ''}`}>
      <summary>
        <span className="row"><span>{title}</span><b>{tl(data.total)}</b></span>
        <span className="bar"><i style={{ width: `${Math.max((data.total / top) * 100, 1)}%` }} /></span>
        <span className="muted small">{sub}</span>
        <span className="more">Hesabı göster</span>
      </summary>
      <table><tbody>
        {data.items.map((i) => <tr key={i.label}><td>{i.label}<small>{i.formula}</small></td><td>{tl(i.tl)}</td></tr>)}
      </tbody></table>
    </details>
  )
}
