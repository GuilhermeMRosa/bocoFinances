import { useState } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import type { CashStatement } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { formatMoney, formatSigned, parseCents, today } from '@/lib/money'

function Line({ label, value, strong }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={`flex justify-between gap-4 py-1.5 ${strong ? 'font-semibold' : ''}`}>
      <dt>{label}</dt>
      <dd className="text-right tabular-nums">{value}</dd>
    </div>
  )
}

export function CashStatementCard({ query, version }: { query: string; version: unknown }) {
  const [until, setUntil] = useState(today())
  const [real, setReal] = useState('')
  const path = `/reports/cash${query ? `${query}&` : '?'}until=${until || today()}`
  // version muda quando a carteira é recarregada, e a chave refaz a consulta
  return (
    <Card>
      <CardHeader>
        <CardTitle>Conferência do saldo</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-4">
          <Field id="cash-until" label="Até o dia">
            <Input
              id="cash-until"
              type="date"
              value={until}
              onChange={(event) => setUntil(event.target.value)}
              className="w-44 bg-card"
            />
          </Field>
          <Field id="cash-real" label="Saldo que a corretora mostra (R$)">
            <Input
              id="cash-real"
              inputMode="decimal"
              value={real}
              onChange={(event) => setReal(event.target.value)}
              className="w-44 bg-card"
            />
          </Field>
        </div>
        <Lines key={`${path}|${String(version)}`} path={path} real={parseCents(real)} />
      </CardContent>
    </Card>
  )
}

function Lines({ path, real }: { path: string; real: number | null }) {
  const report = useLoad<CashStatement | null>(path, null)
  const data = report.data
  if (!data) return <ErrorMessage>{report.error}</ErrorMessage>

  const expected = data.balance_cents - data.unsettled_sales_cents
  return (
    <>
      <dl className="max-w-md divide-y text-sm">
        {data.people.map((p) => (
          <Line key={p.name} label={`Colocado por ${p.name}`} value={formatMoney(p.amount_cents)} />
        ))}
        <Line label="Total colocado" value={formatMoney(data.contributed_cents)} strong />
        <Line label="+ Vendas" value={formatMoney(data.sales_cents)} />
        <Line label="+ Proventos" value={formatMoney(data.dividends_cents)} />
        <Line label="− Compras" value={formatMoney(data.purchases_cents)} />
        <Line label="− Taxas" value={formatMoney(data.fees_cents)} />
        <Line label="− Aplicado em renda fixa" value={formatMoney(data.fixed_income_cents)} />
        <Line label="= Saldo" value={formatMoney(data.balance_cents)} strong />
        {data.unsettled_sales_cents > 0 && (
          <Line label="do qual ainda a receber" value={formatMoney(data.unsettled_sales_cents)} />
        )}
      </dl>
      {real !== null && (
        <p role="status" className="text-sm">
          {real === expected
            ? 'Confere com a corretora.'
            : `Diferença para a corretora: ${formatSigned(real - expected)}. Procure lançamento faltando, repetido ou com preço errado.`}
        </p>
      )}
    </>
  )
}
