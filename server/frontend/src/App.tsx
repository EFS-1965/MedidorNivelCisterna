import { FormEvent, useCallback, useEffect, useState } from 'react'
import type { LevelReading, SensorStatus, User } from './types'
import LevelChart from './LevelChart'

type Mode = 'login' | 'register'

function formatTime(iso: string | undefined): string {
  if (!iso) return '—'
  return new Date(iso).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' })
}

function stateLabel(state: SensorStatus['state']): string {
  if (state === 'ok') return 'Sensor ativo'
  if (state === 'stale') return 'Sem leituras recentes (mais de 10 min)'
  return 'Sem leituras'
}

export default function App() {
  const [user, setUser] = useState<User | null>(null)
  const [mode, setMode] = useState<Mode>('login')
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [formError, setFormError] = useState('')
  const [status, setStatus] = useState<SensorStatus | null>(null)
  const [latest, setLatest] = useState<LevelReading | null>(null)
  const [points, setPoints] = useState<import('./types').HistoryPoint[]>([])
  const [historyHeight, setHistoryHeight] = useState(150)
  const [loadError, setLoadError] = useState('')

  const loadData = useCallback(async () => {
    try {
      const [statusResponse, levelResponse, historyResponse] = await Promise.all([
        fetch('/api/status'),
        fetch('/api/level'),
        fetch('/api/history'),
      ])
      if (statusResponse.status === 401) {
        setUser(null)
        return
      }
      if (statusResponse.ok) setStatus(await statusResponse.json())
      if (levelResponse.ok) setLatest(await levelResponse.json())
      if (historyResponse.ok) {
        const history = await historyResponse.json()
        setPoints(history.points ?? [])
        setHistoryHeight(history.sensor_height_cm ?? 150)
      }
      setLoadError('')
    } catch {
      setLoadError('Não foi possível carregar os dados. Tentando novamente...')
    }
  }, [])

  useEffect(() => {
    fetch('/api/auth/session')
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
    const interval = setInterval(() => void loadData(), 30_000)
    return () => clearInterval(interval)
  }, [user, loadData])

  async function submit(event: FormEvent) {
    event.preventDefault()
    setFormError('')
    const response = await fetch(mode === 'register' ? '/api/auth/register' : '/api/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ username, password }),
    })
    if (response.ok) {
      setUser(await response.json())
      await loadData()
    } else {
      setFormError(mode === 'register' ? 'Não foi possível cadastrar. Verifique os dados.' : 'Usuário ou senha inválidos.')
    }
  }

  async function logout() {
    await fetch('/api/auth/logout', { method: 'POST' })
    setUser(null)
    setStatus(null)
    setLatest(null)
    setPoints([])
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
            <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required minLength={8} autoComplete={mode === 'register' ? 'new-password' : 'current-password'} />
          </label>
          {formError && <p className="error" role="alert">{formError}</p>}
          <button type="submit">{mode === 'register' ? 'Criar conta' : 'Entrar'}</button>
          <button type="button" className="link" onClick={() => { setMode(mode === 'register' ? 'login' : 'register'); setFormError('') }}>
            {mode === 'register' ? 'Já tenho uma conta' : 'Criar uma conta'}
          </button>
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
        <button className="logout-button" type="button" onClick={() => void logout()}>Sair</button>
      </header>

      {loadError && <p className="notice" role="status">{loadError}</p>}

      <section className="level-card">
        <p className="level-label">Nível atual</p>
        {latest ? (
          <>
            <p className="level-value">{latest.level_cm.toFixed(1)} <small>cm</small></p>
            <p className="level-percent">{latest.level_percent.toFixed(1)}% da capacidade</p>
            <p className="meta">
              Distância ao espelho da água: {latest.distance_cm.toFixed(1)} cm · Altura do sensor: {latest.sensor_height_cm.toFixed(0)} cm
            </p>
            <p className="meta">Última leitura: {formatTime(latest.received_at)}</p>
          </>
        ) : (
          <p className="meta">Nenhuma leitura recebida ainda.</p>
        )}
        {status && (
          <p className={`state state-${status.state}`}>{stateLabel(status.state)}</p>
        )}
      </section>

      <section className="chart-card">
        <h2>Últimas 24 horas</h2>
        <LevelChart points={points} heightCm={historyHeight} />
        {points.length > 0 && (
          <p className="meta">{points.length} leituras no período · atualização a cada 30 s</p>
        )}
      </section>
    </main>
  )
}
