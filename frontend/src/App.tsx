import { useState, useSyncExternalStore } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import type { Owner } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { DistributePage } from '@/pages/distribute'
import { EntriesPage } from '@/pages/entries'
import { HistoryPage } from '@/pages/history'
import { ImportPage } from '@/pages/import'
import { PortfolioPage } from '@/pages/portfolio'
import { ReportsPage } from '@/pages/reports'

const pages = [
  { hash: '#carteira', name: 'Carteira' },
  { hash: '#distribuir', name: 'Distribuir' },
  { hash: '#lancamentos', name: 'Lançamentos' },
  { hash: '#relatorios', name: 'Relatórios' },
  { hash: '#importar', name: 'Importar' },
  { hash: '#historico', name: 'Histórico' },
]

function subscribe(onChange: () => void) {
  addEventListener('hashchange', onChange)
  return () => removeEventListener('hashchange', onChange)
}

function App() {
  const hash = useSyncExternalStore(subscribe, () => location.hash)
  const current = pages.find((p) => p.hash === hash) ?? pages[0]
  const owners = useLoad<Owner[]>('/owners', [])
  const [owner, setOwner] = useState<number | null>(null)
  const query = owner === null ? '' : `?owner=${owner}`

  return (
    <div className="mx-auto flex min-h-svh max-w-7xl flex-col gap-6 p-4 sm:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold">bocoFinances</h1>
        <nav aria-label="Principal" className="flex gap-4">
          {pages.map((p) => (
            <a
              key={p.hash}
              href={p.hash}
              aria-current={p === current ? 'page' : undefined}
              className="py-2 text-sm font-medium text-muted-foreground aria-[current=page]:text-primary aria-[current=page]:underline"
            >
              {p.name}
            </a>
          ))}
        </nav>
        {owners.data.length > 0 && ['#carteira', '#lancamentos', '#relatorios'].includes(current.hash) && (
          <div role="group" aria-label="Filtrar por carteira" className="flex flex-wrap gap-1">
            {[{ id: null, name: 'Todos' }, { id: 0, name: 'Conjunta' }, ...owners.data].map((f) => (
              <Button
                key={f.id ?? 'todos'}
                type="button"
                variant={owner === f.id ? 'default' : 'outline'}
                aria-pressed={owner === f.id}
                onClick={() => setOwner(f.id)}
              >
                {f.name}
              </Button>
            ))}
          </div>
        )}
      </header>
      <main className="flex flex-col gap-4">
        <h2 className="text-xl font-semibold">{current.name}</h2>
        <ErrorMessage>{owners.error}</ErrorMessage>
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
      </main>
    </div>
  )
}

export default App
