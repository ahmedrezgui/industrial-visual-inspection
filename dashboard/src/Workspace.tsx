import { useEffect, useRef, useState } from 'react'
import {
  ClipboardCheck, FileImage, Grid2X2, Image as ImageIcon, Maximize, Minimize,
  ScanSearch, ShieldCheck, Trash2, Upload,
} from 'lucide-react'

import { Inspection, Layers } from './Inspection'
import type { Result } from './prediction'

type Preview = {
  file: File
  url: string
  dimensions?: string
}

function ImageDetails({ image }: { image: Preview | null }) {
  const fields = [
    ['File name', image?.file.name],
    ['Format', image?.file.type.split('/')[1].toUpperCase()],
    ['Dimensions', image?.dimensions],
    ['File size', image && `${(image.file.size / 1024).toLocaleString(undefined, {
      maximumFractionDigits: 1,
    })} KB`],
  ]

  return (
    <section className="panel">
      <h2 className="panel-title"><FileImage size={19} /> Image details</h2>
      <dl className="space-y-5 p-6 text-sm">
        {fields.map(([label, value]) => (
          <div key={label} className="flex items-start justify-between gap-4">
            <dt className="shrink-0 text-muted">{label}</dt>
            <dd className="text-right font-medium wrap-anywhere">{value ?? '—'}</dd>
          </div>
        ))}
      </dl>
    </section>
  )
}

function Results() {
  return (
    <section className="panel flex flex-col">
      <h2 className="panel-title"><ClipboardCheck size={19} /> Inspection results</h2>
      <div className="flex flex-1 flex-col items-center justify-center px-7 py-8 text-center">
        <div className="mb-4 rounded-full bg-slate-100 p-3 text-slate-500">
          <ScanSearch size={26} />
        </div>
        <h3 className="font-semibold">No results available</h3>
        <p className="mt-2 max-w-64 text-sm leading-relaxed text-muted">
          Choose a product image, then select a matching detector to inspect it.
        </p>
      </div>
    </section>
  )
}

export function Workspace() {
  const [result, setResult] = useState<Result | null>(null)
  const [view, setView] = useState<'original' | 'overlay' | 'heatmap' | 'mask'>('original')
  function update(value: Result | null) {
    setResult(value)
    setView(value ? 'overlay' : 'original')
  }
  const [image, setImage] = useState<Preview | null>(null)
  const [error, setError] = useState('')
  const [grid, setGrid] = useState(true)
  const [dragging, setDragging] = useState(false)
  const [expanded, setExpanded] = useState(false)
  const picker = useRef<HTMLInputElement>(null)
  const viewer = useRef<HTMLElement>(null)
  const url = image?.url

  useEffect(() => () => {
    if (url) URL.revokeObjectURL(url)
  }, [url])

  useEffect(() => {
    function syncFullscreen() {
      setExpanded(document.fullscreenElement === viewer.current)
    }
    document.addEventListener('fullscreenchange', syncFullscreen)
    return () => document.removeEventListener('fullscreenchange', syncFullscreen)
  }, [])

  function select(files: FileList) {
    const file = files[0]
    if (files.length !== 1) return setError('Select one image at a time.')
    if (!['image/png', 'image/jpeg'].includes(file.type)) return setError('Choose a PNG or JPEG image.')
    if (file.size > 10 * 1024 * 1024) return setError('Choose an image up to 10 MB.')
    setError('')
    update(null)
    setImage({ file, url: URL.createObjectURL(file) })
  }

  const fullscreenLabel = expanded ? 'Exit full screen' : 'Full screen'

  return (
    <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(320px,30%)]">
      <section ref={viewer} className="panel flex min-h-[500px] min-w-0 flex-col overflow-hidden"
        aria-label="Image viewer">
        <div className="flex items-center justify-between pr-3">
          <h2 className="panel-title border-none"><ImageIcon size={19} /> Image viewer</h2>
          <div className="flex gap-1">
            {image && (
              <button className="tool" title="Remove image" aria-label="Remove image"
                onClick={() => { setImage(null); update(null); setError('') }}>
                <Trash2 size={17} />
              </button>
            )}
            <button className="tool" title="Toggle grid" aria-label="Toggle grid"
              aria-pressed={grid} onClick={() => setGrid(!grid)}>
              <Grid2X2 size={17} />
            </button>
            {document.fullscreenEnabled && (
              <button className="tool" title={fullscreenLabel} aria-label={fullscreenLabel}
                onClick={async () => {
                  try {
                    if (expanded) await document.exitFullscreen()
                    else await viewer.current?.requestFullscreen()
                  } catch {
                    setError('Full screen is unavailable in this browser.')
                  }
                }}>
                {expanded ? <Minimize size={18} /> : <Maximize size={18} />}
              </button>
            )}
          </div>
        </div>
        {result && <Layers result={result} view={view} change={setView} />}
        <input type="file" hidden accept="image/jpeg,image/png" ref={picker} aria-label="Product image"
          onChange={({ target }) => {
            if (target.files?.length) select(target.files)
            target.value = ''
          }} />
        <div className={`viewer ${grid ? 'with-grid' : ''} ${dragging ? 'ring-4 ring-blue-400 ring-inset' : ''}`}
          onDragOver={event => { event.preventDefault(); setDragging(true) }}
          onDragLeave={event => {
            if (!event.currentTarget.contains(event.relatedTarget as Node | null)) setDragging(false)
          }}
          onDrop={event => {
            event.preventDefault()
            setDragging(false)
            select(event.dataTransfer.files)
          }}>
          {result && view !== 'original' ? (
            <img className="absolute inset-0 size-full object-contain" alt={view} src={result[view]} />
          ) : image ? (
            <>
              {!image.dimensions && <p role="status">Loading preview…</p>}
              <img key={image.url} className="absolute inset-0 size-full object-contain"
                src={image.url} alt={`Preview of ${image.file.name}`}
                onLoad={({ currentTarget }) => {
                  const { naturalWidth, naturalHeight } = currentTarget
                  setImage({ ...image, dimensions: `${naturalWidth} × ${naturalHeight} px` })
                }}
                onError={() => {
                  setImage(null)
                  setError('Cannot decode this image. Choose a valid PNG or JPEG.')
                }} />
            </>
          ) : (
            <div className="flex flex-col items-center px-5 py-10 text-center">
              <img src="/flange.svg" alt="" className="mb-4 w-56 sm:w-64" />
              <h3 className="text-xl font-semibold tracking-tight sm:text-2xl">Drop a product image here</h3>
              <p className="mt-2 text-sm text-slate-300">PNG or JPEG, up to 10 MB</p>
              <button className="action mt-6 bg-blue-600 hover:bg-blue-500" onClick={() => picker.current?.click()}>
                <Upload size={17} /> Browse files
              </button>
            </div>
          )}
        </div>
        {error && <p role="alert" className="bg-red-50 px-5 py-3 text-sm text-red-800">{error}</p>}
        <div className="flex min-h-12 items-center justify-between gap-2 px-5 text-xs text-muted sm:text-[13px]">
          <span className="flex items-center gap-2"><ShieldCheck size={16} /> Sent only on inspection</span>
          {image && (
            <button className="py-2 font-semibold text-brand hover:underline" onClick={() => picker.current?.click()}>
              Replace image
            </button>
          )}
        </div>
      </section>
      <div className="grid min-w-0 gap-6 sm:grid-cols-2 lg:grid-cols-1 lg:grid-rows-[auto_1fr]">
        <ImageDetails image={image} />
        {image?.dimensions ? <Inspection key={image.url} file={image.file} result={result} update={update} /> : <Results />}
      </div>
    </div>
  )
}
