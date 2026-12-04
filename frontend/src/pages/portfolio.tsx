import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  api,
  type AssetClass,
  classNames,
  type FixedIncome,
  type Owner,
  type Position,
  type Shares,
  type Summary,
} from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import {
  centsToInput,
  formatDate,
  formatMoney,
  formatPercent,
  formatQuantity,
  formatSigned,
  parseCents,
  resultColor,
} from '@/lib/money'
import { CashStatementCard } from '@/pages/cash-statement'
import { FixedIncomeCard } from '@/pages/fixed-income'
import { RefreshQuotes } from '@/pages/refresh-quotes'
import { SharesCard } from '@/pages/shares'

const sliceNames: Record<AssetClass | 'fixed', string> = { ...classNames, fixed: 'Renda fixa' }

const classColors: Record<AssetClass | 'fixed', string> = {
  fixed: '#8b5cf6',
  fii: '#0f766e',
  stock: '#e0a93b',
  etf: '#4f6bbd',
  bdr: '#6b7280',
  crypto: '#d9480f',
}

function Stat(props: { label: string; value: string; detail: string; color?: string }) {
  return (
    <Card>
      <CardContent className="flex flex-col gap-1">
        <h3 className="text-sm text-muted-foreground">{props.label}</h3>
        <p className={`text-2xl font-bold ${props.color ?? ''}`}>{props.value}</p>
        <p className="text-sm text-muted-foreground">{props.detail}</p>
      </CardContent>
    </Card>
  )
}

function QuoteForm({ position, onSaved }: { position: Position; onSaved: () => void }) {
  const [text, setText] = useState(
    position.quote_cents === null ? '' : centsToInput(position.quote_cents),
  )
  const { error, busy, run, clear } = useSubmit()

  function submit(event: FormEvent) {
    event.preventDefault()
    run(async () => {
      const cents = parseCents(text)
      if (!cents) throw new Error('Use o formato 10,50')
      await api(`/assets/${position.asset_id}/quote`, 'PUT', { price_cents: cents })
      onSaved()
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col items-end gap-1">
      <div className="flex justify-end gap-1">
        <Input
          aria-label={`Cotação de ${position.ticker}`}
          aria-invalid={error ? true : undefined}
          inputMode="decimal"
          className="w-24 bg-card text-right"
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            clear()
          }}
        />
        <Button type="submit" variant="outline" disabled={busy}>
          Salvar
        </Button>
      </div>
      {position.quote_at && (
        <span className="max-w-48 truncate text-xs text-muted-foreground">
          {formatDate(position.quote_at)} {position.quote_at.slice(11, 16)} ·{' '}
          {position.quote_source}
        </span>
      )}
      {position.quote_needs_review && (
        <span className="text-xs font-medium text-destructive">
          Variação grande: confira e clique em Salvar
        </span>
      )}
      <ErrorMessage>{error}</ErrorMessage>
    </form>
  )
}

function Distribution({ summary }: { summary: Summary }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Distribuição por classe</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <div aria-hidden="true" className="flex h-3.5 gap-0.5 overflow-hidden rounded-full">
          {summary.distribution.map((d) => (
            <div
              key={d.asset_class}
              style={{ flex: `${d.value_cents} 1 0`, background: classColors[d.asset_class] }}
            />
          ))}
        </div>
        <ul className="flex flex-wrap gap-6 text-sm">
          {summary.distribution.map((d) => (
            <li key={d.asset_class} className="flex items-center gap-2">
              <span
                className="size-2.5 rounded-sm"
                style={{ background: classColors[d.asset_class] }}
              />
              {sliceNames[d.asset_class]} · {formatPercent(d.value_cents / summary.value_cents)}
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}

function Positions(props: { positions: Position[]; total: number; onSaved: () => void }) {
  const { positions, total, onSaved } = props
  if (positions.length === 0) {
    return (
      <p className="text-sm text-muted-foreground">
        Nenhuma posição aberta. Registre uma compra em{' '}
        <a className="underline" href="#lancamentos">
          Lançamentos
        </a>
        .
      </p>
    )
  }

  return (
    <Table>
      <TableCaption className="caption-top text-left font-medium text-foreground">
        Posições
      </TableCaption>
      <TableHeader>
        <TableRow>
          <TableHead>Ativo</TableHead>
          <TableHead className="text-right">Qtd</TableHead>
          <TableHead className="text-right">Preço médio</TableHead>
          <TableHead className="text-right">Cotação</TableHead>
          <TableHead className="text-right">Valor atual</TableHead>
          <TableHead className="text-right">% do total</TableHead>
          <TableHead className="text-right">Resultado</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {positions.map((p) => (
          <TableRow key={p.asset_id}>
            <TableHead scope="row">
              <div className="font-semibold">{p.ticker}</div>
              <div className="text-xs font-normal text-muted-foreground">
                {classNames[p.asset_class]}
              </div>
            </TableHead>
            <TableCell className="text-right">
              {formatQuantity(p.quantity, p.asset_class)}
            </TableCell>
            <TableCell className="text-right">{formatMoney(p.average_price_cents)}</TableCell>
            <TableCell className="text-right">
              <QuoteForm key={p.quote_at} position={p} onSaved={onSaved} />
            </TableCell>
            <TableCell className="text-right font-semibold">
              {p.value_cents === null ? 'sem cotação' : formatMoney(p.value_cents)}
            </TableCell>
            <TableCell className="text-right">
              {formatPercent((p.value_cents ?? p.cost_cents) / total)}
            </TableCell>
            <TableCell
              className={`text-right font-semibold ${resultColor(p.unrealized_cents ?? 0)}`}
            >
              {p.unrealized_cents !== null && (
                <>
                  {formatSigned(p.unrealized_cents)}
                  <div className="text-xs">{formatPercent(p.unrealized_cents / p.cost_cents)}</div>
                </>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

export function PortfolioPage({ query, owners }: { query: string; owners: Owner[] }) {
  const shares = useLoad<Shares | null>('/shares', null)
  const fixed = useLoad<FixedIncome[]>(`/fixed-income${query}`, [])
  const summary = useLoad<Summary | null>(`/summary${query}`, null)
  const positions = useLoad<Position[]>(`/positions${query}`, [])
  const data = summary.data

  function reload() {
    summary.reload()
    positions.reload()
    shares.reload()
    fixed.reload()
  }

  if (!data) return <ErrorMessage>{summary.error}</ErrorMessage>

  const valueDetail = data.missing_quotes
    ? `Sem cotação: ${data.missing_quotes}, contado pelo custo`
    : `Custo: ${formatMoney(data.cost_cents)}`

  return (
    <div className="flex flex-col gap-4">
      <ErrorMessage>{summary.error || positions.error || shares.error || fixed.error}</ErrorMessage>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Valor da carteira"
          value={formatMoney(data.value_cents)}
          detail={valueDetail}
        />
        <Stat
          label="Resultado em aberto"
          value={formatSigned(data.unrealized_cents)}
          color={resultColor(data.unrealized_cents)}
          detail={
            data.quoted_cost_cents
              ? `${formatPercent(data.unrealized_cents / data.quoted_cost_cents)} sobre o custo cotado`
              : 'Nenhuma cotação informada'
          }
        />
        <Stat
          label="Resultado realizado"
          value={formatSigned(data.realized_cents)}
          color={resultColor(data.realized_cents)}
          detail={`Fica na carteira, não é retirada. Proventos: ${formatMoney(data.dividends_cents)}`}
        />
        <Stat
          label="Aportado"
          value={formatMoney(data.contributed_cents)}
          detail={
            `Saldo: ${formatMoney(data.cash_cents)}` +
            (data.unsettled_sales_cents
              ? `, com ${formatMoney(data.unsettled_sales_cents)} de venda a receber`
              : '')
          }
        />
      </div>
      {data.contributions.length > 1 && (
        <p className="text-sm text-muted-foreground">
          Aportes por pessoa:{' '}
          {data.contributions
            .map((c) => `${c.owner_name} ${formatMoney(c.contributed_cents)}`)
            .join(' · ')}
        </p>
      )}
      {(query === '' || query === '?owner=0') && !!shares.data?.people.length && (
        <SharesCard shares={shares.data} owners={owners} onChanged={shares.reload} />
      )}
      <CashStatementCard query={query} version={data.cash_cents} />
      {data.distribution.length > 0 && <Distribution summary={data} />}
      <Card>
        <CardContent className="flex flex-col gap-3">
          {positions.data.length > 0 && <RefreshQuotes onDone={reload} />}
          <Positions positions={positions.data} total={data.value_cents} onSaved={reload} />
        </CardContent>
      </Card>
      <FixedIncomeCard items={fixed.data} owners={owners} onChanged={reload} />
    </div>
  )
}
