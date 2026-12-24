import { FormEvent, useState } from 'react'
import type { Settings } from './types'

type Props = {
  settings: Settings
  onSaved: (settings: Settings) => void
  onClose: () => void
}

const FIELDS = [
  { key: 'height_cm', label: 'Altura do sensor (cm)', hint: 'Do fundo da cisterna até a face do sensor.', min: 1, max: 520, step: 'any' },
  { key: 'max_level_cm', label: 'Altura máxima da água (cm)', hint: 'Cisterna cheia: corresponde a 100%.', min: 0.1, max: 520, step: 'any' },
  { key: 'min_level_cm', label: 'Altura mínima da água (cm)', hint: 'Abaixo dela, o painel mostra um alerta. Use 0 para desligar.', min: 0, max: 520, step: 'any' },
  { key: 'capacity_liters', label: 'Capacidade (litros, opcional)', hint: 'Volume na altura máxima. Supõe paredes verticais.', min: 0.1, max: undefined, step: 'any' },
  { key: 'stale_minutes', label: 'Avisar sem leituras após (min)', hint: 'Em uso normal, o sensor envia ao menos a cada 5 minutos.', min: 1, max: 1440, step: 1 },
  { key: 'air_temp_offset_c', label: 'Ajuste do termistor (°C)', hint: 'Somado à temperatura do ar: termômetro de referência menos o valor do painel, mais o ajuste atual.', min: -10, max: 10, step: 'any' },
] as const

type Key = (typeof FIELDS)[number]['key']

export default function SettingsForm({ settings, onSaved, onClose }: Props) {
  const [values, setValues] = useState<Record<Key, string>>(() => ({
    height_cm: String(settings.height_cm),
    max_level_cm: String(settings.max_level_cm),
    min_level_cm: String(settings.min_level_cm),
    capacity_liters: settings.capacity_liters === null ? '' : String(settings.capacity_liters),
    stale_minutes: String(settings.stale_minutes),
    air_temp_offset_c: String(settings.air_temp_offset_c),
  }))
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  async function submit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setSaving(true)
    try {
      const response = await fetch('api/settings', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          height_cm: Number(values.height_cm),
          max_level_cm: Number(values.max_level_cm),
          min_level_cm: Number(values.min_level_cm),
          capacity_liters: values.capacity_liters === '' ? null : Number(values.capacity_liters),
          stale_minutes: Number(values.stale_minutes),
          air_temp_offset_c: Number(values.air_temp_offset_c),
        }),
      })
      const body = await response.json()
      if (response.ok) onSaved(body)
      else setError(typeof body.detail === 'string' ? body.detail : 'Verifique os valores informados.')
    } catch {
      setError('Não foi possível salvar. Tente novamente.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form className="settings-card" onSubmit={submit}>
      <h2>Parâmetros da cisterna</h2>
      <div className="settings-grid">
        {FIELDS.map(({ key, label, hint, min, max, step }) => (
          <label key={key}>
            {label}
            <input
              type="number"
              inputMode="decimal"
              min={min}
              max={max}
              step={step}
              required={key !== 'capacity_liters'}
              value={values[key]}
              onChange={(e) => setValues({ ...values, [key]: e.target.value })}
            />
            <small>{hint}</small>
          </label>
        ))}
      </div>
      <p className="meta">Ao salvar, o histórico é recalculado com os novos valores.</p>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="settings-actions">
        <button type="submit" className="primary-button" disabled={saving}>{saving ? 'Salvando…' : 'Salvar'}</button>
        <button type="button" className="logout-button" onClick={onClose}>Cancelar</button>
      </div>
    </form>
  )
}
