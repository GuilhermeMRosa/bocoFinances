import { Pencil } from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import {
  api,
  classNames,
  type FixedIncome,
  type Owner,
  type Position,
  type Shares,
  type Summary,
} from '@/lib/api'
import { classColors, type Slice, sliceNames } from '@/lib/classes'
import { useLoad, useSubmit } from '@/lib/hooks'
import { scopeOf, useWallets } from '@/lib/wallets'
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

function Figure(props: { label: string; value: string; detail: string; tone?: string }) {
  return (
    <div className="flex flex-col gap-1">
      <h3 className="text-sm text-white/70">{props.label}</h3>
      <p className={`money text-2xl font-semibold tracking-tight ${props.tone ?? ''}`}>
        {props.value}
      </p>
      <p className="text-xs leading-relaxed text-white/65">{props.detail}</p>
    </div>
  )
}

// no fundo escuro o verde e o vermelho precisam ser claros
const tone = (cents: number) => (cents > 0 ? 'text-[#7ee2b8]' : cents < 0 ? 'text-[#ffb4a8]' : '')

function Overview({ data }: { data: Summary }) {
  return (
    <section
      aria-label="Resumo da carteira"
      className="grid gap-8 rounded-3xl bg-[linear-gradient(135deg,#0b3b37,#0f766e)] p-6 text-white shadow-[0_20px_40px_-20px_rgb(15_118_110/0.55)] sm:p-8 lg:grid-cols-[1.1fr_2fr]"
    >
      <div className="flex flex-col justify-center gap-2">
        <h3 className="text-sm text-white/70">Valor da carteira</h3>
        <p className="money text-4xl font-bold tracking-tight sm:text-5xl">
          {formatMoney(data.value_cents)}
        </p>
        <p className="text-sm text-white/70">
          {data.missing_quotes
            ? `Sem cotação: ${data.missing_quotes}, contado pelo custo`
            : `Custo: ${formatMoney(data.cost_cents)}`}
        </p>
      </div>
      <div className="grid content-center gap-6 border-white/15 sm:grid-cols-3 lg:border-l lg:pl-8">
        <Figure
          label="Resultado em aberto"
          value={formatSigned(data.unrealized_cents)}
          tone={tone(data.unrealized_cents)}
          detail={
            data.quoted_cost_cents
              ? `${formatPercent(data.unrealized_cents / data.quoted_cost_cents)} sobre o custo cotado`
              : 'Nenhuma cotação informada'
          }
        />
        <Figure
          label="Resultado realizado"
          value={formatSigned(data.realized_cents)}
          tone={tone(data.realized_cents)}
          detail={`Fica na carteira. Proventos: ${formatMoney(data.dividends_cents)}`}
        />
        <Figure
          label="Aportado"
          value={formatMoney(data.contributed_cents)}
          detail={
            `Saldo: ${formatMoney(data.cash_cents)}` +
            (data.unsettled_sales_cents
              ? `, com ${formatMoney(data.unsettled_sales_cents)} de venda a receber`
              : '')
          }
        />
        {data.contributions.length > 1 && (
          <p className="border-t border-white/15 pt-4 text-sm text-white/75 sm:col-span-3">
            Aportes por pessoa:{' '}
            {data.contributions
              .map((c) => `${c.owner_name} ${formatMoney(c.contributed_cents)}`)
              .join(' · ')}
          </p>
        )}
      </div>
    </section>
  )
}

function QuoteForm({ position, onSaved }: { position: Position; onSaved: () => void }) {
  const [text, setText] = useState(
    position.quote_cents === null ? '' : centsToInput(position.quote_cents),
  )
  const [open, setOpen] = useState(position.quote_needs_review)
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

  const when = position.quote_at
    ? `${formatDate(position.quote_at)} ${position.quote_at.slice(11, 16)} · ${position.quote_source}`
    : ''

  if (!open) {
    return (
      <div className="flex flex-col items-end">
        <Button
          type="button"
          variant="ghost"
          aria-label={`Editar cotação de ${position.ticker}`}
          onClick={() => setOpen(true)}
          className="money gap-2"
        >
          {position.quote_cents === null ? (
            <span className="text-primary">Informar</span>
          ) : (
            formatMoney(position.quote_cents)
          )}
          <Pencil aria-hidden="true" className="size-3.5 text-muted-foreground" />
        </Button>
        {when && <span className="pr-3.5 text-xs text-muted-foreground">{when}</span>}
      </div>
    )
  }

  return (
    <form onSubmit={submit} className="flex flex-col items-end gap-1">
      <div className="flex justify-end gap-1">
        <Input
          autoFocus={!position.quote_needs_review}
          aria-label={`Cotação de ${position.ticker}`}
          aria-invalid={error ? true : undefined}
          inputMode="decimal"
          placeholder="0,00"
          className="w-24 bg-card text-right"
          value={text}
          onChange={(event) => {
            setText(event.target.value)
            clear()
          }}
          onKeyDown={(event) => event.key === 'Escape' && setOpen(false)}
        />
        <Button type="submit" disabled={busy}>
          Salvar
        </Button>
      </div>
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
  const [active, setActive] = useState<Slice | null>(null)
  const slices = summary.distribution
  const shown = slices.find((d) => d.asset_class === active)
  const gap = slices.length > 1 ? 0.8 : 0
  const parts = slices.map((d, index) => ({
    ...d,
    size: (d.value_cents / summary.value_cents) * 100,
    start:
      (slices.slice(0, index).reduce((total, s) => total + s.value_cents, 0) /
        summary.value_cents) *
      100,
  }))

  return (
    <Card>
      <CardHeader>
        <CardTitle>Distribuição por classe</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-1 flex-wrap items-center justify-center gap-6">
        <div className="relative size-44 shrink-0">
          <svg viewBox="0 0 42 42" aria-hidden="true" className="size-full -rotate-90">
            {parts.map((d) => (
              <circle
                key={d.asset_class}
                cx="21"
                cy="21"
                r="15.915"
                fill="none"
                stroke={classColors[d.asset_class]}
                strokeWidth={active === d.asset_class ? 7 : 5.5}
                strokeDasharray={`${Math.max(d.size - gap, 0.1)} ${100 - Math.max(d.size - gap, 0.1)}`}
                strokeDashoffset={-d.start}
                opacity={active && active !== d.asset_class ? 0.35 : 1}
                className="transition-all"
                onMouseEnter={() => setActive(d.asset_class)}
                onMouseLeave={() => setActive(null)}
              />
            ))}
          </svg>
          <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
            <span className="max-w-24 text-xs text-muted-foreground">
              {shown ? sliceNames[shown.asset_class] : 'Total'}
            </span>
            <span className="money text-base font-semibold">
              {formatMoney(shown ? shown.value_cents : summary.value_cents)}
            </span>
          </div>
        </div>
        <ul className="flex min-w-48 flex-1 flex-col text-sm">
          {parts.map((d) => (
            <li
              key={d.asset_class}
              onMouseEnter={() => setActive(d.asset_class)}
              onMouseLeave={() => setActive(null)}
              className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 transition-colors hover:bg-muted"
            >
              <span
                aria-hidden="true"
                className="size-3 rounded-full"
                style={{ background: classColors[d.asset_class] }}
              />
              <span className="flex-1">{sliceNames[d.asset_class]}</span>
              <span className="money font-semibold">{formatPercent(d.size / 100)}</span>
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
    <Table aria-label="Posições">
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
              <div className="flex items-center gap-3">
                <span
                  aria-hidden="true"
                  className="flex size-9 items-center justify-center rounded-xl text-xs font-bold text-foreground"
                  style={{
                    background: `color-mix(in srgb, ${classColors[p.asset_class]} 20%, white)`,
                  }}
                >
                  {p.ticker.slice(0, 2)}
                </span>
                <div>
                  <div className="font-semibold text-foreground">{p.ticker}</div>
                  <div className="text-xs font-normal text-muted-foreground">
                    {classNames[p.asset_class]}
                  </div>
                </div>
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
              {p.value_cents === null ? (
                <span className="text-xs font-normal text-muted-foreground">sem cotação</span>
              ) : (
                formatMoney(p.value_cents)
              )}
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

function WalletShares(props: {
  walletId: number
  owners: Owner[]
  evenEmpty: boolean
  version: string
}) {
  // o parâmetro v só serve para consultar de novo quando os totais mudam
  const shares = useLoad<Shares | null>(`/shares?wallet=${props.walletId}&v=${props.version}`, null)
  if (!shares.data) return <ErrorMessage>{shares.error}</ErrorMessage>
  if (!shares.data.people.length && !props.evenEmpty) return null
  return <SharesCard shares={shares.data} owners={props.owners} onChanged={shares.reload} />
}

export function PortfolioPage({ query, owners }: { query: string; owners: Owner[] }) {
  const wallets = useWallets()
  const fixed = useLoad<FixedIncome[]>(`/fixed-income${query}`, [])
  const summary = useLoad<Summary | null>(`/summary${query}`, null)
  const positions = useLoad<Position[]>(`/positions${query}`, [])
  const data = summary.data

  function reload() {
    summary.reload()
    positions.reload()
    fixed.reload()
  }

  if (!data) return <ErrorMessage>{summary.error}</ErrorMessage>

  const shown = wallets.list.filter(
    (w) => query === '' || query === `?owner=${scopeOf(w.id)}`,
  )

  return (
    <div className="flex flex-col gap-5">
      <ErrorMessage>{summary.error || positions.error || fixed.error}</ErrorMessage>
      <Overview data={data} />
      <div className="grid gap-5 lg:grid-cols-2">
        {data.distribution.length > 0 && <Distribution summary={data} />}
        {shown.map((w) => (
          <WalletShares
            key={w.id}
            walletId={w.id}
            owners={owners}
            evenEmpty={query !== ''}
            version={`${data.value_cents}.${data.cash_cents}`}
          />
        ))}
      </div>
      <Card>
        <CardHeader className="flex flex-wrap items-center justify-between gap-3">
          <CardTitle>Posições</CardTitle>
          {positions.data.length > 0 && <RefreshQuotes onDone={reload} />}
        </CardHeader>
        <CardContent>
          <Positions positions={positions.data} total={data.value_cents} onSaved={reload} />
        </CardContent>
      </Card>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <FixedIncomeCard items={fixed.data} owners={owners} onChanged={reload} />
        <CashStatementCard query={query} version={data.cash_cents} />
      </div>
    </div>
  )
}
