import { useState } from 'react'
import { useLive } from './api.js'
import Live from './Live.jsx'
import Detail from './Detail.jsx'
import Alerts from './Alerts.jsx'
import { Rules, Report, Settings } from './Manage.jsx'

const TABS = [['live', 'Canlı'], ['alerts', 'Uyarılar'], ['rules', 'Kurallar'], ['report', 'Rapor'], ['settings', 'Ayarlar']]

export default function App() {
  const { state, online } = useLive()
  const [tab, setTab] = useState('live')
  const [open, setOpen] = useState(null)
  const [user, setUserState] = useState(() => {
    try { return localStorage.getItem('user') || 'Vardiya amiri' } catch { return 'Vardiya amiri' }
  })
  const setUser = (v) => { setUserState(v); try { localStorage.setItem('user', v) } catch { /* kayıt şart değil */ } }
  const go = (t) => { setTab(t); setOpen(null); window.scrollTo(0, 0) }

  const pending = state?.machines.filter((m) => m.alert?.status === 'pending').length ?? 0
  const who = user.trim() || 'Karar verici'
  const machine = state?.machines.find((m) => m.id === open)
  const simulated = state?.machines.some((m) => m.source === 'simulation')

  return (
    <div className="app">
      <header>
        <strong>Retrofit Verimlilik Takibi</strong>
        {simulated && <span className="tag">Simülasyon</span>}
      </header>
      {!online && <p className="notice" role="status">Sunucuya bağlanılıyor. Ekrandaki değerler güncel olmayabilir.</p>}
      <main>
        {!state ? <p className="muted">Makineler yükleniyor…</p>
          : machine ? <Detail machine={machine} minute={state.minute} back={() => setOpen(null)} toAlert={() => go('alerts')} />
          : tab === 'live' ? <Live state={state} open={(id) => { setOpen(id); window.scrollTo(0, 0) }} toAlerts={() => go('alerts')} pending={pending} />
          : tab === 'alerts' ? <Alerts machines={state.machines} user={who} />
          : tab === 'rules' ? <Rules user={who} />
          : tab === 'report' ? <Report minute={state.minute} />
          : <Settings user={user} setUser={setUser} />}
      </main>
      <nav aria-label="Ana menü">
        {TABS.map(([id, label]) => (
          <button key={id} aria-current={tab === id && !machine ? 'page' : undefined} onClick={() => go(id)}>
            {label}{id === 'alerts' && pending > 0 && <b className="badge">{pending}</b>}
          </button>
        ))}
      </nav>
    </div>
  )
}
