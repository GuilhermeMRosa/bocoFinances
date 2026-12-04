import { type ChangeEvent, type FormEvent, useState } from 'react'
import { ErrorMessage, Select } from '@/components/field'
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
  type AssetClass,
  classNames,
  type ImportPreview,
  type ImportResult,
  type ImportRow,
  kindNames,
  type Owner,
} from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { formatDate, formatMoney } from '@/lib/money'
import { target } from '@/lib/wallets'
import { OwnerSelect } from '@/pages/shared'

const statusNames = { new: 'Nova', similar: 'Conferir', imported: 'Já importada' }

function Movements(props: { rows: ImportRow[]; owners: Owner[]; onDone: (text: string) => void }) {
  const [rows, setRows] = useState(props.rows)
  // só o que é novo vem marcado: o parecido precisa de uma decisão
  const [chosen, setChosen] = useState(
    () => new Set(props.rows.filter((r) => r.status === 'new').map((r) => r.hash)),
  )
  const { error, busy, run } = useSubmit()

  function toggle(hash: string) {
    const next = new Set(chosen)
    if (!next.delete(hash)) next.add(hash)
    setChosen(next)
  }

  function link(r: ImportRow, fix: boolean) {
    const what = `preço ${formatMoney(r.price_cents)} e data ${formatDate(r.date)}`
    if (fix && !confirm(`Trocar o lançamento de ${r.ticker} para ${what}?`)) return
    run(async () => {
      await api('/imports/b3/link', 'POST', {
        transaction_id: r.match_id,
        hash: r.hash,
        settlement_date: r.settlement_date,
        date: fix ? r.date : null,
        price_cents: fix ? r.price_cents : null,
      })
      props.onDone(`Lançamento de ${r.ticker} ${fix ? 'corrigido' : 'completado'}.`)
    })
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const owner = new FormData(event.currentTarget).get('owner_id')
    run(async () => {
      const items = rows
        .filter((r) => chosen.has(r.hash))
        .map(({ hash, date, settlement_date, kind, ticker, asset_class, quantity, price_cents }) => ({
          hash,
          date,
          settlement_date,
          kind,
          ticker,
          asset_class,
          quantity,
          price_cents,
        }))
      const result = await api<ImportResult>('/imports/b3/confirm', 'POST', {
        ...target(owner),
        items,
      })
      props.onDone(`${result.created} lançamento(s) importado(s).`)
    })
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-3">
      <p className="text-sm text-muted-foreground">
        Quando a planilha só informa a liquidação, a data da negociação é estimada (dois dias
        úteis antes, sem contar feriados): corrija se souber. Taxas não vêm nas planilhas da B3.
      </p>
      <Table aria-label="Prévia da movimentação">
        <TableHeader>
          <TableRow>
            <TableHead>Importar</TableHead>
            <TableHead>Negociação</TableHead>
            <TableHead>Liquidação</TableHead>
            <TableHead>Tipo</TableHead>
            <TableHead>Ativo</TableHead>
            <TableHead>Classe</TableHead>
            <TableHead className="text-right">Qtd</TableHead>
            <TableHead className="text-right">Preço ou valor</TableHead>
            <TableHead>Situação</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((r) => (
            <TableRow key={r.hash}>
              <TableCell>
                <input
                  type="checkbox"
                  aria-label={`Importar ${r.ticker} de ${formatDate(r.date)}`}
                  checked={chosen.has(r.hash)}
                  disabled={r.status === 'imported'}
                  onChange={() => toggle(r.hash)}
                  className="size-4 accent-primary"
                />
              </TableCell>
              <TableCell>
                {r.date_estimated && r.status === 'new' ? (
                  <Input
                    type="date"
                    aria-label={`Data da negociação de ${r.ticker}`}
                    value={r.date}
                    max={r.settlement_date ?? undefined}
                    required={chosen.has(r.hash)}
                    onChange={(event) => {
                      const date = event.target.value
                      setRows(rows.map((o) => (o.hash === r.hash ? { ...o, date } : o)))
                    }}
                    className="w-40 bg-card"
                  />
                ) : (
                  formatDate(r.date)
                )}
              </TableCell>
              <TableCell>
                {r.settlement_date
                  ? formatDate(r.settlement_date)
                  : r.kind === 'dividend'
                    ? 'no dia'
                    : 'prevista'}
              </TableCell>
              <TableCell>{kindNames[r.kind]}</TableCell>
              <TableCell className="font-semibold">{r.ticker}</TableCell>
              <TableCell>
                <Select
                  aria-label={`Classe de ${r.ticker}`}
                  value={r.asset_class}
                  onChange={(event) => {
                    const asset_class = event.target.value as AssetClass
                    setRows(rows.map((o) => (o.ticker === r.ticker ? { ...o, asset_class } : o)))
                  }}
                >
                  {Object.entries(classNames)
                    .filter(([value]) => value !== 'crypto')
                    .map(([value, name]) => (
                      <option key={value} value={value}>
                        {name}
                      </option>
                    ))}
                </Select>
              </TableCell>
              <TableCell className="text-right">{r.quantity || ''}</TableCell>
              <TableCell className="text-right">{formatMoney(r.price_cents)}</TableCell>
              <TableCell className="max-w-72 whitespace-normal">
                <span className={r.status === 'similar' ? 'font-medium text-destructive' : ''}>
                  {statusNames[r.status]}
                </span>
                <div className="text-xs text-muted-foreground">{r.detail}</div>
                {r.match_id !== null && (
                  <div className="mt-1 flex flex-wrap gap-1">
                    <Button
                      type="button"
                      variant="outline"
                      disabled={busy}
                      onClick={() => link(r, false)}
                    >
                      É a mesma: manter
                    </Button>
                    <Button
                      type="button"
                      variant="outline"
                      disabled={busy}
                      onClick={() => link(r, true)}
                    >
                      Corrigir com a B3
                    </Button>
                  </div>
                )}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="flex flex-wrap items-end gap-3">
        <OwnerSelect id="import-owner" label="Importar para" owners={props.owners} joint />
        <Button type="submit" disabled={busy || chosen.size === 0}>
          Importar {chosen.size} selecionado(s)
        </Button>
      </div>
      <ErrorMessage>{error}</ErrorMessage>
    </form>
  )
}

function Positions({ data, onDone }: { data: ImportPreview; onDone: (text: string) => void }) {
  const { error, busy, run } = useSubmit()
  const prices = data.holdings.flatMap((h) =>
    h.close_cents && h.app_quantity ? [{ ticker: h.ticker, price_cents: h.close_cents }] : [],
  )

  function save() {
    run(async () => {
      const result = await api<ImportResult>('/imports/b3/quotes', 'POST', { items: prices })
      onDone(`${result.created} cotação(ões) gravada(s) com o preço de fechamento.`)
    })
  }

  return (
    <div className="flex flex-col gap-3">
      <Table aria-label="Posição na B3 comparada com o app">
        <TableHeader>
          <TableRow>
            <TableHead>Ativo</TableHead>
            <TableHead className="text-right">Na B3</TableHead>
            <TableHead className="text-right">No app</TableHead>
            <TableHead className="text-right">Fechamento</TableHead>
            <TableHead>Situação</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.holdings.map((h) => (
            <TableRow key={h.ticker}>
              <TableCell className="font-semibold">{h.ticker}</TableCell>
              <TableCell className="text-right">{h.b3_quantity}</TableCell>
              <TableCell className="text-right">{h.app_quantity}</TableCell>
              <TableCell className="text-right">
                {h.close_cents ? formatMoney(h.close_cents) : ''}
              </TableCell>
              <TableCell className={h.matches ? '' : 'font-medium text-destructive'}>
                {h.matches ? 'Confere' : 'Diferente'}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {data.bonds.length > 0 && (
        <div className="text-sm">
          <p className="font-medium">Renda fixa na B3 (confira com o que está na Carteira)</p>
          <ul>
            {data.bonds.map((b) => (
              <li key={b.code}>
                {b.name} ({b.code}): {formatMoney(b.value_cents)}
              </li>
            ))}
          </ul>
          <p className="text-muted-foreground">
            No app, a renda fixa soma {formatMoney(data.app_fixed_cents)}.
          </p>
        </div>
      )}
      <div>
        <Button type="button" onClick={save} disabled={busy || prices.length === 0}>
          Usar os preços de fechamento como cotação
        </Button>
      </div>
      <ErrorMessage>{error}</ErrorMessage>
    </div>
  )
}

export function ImportPage({ owners }: { owners: Owner[] }) {
  const [preview, setPreview] = useState<{ data: ImportPreview; version: number } | null>(null)
  const [done, setDone] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const { error, busy, run } = useSubmit()

  function load(selected: File, message = '') {
    setPreview(null)
    setDone(message)
    run(async () => {
      const data = await api<ImportPreview>('/imports/b3/preview', 'POST', selected)
      setPreview((old) => ({ data, version: (old?.version ?? 0) + 1 }))
    })
  }

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0]
    if (!selected) return
    setFile(selected)
    load(selected)
  }

  // depois de gravar, a prévia é refeita para mostrar o novo estado
  const reload = (message: string) => file && load(file, message)

  return (
    <Card>
      <CardHeader>
        <CardTitle>Importar da B3</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <label className="flex flex-col gap-1.5 text-sm font-medium">
          Planilha da B3: negociação, movimentação, proventos ou posição (.xlsx)
          <Input type="file" accept=".xlsx" onChange={choose} className="max-w-md bg-card" />
        </label>
        <p className="text-sm text-muted-foreground">
          O arquivo é lido no seu computador e não é guardado. Nada é gravado antes de você
          confirmar.
        </p>
        {busy && <p className="text-sm">Lendo…</p>}
        <ErrorMessage>{error}</ErrorMessage>
        <p role="status" className="text-sm text-primary empty:hidden">
          {done}
        </p>
        {!!preview?.data.upcoming.length && (
          <div className="text-sm">
            <p className="font-medium">A receber (só informativo, nada é gravado)</p>
            <ul>
              {preview.data.upcoming.map((u, index) => (
                <li key={index}>
                  {u.date}: {u.ticker}, {u.label.toLowerCase()} de {formatMoney(u.value_cents)}
                </li>
              ))}
            </ul>
          </div>
        )}
        {!!preview?.data.movements.length && (
          <Movements
            key={preview.version}
            rows={preview.data.movements}
            owners={owners}
            onDone={reload}
          />
        )}
        {preview?.data.kind === 'position' && <Positions data={preview.data} onDone={reload} />}
        {!!preview?.data.ignored.length && (
          <details className="text-sm">
            <summary className="cursor-pointer">
              {preview.data.ignored.length} linha(s) ignorada(s)
            </summary>
            <ul className="mt-1 text-muted-foreground">
              {preview.data.ignored.map((line, index) => (
                <li key={index}>{line}</li>
              ))}
            </ul>
          </details>
        )}
      </CardContent>
    </Card>
  )
}
