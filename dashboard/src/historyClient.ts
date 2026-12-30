export type Summary = {
  total: number
  alarms: number
  distribution: number[]
  detectors: string[]
  events: Array<{
    id: number, inspected_at: string, category: string, method: string, artifact_sha256: string,
    score: number, threshold: number, anomalous: boolean, flagged_pixels: number
  }>
}

export async function historyPage(query: string, offset: number, signal: AbortSignal): Promise<Summary> {
  const response = await fetch('/api/v1/history?' + query + '&offset=' + offset, { signal, cache: 'no-store' })
  if (!response.ok) throw Error('History unavailable')
  const data: Summary = await response.json()
  if (!Number.isInteger(data?.total) || !Number.isInteger(data.alarms) ||
      !Array.isArray(data.distribution) || data.distribution.length !== 4 ||
      !data.distribution.every(Number.isInteger) || data.distribution.reduce((a, b) => a + b) !== data.total ||
      !Array.isArray(data.detectors) || !data.detectors.every(v => typeof v === 'string') ||
      !Array.isArray(data.events) || !data.events.every(e => Number.isInteger(e.id) &&
        [e.category, e.method, e.artifact_sha256, e.inspected_at].every(s => typeof s === 'string') &&
        typeof e.anomalous === 'boolean' && [e.score, e.threshold, e.flagged_pixels].every(Number.isFinite))) {
    throw Error('Invalid history')
  }
  return data
}
