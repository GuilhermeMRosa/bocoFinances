import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { Input } from '@/components/ui/input'
import { api, type Owner, type Shares, type SplitMethod } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import {
  centsToInput,
  formatMoney,
  formatPercent,
  formatSigned,
  parseCents,
  resultColor,
} from '@/lib/money'

const methods = {
  proportion: {
    name: 'Proporção',
    help: 'Cada um tem a mesma fatia do total que colocou, não importa quando.',
  },
  quotas: {
    name: 'Cotas',
    help: 'Cada aporte compra um pedaço da carteira pelo valor que ela tinha naquele momento.',
  },
  custom: {
    name: 'Personalizada',
    help: 'Percentual combinado entre vocês, não importa quanto cada um colocou.',
  },
}

function PercentForm({
  shares,
  owners,
  busy,
  onSave,
}: {
  shares: Shares
  owners: Owner[]
  busy: boolean
  onSave: (read: () => { owner_id: number; basis_points: number }[]) => void
}) {
  const current = (id: number) => {
    const person = shares.people.find((p) => p.owner_id === id)
    return shares.custom_defined && person ? centsToInput(person.custom.share * 10000) : ''
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    // 57,7 vira 5770: o mesmo leitor de centavos serve para centésimos de por cento
    onSave(() =>
      owners.map((o) => {
        const text = String(data.get(`percent-${o.id}`)).trim()
        const points = text ? parseCents(text) : 0
        if (points === null) throw new Error(`Percentual inválido para ${o.name}.`)
        return { owner_id: o.id, basis_points: points }
      }),
    )
  }

  return (
    <form onSubmit={submit} aria-label="Percentual de cada pessoa" className="flex flex-col gap-2">
      <div className="flex flex-wrap items-end gap-4">
        {owners.map((o) => (
          <Field key={o.id} id={`percent-${o.id}`} label={`${o.name} (%)`}>
            <Input
              id={`percent-${o.id}`}
              name={`percent-${o.id}`}
              inputMode="decimal"
              defaultValue={current(o.id)}
              className="w-28 bg-card"
            />
          </Field>
        ))}
        <Button type="submit" disabled={busy}>
          Salvar divisão
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">A soma precisa dar 100%.</p>
    </form>
  )
}

export function SharesCard({
  shares,
  owners,
  onChanged,
}: {
  shares: Shares
  owners: Owner[]
  onChanged: () => void
}) {
  const [selected, setSelected] = useState(shares.method)
  const { error, busy, run } = useSubmit()
  // sem percentuais gravados não há o que mostrar na personalizada
  const method = selected === 'custom' && !shares.custom_defined ? shares.method : selected

  function save(value: SplitMethod, percents?: () => { owner_id: number; basis_points: number }[]) {
    run(async () => {
      await api('/shares/division', 'PUT', { method: value, percents: percents?.() })
      onChanged()
    })
  }

  function choose(value: SplitMethod) {
    setSelected(value)
    if (value !== 'custom' || shares.custom_defined) save(value)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Carteira conjunta: parte de cada um</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm">
          Total {formatMoney(shares.total_cents)}: {formatMoney(shares.invested_cents)} investidos e{' '}
          {formatMoney(shares.cash_cents)} em saldo.
        </p>
        <fieldset className="flex flex-wrap gap-4">
          <legend className="mb-1 text-sm font-medium">Método de divisão</legend>
          {(Object.keys(methods) as SplitMethod[]).map((key) => (
            <label key={key} className="flex min-h-8 items-center gap-2 text-sm">
              <input
                type="radio"
                name="metodo"
                checked={selected === key}
                onChange={() => choose(key)}
                className="accent-primary"
              />
              {methods[key].name}
            </label>
          ))}
        </fieldset>
        <p className="text-sm text-muted-foreground">{methods[selected].help}</p>
        {selected === 'custom' && (
          <PercentForm
            shares={shares}
            owners={owners}
            busy={busy}
            onSave={(percents) => save('custom', percents)}
          />
        )}
        <ErrorMessage>{error}</ErrorMessage>
        {method === 'quotas' && shares.estimated_movements > 0 && (
          <p className="text-sm text-muted-foreground">
            Estimado: {shares.estimated_movements} movimento(s) sem o valor da carteira.
          </p>
        )}
        <Table aria-label="Parte de cada pessoa">
          <TableHeader>
            <TableRow>
              <TableHead>Pessoa</TableHead>
              <TableHead className="text-right">Colocou</TableHead>
              <TableHead className="text-right">Parte</TableHead>
              <TableHead className="text-right">Vale hoje</TableHead>
              <TableHead className="text-right">
                {method === 'custom' ? 'Diferença do que colocou' : 'Resultado'}
              </TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shares.people.map((p) => {
              const result = p[method].value_cents - p.contributed_cents
              return (
                <TableRow key={p.owner_id}>
                  <TableHead scope="row">{p.owner_name}</TableHead>
                  <TableCell className="text-right">{formatMoney(p.contributed_cents)}</TableCell>
                  <TableCell className="text-right">{formatPercent(p[method].share)}</TableCell>
                  <TableCell className="text-right font-semibold">
                    {formatMoney(p[method].value_cents)}
                  </TableCell>
                  <TableCell className={`text-right ${resultColor(result)}`}>
                    {formatSigned(result)}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
