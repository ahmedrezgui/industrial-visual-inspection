import { useState, useEffect } from 'react'
import { Performance } from './Performance'
import { History } from './History'
import { Gauge, ChartColumn, Clock3, ArrowUpRight, BookOpen, ScanLine } from 'lucide-react'
import { ServiceStatus } from './ServiceStatus'
import { Workspace } from './Workspace'

const pages = [
  { key: 'inspection', name: 'Inspection', icon: ScanLine, title: 'Inspection workspace', help: 'Choose a product image and inspect it with a matching detector.' },
  { key: 'history', name: 'History', icon: Clock3, title: 'Inspection history', help: 'Review saved decisions. Images and filenames are discarded.' },
  { key: 'models', name: 'Models', icon: Gauge, title: 'Model performance', help: 'Recorded MVTec AD test results on 161 images. These runs are independent of live inspections.' },
  { key: 'analytics', name: 'Analytics', icon: ChartColumn, title: 'Quality analytics', help: 'Monitor inspection volume and model alarms across saved inspections.' },
]

export default function App() {
  const [hash, setHash] = useState(location.hash)
  useEffect(() => {
    const sync = () => setHash(location.hash)
    window.addEventListener('hashchange', sync)
    return () => window.removeEventListener('hashchange', sync)
  }, [])
  const page = pages.find(item => '#' + item.key === hash) ?? pages[0]
  return (
    <>
      <header className="border-b border-line bg-white">
        <div className="shell flex min-h-18 flex-wrap items-center justify-between gap-x-4 pt-3 sm:pt-0">
          <a href="/" className="flex items-center gap-2 text-2xl font-bold tracking-tight">
            <img src="/axial.svg" alt="" width="36" height="36" /> Axial
          </a>
          <nav className="order-last flex w-full flex-wrap gap-x-4 self-stretch text-sm font-medium lg:order-none lg:mr-auto lg:ml-8 lg:w-auto lg:gap-7">
            {pages.map(({ key, icon: Icon, name }) => <a key={key}
              className="flex items-center gap-2 border-b-[3px] border-transparent py-3 text-muted hover:text-brand aria-[current=page]:border-brand aria-[current=page]:text-brand"
              href={'#' + key} aria-current={page.key === key ? 'page' : undefined}><Icon size={17} className="hidden sm:block" />{name}</a>)}
            <a className="hidden items-center gap-2 pb-0.5 md:flex text-muted hover:text-brand"
              href="/api/docs" target="_blank" rel="noreferrer">
              <BookOpen size={17} /> API docs <ArrowUpRight size={14} />
            </a>
          </nav>
          <ServiceStatus />
        </div>
      </header>
      <main className="shell py-6 lg:py-7 [@media(min-height:820px)]:py-10" id={page.key}>
        <h1 className="text-3xl font-semibold tracking-tight">{page.title}</h1>
        <p className="mt-2 mb-5 text-[15px] text-muted [@media(min-height:820px)]:mb-7">{page.help}</p>
        {page.key === 'inspection' ? <Workspace /> : page.key === 'models' ? <Performance /> : <History key={page.key} analytics={page.key === 'analytics'} />}
      </main>
    </>
  )
}
