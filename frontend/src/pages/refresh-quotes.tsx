import { RefreshCw } from 'lucide-react'
import { useState } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import { api, type RefreshResult } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'

function describe(result: RefreshResult): string {
  const parts = [`Atualizados: ${result.updated.length}`]
  if (result.recent.length) parts.push(`consultados há menos de 30 min: ${result.recent.length}`)
  if (result.failed.length) {
    const tickers = result.failed.map((f) => f.ticker).join(', ')
    const reasons = [...new Set(result.failed.map((f) => f.error))].join('; ')
    parts.push(`sem atualização: ${tickers} (${reasons})`)
  }
  return parts.join('. ')
}

export function RefreshQuotes({ onDone }: { onDone: () => void }) {
  const [message, setMessage] = useState('')
  const { error, busy, run } = useSubmit()

  function refresh() {
    setMessage('')
    run(async () => {
      setMessage(describe(await api<RefreshResult>('/quotes/refresh', 'POST')))
      onDone()
    })
  }

  return (
    <div className="flex flex-wrap items-center gap-3">
      <Button type="button" variant="outline" onClick={refresh} disabled={busy}>
        <RefreshCw aria-hidden="true" className={busy ? 'motion-safe:animate-spin' : ''} />
        {busy ? 'Atualizando...' : 'Atualizar cotações'}
      </Button>
      <p role="status" className="text-sm text-muted-foreground">
        {message}
      </p>
      <ErrorMessage>{error}</ErrorMessage>
    </div>
  )
}
