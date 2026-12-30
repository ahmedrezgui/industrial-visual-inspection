import { useCallback, useEffect, useRef, useState } from 'react'
import { Activity, ChevronDown, RefreshCw, X } from 'lucide-react'
import { getHealth, type Health } from './api'

type State =
  | { status: 'Checking API' }
  | { status: 'API online'; health: Health }
  | { status: 'API unavailable'; message: string }

const colors = {
  'Checking API': 'bg-slate-400',
  'API online': 'bg-emerald-500',
  'API unavailable': 'bg-amber-500',
}

export function ServiceStatus() {
  const [state, setState] = useState<State>({ status: 'Checking API' })
  const active = useRef<AbortController | null>(null)
  const dialog = useRef<HTMLDialogElement>(null)

  const check = useCallback(async () => {
    active.current?.abort()
    const controller = new AbortController()
    active.current = controller
    const timeout = setTimeout(() => controller.abort('timeout'), 5000)
    try {
      const health = await getHealth(controller.signal)
      if (!controller.signal.aborted) setState({ status: 'API online', health })
    } catch (error) {
      const { aborted, reason } = controller.signal
      if (aborted && reason !== 'timeout') return
      let message = 'Cannot reach the service. Check that the API is running.'
      if (aborted) message = 'The health check timed out.'
      else if (error instanceof SyntaxError) message = 'Invalid JSON from the service.'
      else if (error instanceof Error && !(error instanceof TypeError)) message = error.message
      setState({ status: 'API unavailable', message })
    } finally {
      clearTimeout(timeout)
    }
  }, [])

  useEffect(() => {
    const initial = setTimeout(check, 0)
    const timer = setInterval(check, 30_000)
    return () => {
      clearTimeout(initial)
      clearInterval(timer)
      active.current?.abort()
    }
  }, [check])

  return (
    <>
      <button aria-label={state.status} aria-haspopup="dialog" onClick={() => dialog.current?.showModal()}
        className="flex items-center gap-2.5 rounded-lg px-2 py-2 text-xs font-medium hover:bg-slate-100 sm:text-sm">
        <span className={`size-2 rounded-full ${colors[state.status]}`} />
        <span role="status">{state.status}</span>
        <ChevronDown size={15} />
      </button>
      <dialog ref={dialog} aria-labelledby="service-title"
        className="panel m-auto w-[min(92vw,420px)] p-6 backdrop:bg-slate-950/45">
        <div className="mb-5 flex items-center gap-3">
          <Activity className="text-brand" size={21} />
          <h2 id="service-title" className="text-lg font-semibold">Service health</h2>
          <button className="ml-auto p-1" aria-label="Close" onClick={() => dialog.current?.close()}>
            <X size={20} />
          </button>
        </div>
        <p className="font-medium">{state.status}</p>
        {state.status === 'API online' && (
          <p className="mt-1 text-sm text-muted">Version {state.health.version} · {state.health.environment}</p>
        )}
        {state.status === 'API unavailable' && <p role="alert" className="mt-1 text-sm text-muted">{state.message}</p>}
        <p className="my-5 text-sm text-muted">
          Checks the API every 30 seconds. Model availability is separate.
        </p>
        <button className="action" disabled={state.status === 'Checking API'}
          onClick={() => {
            setState({ status: 'Checking API' })
            void check()
          }}>
          <RefreshCw size={16} /> Check again
        </button>
      </dialog>
    </>
  )
}
