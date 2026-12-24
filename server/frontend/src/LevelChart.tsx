import { useMemo } from 'react'
import type { HistoryPoint } from './types'

type Props = {
  points: HistoryPoint[]
  minLevelCm: number
  maxLevelCm: number
  width?: number
  height?: number
}

const PADDING = { top: 12, right: 12, bottom: 28, left: 60 }

export default function LevelChart({ points, minLevelCm, maxLevelCm, width = 720, height = 260 }: Props) {
  const { polyline, area, ticks, times, min, max } = useMemo(() => {
    const innerW = width - PADDING.left - PADDING.right
    const innerH = height - PADDING.top - PADDING.bottom
    if (points.length === 0) {
      return { polyline: '', area: '', ticks: [] as number[], times: [] as string[], min: 0, max: maxLevelCm }
    }
    const values = points.map((p) => p.level_cm)
    const min = Math.max(0, Math.min(...values) - maxLevelCm * 0.05)
    const max = Math.max(...values) + maxLevelCm * 0.05
    const span = Math.max(max - min, 1)
    const xFor = (i: number) =>
      points.length === 1
        ? PADDING.left + innerW / 2
        : PADDING.left + (i / (points.length - 1)) * innerW
    const yFor = (v: number) => PADDING.top + innerH - ((v - min) / span) * innerH
    const polyline = points.map((p, i) => `${xFor(i).toFixed(1)},${yFor(p.level_cm).toFixed(1)}`).join(' ')
    const area = `${PADDING.left},${PADDING.top + innerH} ${polyline} ${PADDING.left + innerW},${PADDING.top + innerH}`
    const ticks = [min, (min + max) / 2, max].map((v) => Math.round(v))
    const times = [points[0], points[Math.floor(points.length / 2)], points[points.length - 1]].map((p) =>
      new Date(p.received_at).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
    )
    return { polyline, area, ticks, times, min, max }
  }, [points, maxLevelCm, width, height])

  if (points.length === 0) {
    return (
      <div className="chart-empty">
        <p>Nenhuma leitura nas últimas 24 horas.</p>
      </div>
    )
  }

  const innerH = height - PADDING.top - PADDING.bottom
  const tickY = (v: number) => PADDING.top + innerH - ((v - min) / Math.max(max - min, 1)) * innerH

  return (
    <svg className="chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Gráfico do nível da cisterna nas últimas 24 horas">
      {ticks.map((v) => (
        <g key={v}>
          <line x1={PADDING.left} x2={width - PADDING.right} y1={tickY(v)} y2={tickY(v)} className="grid-line" />
          <text x={PADDING.left - 8} y={tickY(v) + 4} textAnchor="end" className="axis-label">{v} cm</text>
        </g>
      ))}
      <polygon points={area} className="chart-area" />
      {[
        { value: minLevelCm, label: 'mínimo' },
        { value: maxLevelCm, label: 'máximo' },
      ].filter(({ value }) => value > 0 && value >= min && value <= max).map(({ value, label }) => (
        <g key={label}>
          <line x1={PADDING.left} x2={width - PADDING.right} y1={tickY(value)} y2={tickY(value)} className="limit-line" />
          <text x={width - PADDING.right} y={tickY(value) - 4} textAnchor="end" className="axis-label">{label}</text>
        </g>
      ))}
      <polyline points={polyline} className="chart-line" fill="none" />
      <text x={PADDING.left} y={height - 6} className="axis-label">{times[0]}</text>
      <text x={width / 2} y={height - 6} textAnchor="middle" className="axis-label">{times[1]}</text>
      <text x={width - PADDING.right} y={height - 6} textAnchor="end" className="axis-label">{times[2]}</text>
    </svg>
  )
}
