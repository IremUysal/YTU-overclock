import { num } from './api.js'

const CX = 100, CY = 96, R = 78, FROM = -115, TO = 115
const at = (deg, r) => {
  const a = ((deg - 90) * Math.PI) / 180
  return `${(CX + r * Math.cos(a)).toFixed(2)} ${(CY + r * Math.sin(a)).toFixed(2)}`
}
const arc = (a, b, r) => `M${at(a, r)}A${r} ${r} 0 ${b - a > 180 ? 1 : 0} 1 ${at(b, r)}`

/** Optimum bölgesi işaretli ibreli gösterge. */
export default function Gauge({ label, unit, value, range, digits = 1 }) {
  const max = range ? range.high * 1.55 || 1 : 1
  const deg = (v) => FROM + Math.min(Math.max(v / max, 0), 1) * (TO - FROM)
  const over = range && value > range.high
  return (
    <span className={`gauge ${over ? 'over' : ''}`}>
      <svg viewBox="0 0 200 134" role="img"
        aria-label={`${label}: ${num(value, digits)} ${unit}${range ? `, optimum üst sınır ${num(range.high, digits)}` : ''}`}>
        <path className="track" d={arc(FROM, TO, R)} />
        {Array.from({ length: 11 }, (_, i) => FROM + (i * (TO - FROM)) / 10).map((d) => (
          <path key={d} className="tick" d={`M${at(d, R - 14)}L${at(d, R - 20)}`} />
        ))}
        {range && <path className="zone" d={arc(deg(range.low), Math.max(deg(range.high), deg(range.low) + 5), R)} />}
        {over && <path className="excess" d={arc(deg(range.high), Math.max(deg(value), deg(range.high) + 2), R)} />}
        {value != null && range && (
          <g className="needle" style={{ transform: `rotate(${deg(value)}deg)` }}>
            <path d={`M${CX} ${CY}V${CY - R + 8}`} />
          </g>
        )}
        <circle className="hub" cx={CX} cy={CY} r="7" />
      </svg>
      <span className="reading"><b>{num(value, digits)}</b> {unit}</span>
      <span className="muted small">{label}</span>
    </span>
  )
}

export function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 40 40" aria-hidden="true">
        <path d="M9.4 32A16 16 0 1 1 30.600 32" fill="none" stroke="currentColor" strokeWidth="5" />
        <path d="M20 21 33 9.500" stroke="#f2b705" strokeWidth="5" strokeLinecap="round" />
      </svg>
      <span className="word">overclock</span>
    </span>
  )
}
