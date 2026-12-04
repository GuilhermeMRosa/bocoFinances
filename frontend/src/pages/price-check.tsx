import { useState } from 'react'
import { api, type Reference, type Settings } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { formatMoney, formatPercent, parseCents } from '@/lib/money'

export interface Checked extends Reference {
  ticker: string
}

/** Busca a cotação de referência. Falha não impede o lançamento. */
export function useReference() {
  const [reference, setReference] = useState<Checked | null>(null)
  const [failure, setFailure] = useState('')

  function lookup(ticker: string) {
    const wanted = ticker.trim().toUpperCase()
    setFailure('')
    if (!/^[A-Z0-9]{4,12}$/.test(wanted) || reference?.ticker === wanted) return
    setReference(null)
    api<Reference>(`/quotes/reference?ticker=${wanted}`).then(
      (found) => setReference({ ...found, ticker: wanted }),
      (reason: Error) => setFailure(reason.message),
    )
  }

  return { reference, failure, lookup }
}

export function PriceCheck(props: { reference: Checked | null; failure: string; price: string }) {
  const settings = useLoad<Settings | null>('/settings', null)
  const { reference, failure } = props
  const typed = parseCents(props.price)

  if (failure) {
    return <p className="text-sm text-muted-foreground">Sem conferência de preço: {failure}.</p>
  }
  if (!reference) return null

  const difference = typed ? (typed - reference.price_cents) / reference.price_cents : 0
  const limit = (settings.data?.price_warning_percent ?? 3) / 100
  const warn = Math.abs(difference) > limit

  return (
    <p role="status" className={`text-sm ${warn ? 'font-medium text-destructive' : ''}`}>
      Referência de {reference.ticker}: {formatMoney(reference.price_cents)} (atraso possível).
      {typed ? ` Diferença: ${formatPercent(difference)}.` : ''}
      {warn ? ' Atenção: confira o preço digitado. Dá para salvar mesmo assim.' : ''}
    </p>
  )
}
