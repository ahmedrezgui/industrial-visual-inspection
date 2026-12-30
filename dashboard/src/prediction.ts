export type ModelInfo = { id: string, category: string, method: string, artifact_sha256: string }
export type Result = Omit<ModelInfo, 'id'> & {
  anomalous: boolean
  score: number
  thresholds: { image: number, pixel: number }
  flagged_pixels: number
  mask: string
  heatmap: string
  overlay: string
}

export async function catalog(signal: AbortSignal): Promise<ModelInfo[]> {
  const response = await fetch('/api/v1/models', { signal, cache: 'no-store' })
  if (!response.ok) throw Error('Model catalog unavailable.')
  const data: unknown = await response.json()
  if (!Array.isArray(data) || !data.every(m => m &&
    [m.id, m.method, m.category, m.artifact_sha256].every(s => typeof s === 'string' && s.length))) {
    throw Error('Invalid model catalog.')
  }
  return data
}

export async function inspect(file: File, model: ModelInfo, signal: AbortSignal): Promise<Result> {
  const response = await fetch('/api/v1/predict?model=' + encodeURIComponent(model.id),
    { method: 'POST', body: file, signal })
  const data = await response.json()
  if (!response.ok) throw Error(typeof data?.message === 'string' ? data.message : 'Inspection failed.')
  if (!data || data.artifact_sha256 !== model.artifact_sha256 || data.method !== model.method ||
    data.category !== model.category || typeof data.anomalous !== 'boolean' ||
    ![data.score, data.thresholds?.image, data.thresholds?.pixel].every(v => Number.isFinite(v) && v >= 0) ||
    !Number.isSafeInteger(data.flagged_pixels) || data.flagged_pixels < 0 ||
    data.anomalous !== (data.score > data.thresholds.image) ||
    ![data.mask, data.overlay, data.heatmap].every(v => typeof v === 'string' && v.startsWith('data:image/png;base64,'))) {
    throw Error('Inconsistent result. Refresh the model list and try again.')
  }
  return data
}
