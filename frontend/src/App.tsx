import { ChartColumn, History, ListPlus, Split, Upload, Wallet } from 'lucide-react'
import { useState, useSyncExternalStore } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import type { Owner } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { JointWallet } from '@/lib/joint'
import { DistributePage } from '@/pages/distribute'
import { EntriesPage } from '@/pages/entries'
import { HistoryPage } from '@/pages/history'
import { ImportPage } from '@/pages/import'
import { PortfolioPage } from '@/pages/portfolio'
import { ReportsPage } from '@/pages/reports'

const pages = [
  { hash: '#carteira', name: 'Carteira', icon: Wallet },
  { hash: '#distribuir', name: 'Distribuir', icon: Split },
  { hash: '#lancamentos', name: 'Lançamentos', icon: ListPlus },
  { hash: '#relatorios', name: 'Relatórios', icon: ChartColumn },
  { hash: '#importar', name: 'Importar', icon: Upload },
  { hash: '#historico', name: 'Histórico', icon: History },
]

function subscribe(onChange: () => void) {
  addEventListener('hashchange', onChange)
  return () => removeEventListener('hashchange', onChange)
}

function App() {
  const hash = useSyncExternalStore(subscribe, () => location.hash)
  const current = pages.find((p) => p.hash === hash) ?? pages[0]
  const owners = useLoad<Owner[]>('/owners', [])
  const joint = useLoad<{ name: string }>('/joint-wallet', { name: 'Conjunta' })
  const [owner, setOwner] = useState<number | null>(null)
  const query = owner === null ? '' : `?owner=${owner}`

  return (
    <JointWallet value={{ name: joint.data.name, reload: joint.reload }}>
    <div className="min-h-svh">
      <header className="sticky top-0 z-10 border-b bg-card/85 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-1 px-4 py-2.5 sm:px-8">
          <a href="#carteira" className="flex items-center gap-2.5">
            <img src="/favicon.svg" alt="" className="size-8" />
            <h1 className="text-lg font-bold">
              boco<span className="text-primary">Finances</span>
            </h1>
          </a>
          <nav aria-label="Principal" className="grid w-full grid-cols-3 gap-1 py-1 md:flex md:w-auto">
            {pages.map((p) => (
              <a
                key={p.hash}
                href={p.hash}
                aria-current={p === current ? 'page' : undefined}
                className="flex h-9 items-center justify-center gap-1.5 rounded-lg px-2 lg:px-3 text-sm font-medium text-muted-foreground transition-colors hover:bg-muted hover:text-foreground aria-[current=page]:bg-primary/10 aria-[current=page]:text-primary"
              >
                <p.icon aria-hidden="true" className="size-4 shrink-0" />
                {p.name}
              </a>
            ))}
          </nav>
        </div>
      </header>
      <main className="mx-auto flex max-w-6xl flex-col gap-5 px-4 py-6 sm:px-8 sm:py-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-3xl font-bold">{current.name}</h2>
          {owners.data.length > 0 &&
            ['#carteira', '#lancamentos', '#relatorios'].includes(current.hash) && (
              <div
                role="group"
                aria-label="Filtrar por carteira"
                className="flex w-full gap-1 overflow-x-auto rounded-xl bg-card p-1 shadow-sm ring-1 ring-foreground/6 *:flex-1 *:px-2 sm:w-auto sm:*:px-3.5"
              >
                {[{ id: null, name: 'Todos' }, { id: 0, name: joint.data.name }, ...owners.data].map(
                  (f) => (
                    <Button
                      key={f.id ?? 'todos'}
                      type="button"
                      variant={owner === f.id ? 'default' : 'ghost'}
                      aria-pressed={owner === f.id}
                      onClick={() => setOwner(f.id)}
                    >
                      {f.name}
                    </Button>
                  ),
                )}
              </div>
            )}
        </div>
        <ErrorMessage>{owners.error}</ErrorMessage>
        <div key={current.hash} className="enter flex flex-col gap-5">
        {current.hash === '#carteira' ? (
          <PortfolioPage key={query} query={query} owners={owners.data} />
        ) : current.hash === '#distribuir' ? (
          <DistributePage />
        ) : current.hash === '#relatorios' ? (
          <ReportsPage key={query} query={query} />
        ) : current.hash === '#importar' ? (
          <ImportPage owners={owners.data} />
        ) : current.hash === '#historico' ? (
          <HistoryPage />
        ) : (
          <EntriesPage
            key={query}
            query={query}
            owners={owners.data}
            onOwnersChanged={owners.reload}
          />
        )}
        </div>
      </main>
    </div>
    </JointWallet>
  )
}

export default App
