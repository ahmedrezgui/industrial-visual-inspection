import { useEffect, useState } from 'react'
import { Download, RefreshCw } from 'lucide-react'
import { historyPage, type Summary } from './historyClient'

function Analytics({ data }: { data: Summary }) {
  const rate = data.total ? (100 * data.alarms / data.total).toFixed(1) + '%' : '—'
  return <>
    <div className="grid gap-3 sm:grid-cols-3">
      {[['Inspections', data.total], ['Alarms', data.alarms], ['Alarm rate', rate]].map(([name, value]) =>
        <div key={name} className="panel p-5 text-sm text-muted">{name}
          <p className="mt-2 text-3xl font-semibold text-ink tabular-nums">{value}</p>
        </div>)}
    </div>
    <section className="panel p-6">
      <h2 className="font-semibold">Scores relative to the image threshold</h2>
      <p className="mt-1 text-sm text-muted">Each reading uses its own detector threshold. Alarms require review to confirm a defect.</p>
      {['≤ 50%', '50–100%', '100–150%', '> 150%'].map((label, i) =>
        <div key={label} className="mt-5 grid grid-cols-[5rem_1fr_3rem] items-center gap-3 text-sm tabular-nums">
          <span>{label}</span>
          <div className="h-4 overflow-hidden rounded bg-slate-100">
            <div className={'h-full ' + (i < 2 ? 'bg-brand' : 'bg-orange-500')}
              style={{ width: (100 * data.distribution[i] / data.total) + '%' }} />
          </div>
          <strong className="text-right">{data.distribution[i]}</strong>
        </div>)}
    </section>
  </>
}

export function History({ analytics }: { analytics: boolean }) {
  const [model, setModel] = useState('')
  const [alarm, setAlarm] = useState('')
  const [offset, setOffset] = useState(0)
  const [attempt, refresh] = useState(0)
  const [data, setData] = useState<Summary>()
  const [failed, setFailed] = useState(false)
  const query = new URLSearchParams(alarm ? { model, alarm } : { model }).toString()

  useEffect(() => {
    const controller = new AbortController()
    historyPage(query, offset, controller.signal)
      .then(result => { if (!controller.signal.aborted) setData(result) })
      .catch(() => { if (!controller.signal.aborted) setFailed(true) })
    return () => controller.abort()
  }, [query, offset, attempt])

  function reload(start = 0) {
    setOffset(start)
    setFailed(false)
    setData(undefined)
    refresh(v => v + 1)
  }

  return <div className="space-y-5">
    <div className="flex flex-wrap items-center gap-3 text-sm">
      <select aria-label="Filter detector" className="max-w-full rounded-lg border border-line bg-white p-3"
        value={model} onChange={e => { setModel(e.target.value); reload() }}>
        <option value="">All detectors</option>
        {(data?.detectors ?? (model ? [model] : [])).map(name =>
          <option key={name} value={name}>{name.split('@')[0]} · {name.split('@')[1]?.slice(0, 8)}</option>)}
      </select>
      {!analytics && <select aria-label="Filter decision" className="rounded-lg border border-line bg-white p-3"
        value={alarm} onChange={e => { setAlarm(e.target.value); reload() }}>
        <option value="">All decisions</option><option value="true">Alarm</option><option value="false">Within threshold</option>
      </select>}
      <button aria-label="Refresh history" className="tool" onClick={() => reload()}><RefreshCw size={18} /></button>
      {data && data.total > 0 && data.total <= 10000 &&
        <a className="action sm:ml-auto" href={'/api/v1/history.csv?' + query} download><Download size={16} /> Export CSV</a>}
    </div>
    {failed ? <p role="alert">History unavailable. Check the service and refresh.</p>
      : !data ? <p role="status">Loading inspections…</p>
      : !data.total ? <p className="panel p-8">{model || alarm ? 'No matching inspections.' : 'Run an inspection to see results here.'}</p>
      : analytics ? <Analytics data={data} /> : <div className="panel overflow-hidden">
        <div className="overflow-auto">
          <table className="w-full text-left text-sm whitespace-nowrap tabular-nums">
            <thead><tr>{['Time (local)', 'Product', 'Detector', 'Score', 'Threshold', 'Decision'].map(h =>
              <th key={h} className="bg-slate-50 px-5 py-4 font-medium text-muted">{h}</th>)}</tr></thead>
            <tbody>{data.events.map(e => <tr key={e.id} className="border-t border-line">
              <td className="px-5 py-4">{new Date(e.inspected_at).toLocaleString()}</td>
              <td className="px-5 font-medium">{e.category}</td>
              <td className="px-5">{e.method} · {e.artifact_sha256.slice(0, 8)}</td>
              <td className="px-5">{e.score.toFixed(4)}</td><td className="px-5">{e.threshold.toFixed(4)}</td>
              <td className={'px-5 font-semibold ' + (e.anomalous ? 'text-orange-800' : 'text-emerald-800')}>
                {e.anomalous ? 'Alarm' : 'Within threshold'}</td>
            </tr>)}</tbody>
          </table>
        </div>
        <div className="flex items-center gap-4 border-t border-line p-5 text-sm">
          <span className="mr-auto">{offset + 1}–{offset + data.events.length} of {data.total}</span>
          <button disabled={!offset} className="text-brand disabled:text-muted" onClick={() => reload(offset - 20)}>Previous</button>
          <button disabled={offset + 20 >= data.total} className="text-brand disabled:text-muted" onClick={() => reload(offset + 20)}>Next</button>
        </div>
      </div>}
  </div>
}
