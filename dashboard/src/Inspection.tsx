import { useEffect, useRef, useState } from 'react'
import { ClipboardCheck, ScanLine } from 'lucide-react'
import { catalog, inspect, type ModelInfo, type Result } from './prediction'

type Props = { file: File, result: Result | null, update: (result: Result | null) => void }

export function Inspection({ file, result, update }: Props) {
  const [models, setModels] = useState<ModelInfo[]>()
  const [id, setId] = useState('')
  const [attempt, retry] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const pending = useRef<AbortController | null>(null)
  const model = models?.find(m => m.id === id) ?? models?.[0]

  useEffect(() => {
    const controller = new AbortController()
    catalog(controller.signal)
      .then(items => { if (!controller.signal.aborted) setModels(items) })
      .catch(() => { if (!controller.signal.aborted) setError('Cannot load inspection models.') })
    return () => { controller.abort(); pending.current?.abort() }
  }, [attempt])

  async function run() {
    if (!model || busy) return
    const controller = new AbortController()
    pending.current = controller
    setBusy(true)
    setError('')
    update(null)
    try {
      const response = await inspect(file, model, controller.signal)
      if (!controller.signal.aborted) update(response)
    } catch (reason) {
      if (!controller.signal.aborted) setError(reason instanceof Error ? reason.message : 'Inspection failed.')
    } finally {
      setBusy(false)
    }
  }

  return <section className="panel">
    <h2 className="panel-title"><ClipboardCheck size={19} /> Inspection results</h2>
    <div className="space-y-4 p-5 text-sm">
      {model ? <>
        <label className="block font-medium">Product and detector
          <select className="mt-2 block w-full rounded-lg border border-line p-2.5" disabled={busy}
            value={model.id} onChange={e => { setId(e.target.value); update(null); setError('') }}>
            {models?.map(m => <option key={m.id} value={m.id}>{m.category} / {m.method}</option>)}
          </select>
        </label>
        <button className="action w-full" disabled={busy} onClick={run}>
          <ScanLine size={18} /> {busy ? 'Inspecting…' : 'Run inspection'}
        </button>
      </> : !error && <p>{models ? 'No models loaded. Configure the API to enable inspection.' : 'Loading models…'}</p>}
      {error && <p role="alert" className="text-red-800">{error}</p>}
      {(error || models?.length === 0) && <button className="text-brand" onClick={() => {
        setError(''); setModels(undefined); update(null); retry(attempt + 1)
      }}>Refresh models</button>}
      {result && <div className="space-y-3 tabular-nums">
        <h3 role="status" className={'rounded-lg px-3 py-2 font-semibold ' +
          (result.anomalous ? 'bg-orange-50 text-orange-900' : 'bg-emerald-50 text-emerald-900')}>
          {result.anomalous ? 'Anomaly detected' : 'Within threshold'}
        </h3>
        {[['Anomaly score', result.score.toFixed(4)], ['Image threshold', result.thresholds.image.toFixed(4)],
          ['Pixel threshold', result.thresholds.pixel.toFixed(4)], ['Flagged pixels', result.flagged_pixels.toLocaleString()]]
          .map(([name, value]) => <div key={name} className="flex justify-between text-muted">{name}<strong className="text-ink">{value}</strong></div>)}
      </div>}
    </div>
  </section>
}

export function Layers({ result, view, change }: {
  result: Result, view: string, change: (key: 'original' | 'heatmap' | 'mask' | 'overlay') => void
}) {
  return <div className="flex flex-wrap items-center gap-1 border-t border-line p-2 text-xs sm:text-sm">
    {(['original', 'overlay', 'heatmap', 'mask'] as const).map(key =>
      <button key={key} aria-pressed={key === view} onClick={() => change(key)}
        className="rounded-md px-2 py-2 font-medium capitalize aria-pressed:bg-blue-50 aria-pressed:text-brand sm:px-4">{key}</button>)}
    {view === 'heatmap' && <span className="ml-auto flex items-center gap-2 px-2 text-xs">0
      <span className="h-2 w-20 rounded bg-[linear-gradient(90deg,#08142b,#1b4a93,#25c6d0,#f95d2c,#ffeb73)]" />
      {(2 * result.thresholds.pixel || 1).toFixed(3)}+</span>}
  </div>
}
