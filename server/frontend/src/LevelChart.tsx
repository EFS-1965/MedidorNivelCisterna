import { useEffect, useMemo, useState } from 'react'
import type { HistoryPoint } from './types'

type Props = {
  points: HistoryPoint[]
  minLevelCm: number
  maxLevelCm: number
}

const NARROW = '(max-width: 600px)'
const PADDING = { top: 12, right: 12, bottom: 28, left: 60 }

export default function LevelChart({ points, minLevelCm, maxLevelCm }: Props) {
  // Em telas estreitas, um desenho menor mantém os textos legíveis.
  const [narrow, setNarrow] = useState(() => window.matchMedia(NARROW).matches)
  useEffect(() => {
    const query = window.matchMedia(NARROW)
    const update = () => setNarrow(query.matches)
    query.addEventListener('change', update)
    return () => query.removeEventListener('change', update)
  }, [])
  const width = narrow ? 380 : 720
  const height = 260

  const { polyline, area, ticks, times, min, max } = useMemo(() => {
    const innerW = width - PADDING.left - PADDING.right
    const innerH = height - PADDING.top - PADDING.bottom
    if (points.length === 0) {
      return { polyline: '', area: '', ticks: [] as number[], times: [] as string[], min: 0, max: maxLevelCm }
    }
    const values = points.map((p) => p.level_cm)
    // A escala sempre inclui os limites desejáveis, para que fiquem visíveis.
    const margin = maxLevelCm * 0.08
    const lowest = Math.min(...values, ...(minLevelCm > 0 ? [minLevelCm] : []))
    const min = Math.max(0, lowest - margin)
    const max = Math.max(...values, maxLevelCm) + margin
    const span = Math.max(max - min, 1)
    // Posição pelo horário: os envios não têm intervalo fixo.
    const instants = points.map((p) => new Date(p.received_at).getTime())
    const start = instants[0]
    const duration = instants[instants.length - 1] - start
    const xFor = (i: number) => PADDING.left + (duration === 0 ? innerW / 2 : ((instants[i] - start) / duration) * innerW)
    const yFor = (v: number) => PADDING.top + innerH - ((v - min) / span) * innerH
    const polyline = points.map((p, i) => `${xFor(i).toFixed(1)},${yFor(p.level_cm).toFixed(1)}`).join(' ')
    const area = duration === 0 ? '' : `${PADDING.left},${PADDING.top + innerH} ${polyline} ${PADDING.left + innerW},${PADDING.top + innerH}`
    const ticks = [min, (min + max) / 2, max].map((v) => Math.round(v))
    const times = [start, start + duration / 2, start + duration].map((t) =>
      new Date(t).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' }),
    )
    return { polyline, area, ticks, times, min, max }
  }, [points, minLevelCm, maxLevelCm, width, height])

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
      ].filter(({ value }) => value > 0).map(({ value, label }) => (
        <g key={label}>
          <line x1={PADDING.left} x2={width - PADDING.right} y1={tickY(value)} y2={tickY(value)} className="limit-line" />
          <text x={width - PADDING.right} y={tickY(value) - 4} textAnchor="end" className="limit-label">{label} {value.toLocaleString('pt-BR')} cm</text>
        </g>
      ))}
      <polyline points={polyline} className="chart-line" fill="none" />
      <text x={PADDING.left} y={height - 6} className="axis-label">{times[0]}</text>
      <text x={width / 2} y={height - 6} textAnchor="middle" className="axis-label">{times[1]}</text>
      <text x={width - PADDING.right} y={height - 6} textAnchor="end" className="axis-label">{times[2]}</text>
    </svg>
  )
}
