import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field, Select } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Asset, type AssetClass, classNames, type Summary } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import { scopeOf, useWallets } from '@/lib/wallets'
import { formatMoney, formatPercent, parseCents, today } from '@/lib/money'

interface Row {
  key: number
  ticker: string
  asset_class: AssetClass
  quantity: string
  price: string
}

const emptyRow = (key: number): Row => ({
  key,
  ticker: '',
  asset_class: 'stock',
  quantity: '',
  price: '',
})

const rowTotal = (row: Row) => (Number(row.quantity) || 0) * (parseCents(row.price) ?? 0)

export function DistributePage() {
  const wallets = useWallets()
  const [walletId, setWalletId] = useState(0)

  return (
    <div className="flex flex-col gap-5">
      {wallets.list.length > 1 && (
        <div className="max-w-xs">
          <Field id="distribute-wallet" label="Carteira">
            <Select
              id="distribute-wallet"
              value={walletId}
              onChange={(event) => setWalletId(Number(event.target.value))}
            >
              {wallets.list.map((w) => (
                <option key={w.id} value={w.id}>
                  {w.name}
                </option>
              ))}
            </Select>
          </Field>
        </div>
      )}
      <Distribute key={walletId} walletId={walletId} />
    </div>
  )
}

function Distribute({ walletId }: { walletId: number }) {
  const name = useWallets().nameOf(walletId)
  const summary = useLoad<Summary | null>(`/summary?owner=${scopeOf(walletId)}`, null)
  const assets = useLoad<Asset[]>('/assets', [])
  const [rows, setRows] = useState([emptyRow(0)])
  const [saved, setSaved] = useState('')
  const { error, busy, run } = useSubmit()

  const balance = summary.data?.cash_cents ?? 0
  const used = rows.reduce((total, row) => total + rowTotal(row), 0)
  const left = balance - used

  function change(key: number, changes: Partial<Row>) {
    setSaved('')
    setRows((current) => current.map((r) => (r.key === key ? { ...r, ...changes } : r)))
  }

  // cripto é comprada em fração: entra pelo formulário de lançamento
  const listed = assets.data.filter((a) => a.asset_class !== 'crypto')

  function changeTicker(key: number, ticker: string) {
    const base = ticker.trim().toUpperCase().replace(/^([A-Z]{4}\d{1,2})F$/, '$1')
    const known = listed.find((a) => a.ticker === base)
    change(key, known ? { ticker, asset_class: known.asset_class } : { ticker })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const date = new FormData(event.currentTarget).get('date')
    run(async () => {
      const items = rows.map((row) => {
        const price_cents = parseCents(row.price)
        if (!price_cents) throw new Error(`Preço de ${row.ticker}: use o formato 10,50`)
        return {
          ticker: row.ticker,
          asset_class: row.asset_class,
          quantity: Number(row.quantity),
          price_cents,
        }
      })
      await api('/transactions/batch', 'POST', { date, items, wallet_id: walletId })
      setRows([emptyRow(0)])
      setSaved(`${items.length} compra(s) registrada(s) em ${name}.`)
      summary.reload()
      assets.reload()
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle id="titulo-distribuir">Distribuir o saldo de {name}</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ErrorMessage>{summary.error}</ErrorMessage>
        <dl className="grid gap-3 sm:grid-cols-3">
          {[
            ['Saldo disponível', balance],
            ['Distribuído agora', used],
            ['Resta', left],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl bg-muted px-4 py-3">
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className={`text-2xl font-bold ${Number(value) < 0 ? 'text-destructive' : ''}`}>
                {formatMoney(Number(value))}
              </dd>
            </div>
          ))}
        </dl>
        {left < 0 && (
          <p role="status" className="text-sm text-destructive">
            A distribuição passa do saldo. Dá para salvar, mas confira os aportes.
          </p>
        )}
        <form onSubmit={submit} aria-labelledby="titulo-distribuir" className="flex flex-col gap-4">
          <datalist id="ativos">
            {listed.map((a) => (
              <option key={a.id} value={a.ticker} />
            ))}
          </datalist>
          {rows.map((row, index) => (
            <fieldset
              key={row.key}
              className="grid items-end gap-3 rounded-xl border p-4 sm:grid-cols-[1fr_1.4fr_0.8fr_0.8fr_1.2fr_auto]"
            >
              <legend className="sr-only">Compra {index + 1}</legend>
              <Field id={`ticker-${row.key}`} label="Ticker">
                <Input
                  id={`ticker-${row.key}`}
                  list="ativos"
                  value={row.ticker}
                  onChange={(e) => changeTicker(row.key, e.target.value)}
                  required
                  pattern="\s*[A-Za-z0-9]{4,12}\s*"
                  autoComplete="off"
                  spellCheck={false}
                  className="bg-card uppercase"
                />
              </Field>
              <Field id={`class-${row.key}`} label="Classe">
                <Select
                  id={`class-${row.key}`}
                  value={row.asset_class}
                  onChange={(e) => change(row.key, { asset_class: e.target.value as AssetClass })}
                >
                  {Object.entries(classNames)
                    .filter(([value]) => value !== 'crypto')
                    .map(([value, name]) => (
                      <option key={value} value={value}>
                        {name}
                      </option>
                    ))}
                </Select>
              </Field>
              <Field id={`quantity-${row.key}`} label="Quantidade">
                <Input
                  id={`quantity-${row.key}`}
                  type="number"
                  min={1}
                  step={1}
                  value={row.quantity}
                  onChange={(e) => change(row.key, { quantity: e.target.value })}
                  required
                  className="bg-card"
                />
              </Field>
              <Field id={`price-${row.key}`} label="Preço (R$)">
                <Input
                  id={`price-${row.key}`}
                  inputMode="decimal"
                  value={row.price}
                  onChange={(e) => change(row.key, { price: e.target.value })}
                  required
                  className="bg-card"
                />
              </Field>
              <p className="money flex h-9 items-center text-sm">
                {formatMoney(rowTotal(row))}
                {balance > 0 && ` · ${formatPercent(rowTotal(row) / balance)} do saldo`}
              </p>
              <Button
                type="button"
                variant="ghost"
                disabled={rows.length === 1}
                onClick={() => setRows(rows.filter((r) => r.key !== row.key))}
              >
                Remover
              </Button>
            </fieldset>
          ))}
          <div className="flex flex-wrap items-end gap-3">
            <Button
              type="button"
              variant="outline"
              onClick={() => setRows([...rows, emptyRow(Math.max(...rows.map((r) => r.key)) + 1)])}
            >
              Adicionar ativo
            </Button>
            <Field id="distribute-date" label="Data das compras">
              <Input
                id="distribute-date"
                name="date"
                type="date"
                defaultValue={today()}
                required
                className="bg-card"
              />
            </Field>
            <Button type="submit" disabled={busy}>
              Registrar compras
            </Button>
          </div>
          <ErrorMessage>{error}</ErrorMessage>
          <p role="status" className="text-sm text-primary empty:hidden">
            {saved}
          </p>
        </form>
      </CardContent>
    </Card>
  )
}
