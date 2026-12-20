import { useState } from 'react'
import { useLive } from './api.js'
import { usePrefs } from './prefs.js'
import { Logo } from './Gauge.jsx'
import Live from './Live.jsx'
import Detail from './Detail.jsx'
import Alerts from './Alerts.jsx'
import { Rules, Report, Settings } from './Manage.jsx'

const TABS = [
  ['live', 'Canlı', 'M4 18a9 9 0 1 1 16 0M12 14l4-5'],
  ['alerts', 'Uyarılar', 'M12 4 3 19h18zM12 10v4M12 16.500v.5'],
  ['rules', 'Kurallar', 'M5 6h14M5 12h14M5 18h8M17 16l2 2 3-4'],
  ['report', 'Rapor', 'M5 20V11M12 20V4M19 20v-6'],
  ['settings', 'Ayarlar', 'M4 7h9M17 7h3M15 5v4M4 17h3M11 17h9M9 15v4'],
]

export default function App() {
  const { state, online } = useLive()
  const [prefs, setPrefs] = usePrefs()
  const [tab, setTab] = useState('live')
  const [open, setOpen] = useState(null)
  const go = (t) => { setTab(t); setOpen(null); window.scrollTo(0, 0) }

  const pending = state?.machines.filter((m) => m.alert?.status === 'pending').length ?? 0
  const who = prefs.name.trim() || 'Karar verici'
  const machine = state?.machines.find((m) => m.id === open)
  const simulated = state?.machines.some((m) => m.source === 'simulation')

  return (
    <div className="app">
      <header>
        <Logo />
        {prefs.company.trim() && <span className="company">{prefs.company}</span>}
        {simulated && <span className="tag">Simülasyon</span>}
      </header>
      <nav aria-label="Ana menü">
        {TABS.map(([id, label, icon]) => (
          <button key={id} aria-current={tab === id && !machine ? 'page' : undefined} onClick={() => go(id)}>
            <svg viewBox="0 0 24 24" aria-hidden="true"><path d={icon} /></svg>
            <span>{label}</span>
            {id === 'alerts' && pending > 0 && <b className="badge">{pending}</b>}
          </button>
        ))}
      </nav>
      <main>
        {!online && <p className="notice" role="status">Sunucuya bağlanılıyor. Ekrandaki değerler güncel olmayabilir.</p>}
        {!state ? <p className="muted">Makineler yükleniyor…</p>
          : machine ? <Detail machine={machine} minute={state.minute} back={() => setOpen(null)} toAlert={() => go('alerts')} />
          : tab === 'live' ? <Live state={state} prefs={prefs} open={(id) => { setOpen(id); window.scrollTo(0, 0) }} go={go} pending={pending} />
          : tab === 'alerts' ? <Alerts machines={state.machines} user={who} />
          : tab === 'rules' ? <Rules user={who} />
          : tab === 'report' ? <Report minute={state.minute} />
          : <Settings prefs={prefs} setPrefs={setPrefs} machines={state.machines} />}
      </main>
    </div>
  )
}
