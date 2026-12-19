import { useCallback, useEffect, useState } from 'react'

export async function api(path, method = 'GET', body) {
  const res = await fetch('/api' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    const d = data?.detail
    throw new Error(typeof d === 'string' ? d : 'Girilen değerleri kontrol edip yeniden deneyin.')
  }
  return data
}

/** Canlı durumu WebSocket ile izler, bağlantı koparsa yeniden bağlanır. */
export function useLive() {
  const [state, setState] = useState(null)
  const [online, setOnline] = useState(false)
  useEffect(() => {
    let ws, timer, closed = false
    const connect = () => {
      ws = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`)
      ws.onopen = () => setOnline(true)
      ws.onmessage = (e) => setState(JSON.parse(e.data))
      ws.onclose = () => {
        setOnline(false)
        if (!closed) timer = setTimeout(connect, 1500)
      }
    }
    connect()
    return () => { closed = true; clearTimeout(timer); ws.close() }
  }, [])
  return { state, online }
}

export function useLoad(path, key) {
  const [data, setData] = useState(null)
  const [error, setError] = useState(null)
  const reload = useCallback(() => {
    api(path).then((d) => { setData(d); setError(null) }, (e) => setError(e.message))
  }, [path])
  useEffect(reload, [reload, key])
  return { data, setData, error, reload }
}

const nf = (d) => new Intl.NumberFormat('tr-TR', { minimumFractionDigits: d, maximumFractionDigits: d })
export const num = (v, d = 1) => (v == null ? '–' : nf(d).format(v))
export const tl = (v) => `${num(v, 0)} TL`
export const hours = (h) => {
  const m = Math.round(h * 60)
  return m < 60 ? `${m} dk` : `${Math.floor(m / 60)} sa${m % 60 ? ` ${m % 60} dk` : ''}`
}
export const clock = (ts) => new Date(ts).toLocaleTimeString('tr-TR', { hour: '2-digit', minute: '2-digit' })
export const ACTIONS = { continue: 'Devam et', stop: 'Durdur', hold: 'Beklet' }
export const STATUS = {
  learning: 'Veri toplanıyor', optimal: 'Sorun yok', deviation: 'Sapma izleniyor', alert: 'Karar bekliyor',
  watch: 'Sorunla çalışıyor', stopped: 'Durduruldu', standby: 'Beklemede',
}
