export type User = {
  id: number
  username: string
}

export type LevelReading = {
  sensor_id: string
  distance_cm: number
  level_cm: number
  level_percent: number
  level_state: 'low' | 'normal' | 'high'
  volume_liters: number | null
  sensor_height_cm: number
  chip_temp_c: number | null
  air_temp_c: number | null
  measured_at: string
  received_at: string
}

export type HistoryPoint = {
  sensor_id: string
  distance_cm: number
  level_cm: number
  level_percent: number
  level_state: 'low' | 'normal' | 'high'
  volume_liters: number | null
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
  firmware_version?: number | null
  firmware_published?: number | null
}

export type Settings = {
  sensor_id: string
  height_cm: number
  min_level_cm: number
  max_level_cm: number
  capacity_liters: number | null
  stale_minutes: number
  air_temp_offset_c: number
}
