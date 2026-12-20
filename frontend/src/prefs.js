import { useEffect, useState } from 'react'

export const COLORS = {
  reseda: ['Tezgâh yeşili', '#3d5340'],
  mavi: ['Emaye mavisi', '#1f4a73'],
  bordo: ['Bordo', '#6e2436'],
  grafit: ['Grafit', '#3a4147'],
}
export const THEMES = { auto: 'Cihaza göre', light: 'Açık', dark: 'Koyu' }
const DEFAULTS = { name: '', company: '', color: 'reseda', theme: 'auto', demo: true }

function load() {
  try {
    return { ...DEFAULTS, name: localStorage.getItem('user') || '', ...JSON.parse(localStorage.getItem('prefs') || '{}') }
  } catch { return DEFAULTS }
}

/** Kişisel görünüm ayarları. Yalnızca bu tarayıcıda saklanır. */
export function usePrefs() {
  const [prefs, setPrefs] = useState(load)
  const set = (change) => setPrefs((p) => ({ ...p, ...change }))
  useEffect(() => {
    try { localStorage.setItem('prefs', JSON.stringify(prefs)) } catch { /* kayıt şart değil */ }
    const media = matchMedia('(prefers-color-scheme: dark)')
    const apply = () => {
      const root = document.documentElement
      const brand = (COLORS[prefs.color] || COLORS.reseda)[1]
      root.dataset.theme = prefs.theme === 'auto' ? (media.matches ? 'dark' : 'light') : prefs.theme
      root.style.setProperty('--brand', brand)
      document.querySelector('meta[name=theme-color]').content = brand
    }
    apply()
    media.addEventListener('change', apply)
    return () => media.removeEventListener('change', apply)
  }, [prefs])
  return [prefs, set]
}
