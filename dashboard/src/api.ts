export type Health = {
  status: 'ok'
  version: string
  environment: 'development' | 'test' | 'production'
}

function isHealth(value: unknown): value is Health {
  if (!value || typeof value !== 'object') return false
  const data = value as Partial<Health>
  return data.status === 'ok' &&
    typeof data.version === 'string' && data.version.trim().length > 0 &&
    (data.environment === 'development' || data.environment === 'test' ||
      data.environment === 'production')
}

export async function getHealth(signal: AbortSignal): Promise<Health> {
  const response = await fetch('/api/v1/health', { signal, cache: 'no-store' })
  if (!response.ok) throw new Error(`Health check failed (HTTP ${response.status}).`)
  const data: unknown = await response.json()
  if (!isHealth(data)) throw new Error('Unexpected health response.')
  return data
}
