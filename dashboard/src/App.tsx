import { ArrowUpRight, BookOpen, ScanLine } from 'lucide-react'
import { ServiceStatus } from './ServiceStatus'

export default function App() {
  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="shell flex min-h-18 flex-wrap items-center justify-between gap-x-4">
          <a href="/" className="flex items-center gap-2 text-2xl font-bold tracking-tight">
            <img src="/axial.svg" alt="" width="36" height="36" /> Axial
          </a>
          <nav className="order-last flex w-full gap-7 self-stretch text-sm font-medium sm:order-none sm:mr-auto sm:ml-8 sm:w-auto">
            <a className="flex items-center gap-2 border-b-[3px] border-brand py-3 text-brand"
              href="#inspection" aria-current="page"><ScanLine size={18} /> Inspection</a>
            <a className="flex items-center gap-2 pb-0.5 text-muted hover:text-brand"
              href="/api/docs" target="_blank" rel="noreferrer">
              <BookOpen size={17} /> API docs <ArrowUpRight size={14} />
            </a>
          </nav>
          <ServiceStatus />
        </div>
      </header>
      <main className="shell py-8 lg:py-10" id="inspection">
        <h1 className="text-3xl font-semibold tracking-tight">Inspection workspace</h1>
        <p className="mt-2 text-muted">No image loaded. Image analysis is unavailable.</p>
      </main>
    </>
  )
}
