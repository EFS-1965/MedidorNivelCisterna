import { FormEvent, useCallback, useEffect, useRef, useState } from 'react'
import type { LevelReading, SensorStatus, Settings, User } from './types'
import LevelChart from './LevelChart'
import SettingsForm from './SettingsForm'

function formatTime(iso: string | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

function stateLabel(state: SensorStatus['state'], staleMinutes: number): string {
  if (state === 'ok') return 'Sensor ativo'
  if (state === 'stale') return `Sem leituras recentes (mais de ${staleMinutes} min)`
  return 'Sem leituras'
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [formError, setFormError] = useState('')
  const [status, setStatus] = useState<SensorStatus | null>(null)
  const [latest, setLatest] = useState<LevelReading | null>(null)
  const [points, setPoints] = useState<import('./types').HistoryPoint[]>([])
  const [settings, setSettings] = useState<Settings | null>(null)
  const [editing, setEditing] = useState(false)
  const [loadError, setLoadError] = useState('')

  const shownReading = useRef('')

  const loadData = useCallback(async () => {
    try {
      const [statusResponse, levelResponse, historyResponse, settingsResponse] = await Promise.all([
        fetch('api/status'),
        fetch('api/level'),
        fetch('api/history'),
        fetch('api/settings'),
      ])
      if (statusResponse.status === 401) {
        setUser(null)
        return
      }
      if (statusResponse.ok) setStatus(await statusResponse.json())
      if (levelResponse.ok) {
        const level: LevelReading = await levelResponse.json()
        shownReading.current = level.received_at
        setLatest(level)
      }
      if (historyResponse.ok) {
        const history = await historyResponse.json()
        setPoints(history.points ?? [])
      }
      if (settingsResponse.ok) setSettings(await settingsResponse.json())
      setLoadError('')
    } catch {
      setLoadError('Não foi possível carregar os dados. Tentando novamente...')
    }
  }, [])

  useEffect(() => {
    fetch('api/auth/session')
      .then((response) => (response.ok ? response.json() : null))
      .then((session: User | null) => {
        if (session) {
          setUser(session)
          void loadData()
        }
      })
      .catch(() => undefined)
  }, [loadData])

  useEffect(() => {
    if (!user) return
    // Consulta leve a cada 5 s; histórico e estado só com leitura nova ou a cada 30 s.
    async function checkNewReading() {
      if (document.hidden) return
      try {
        const response = await fetch('api/level')
        if (response.ok && (await response.json()).received_at !== shownReading.current) await loadData()
      } catch {
        // A consulta completa de 30 s mostra o aviso de falha.
      }
    }
    const check = setInterval(() => void checkNewReading(), 5_000)
    const interval = setInterval(() => void loadData(), 30_000)
    // Ao voltar para o app no celular, atualiza na hora.
    const onVisible = () => { if (!document.hidden) void loadData() }
    document.addEventListener('visibilitychange', onVisible)
    return () => {
      clearInterval(check)
      clearInterval(interval)
      document.removeEventListener('visibilitychange', onVisible)
    }
  }, [user, loadData])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setFormError('')
    const response = await fetch('api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (response.ok) {
      setUser(await response.json())
      setPassword('')
      await loadData()
    } else {
      setFormError('Usuário ou senha inválidos.')
    }
  }

  async function logout() {
    await fetch('api/auth/logout', { method: 'POST' })
    setUser(null)
    setStatus(null)
    setLatest(null)
    setPoints([])
    setSettings(null)
    setEditing(false)
  }

  if (!user) {
    return (
      <main className="auth-page">
        <form className="auth-card" onSubmit={submit}>
          <h1>Medidor de Nível</h1>
          <p className="subtitle">Cisterna · HC-SR04 + ESP32-C3</p>
          <label>
            Usuário
            <input value={username} onChange={(e) => setUsername(e.target.value)} required minLength={3} autoComplete="username" />
          </label>
          <label>
            Senha
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoComplete="current-password" />
          </label>
          {formError && <p className="error" role="alert">{formError}</p>}
          <button type="submit">Entrar</button>
        </form>
      </main>
    )
  }

  return (
    <main className="dashboard">
      <header>
        <div>
          <h1>Medidor de Nível · Cisterna</h1>
          <p className="subtitle">Olá, {user.username}</p>
        </div>
        <div className="header-actions">
          {settings && (
            <button className="logout-button" type="button" aria-expanded={editing} onClick={() => setEditing(!editing)}>Parâmetros</button>
          )}
          <button className="logout-button" type="button" onClick={() => void logout()}>Sair</button>
        </div>
      </header>

      {editing && settings && (
        <SettingsForm
          settings={settings}
          onClose={() => setEditing(false)}
          onSaved={(saved) => {
            setSettings(saved)
            setEditing(false)
            void loadData()
          }}
        />
      )}

      {status && !status.configured && <p className="notice" role="status">Nenhum sensor cadastrado no servidor.</p>}
      {latest && settings && latest.level_state === 'low' && (
        <p className="alert" role="alert">Nível abaixo do mínimo de {settings.min_level_cm} cm.</p>
      )}
      {latest && settings && latest.level_state === 'high' && (
        <p className="alert" role="alert">Nível acima do máximo de {settings.max_level_cm} cm.</p>
      )}

      {loadError && <p className="notice" role="status">{loadError}</p>}

      <section className="level-card">
        <p className="level-label">Nível atual</p>
        {latest ? (
          <>
            <p className="level-value">{latest.level_cm.toFixed(1)} <small>cm</small></p>
            <p className="level-percent">{latest.level_percent.toFixed(1)}% da capacidade{latest.volume_liters !== null && ` · ${latest.volume_liters.toLocaleString('pt-BR', { maximumFractionDigits: 0 })} litros`}</p>
            <p className="meta">
              Distância ao espelho da água: {latest.distance_cm.toFixed(1)} cm · Altura do sensor: {latest.sensor_height_cm.toFixed(0)} cm
            </p>
            <p className="meta">Última leitura: {formatTime(latest.received_at)}</p>
            {latest.air_temp_c !== null && (
              <p className="meta">Temperatura do ar: {latest.air_temp_c.toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 })} °C (corrige a distância)</p>
            )}
            {latest.chip_temp_c !== null && (
              <p className="meta">Temperatura do chip: {latest.chip_temp_c.toLocaleString('pt-BR', { minimumFractionDigits: 1 })} °C (em observação)</p>
            )}
          </>
        ) : (
          <p className="meta">Nenhuma leitura recebida ainda.</p>
        )}
        {status && (
          <p className={`state state-${status.state}`}>{stateLabel(status.state, settings?.stale_minutes ?? 10)}</p>
        )}
        {status?.firmware_version != null && (
          <p className="meta">
            Firmware da placa: versão {status.firmware_version}
            {status.firmware_published != null && status.firmware_published > status.firmware_version &&
              ` · versão ${status.firmware_published} publicada, ainda não instalada`}
          </p>
        )}
      </section>

      <section className="chart-card">
        <h2>Últimas 24 horas</h2>
        <LevelChart points={points} minLevelCm={settings?.min_level_cm ?? 0} maxLevelCm={settings?.max_level_cm ?? 150} />
        {points.length > 0 && (
          <p className="meta">{points.length} leituras no período · atualização a cada 5 s</p>
        )}
      </section>
    </main>
  )
}
