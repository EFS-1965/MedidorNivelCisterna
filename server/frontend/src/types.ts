export type User = {
  id: number
  username: string
}

export type LevelReading = {
  sensor_id: string
  distance_cm: number
  level_cm: number
  level_percent: number
  sensor_height_cm: number
  measured_at: string
  received_at: string
}

export type HistoryPoint = {
  sensor_id: string
  distance_cm: number
  level_cm: number
  level_percent: number
  measured_at: string
  received_at: string
}

export type SensorStatus = {
  configured: boolean
  sensor_id?: string | null
  sensor_height_cm?: number | null
  latest?: LevelReading | null
  points_24h: number
  last_received_at?: string | null
  state: 'ok' | 'stale' | 'no_data'
}
