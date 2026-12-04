import { Pencil, SlidersHorizontal } from 'lucide-react'
import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Owner, type Shares, type SplitMethod } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { useWallets } from '@/lib/wallets'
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
          <Field key={o.id} id={`percent-${shares.wallet_id}-${o.id}`} label={`${o.name} (%)`}>
            <Input
              id={`percent-${shares.wallet_id}-${o.id}`}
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

function WalletTitle({ shares, onRenamed }: { shares: Shares; onRenamed: () => void }) {
  const wallets = useWallets()
  const [editing, setEditing] = useState(false)
  const { error, busy, run, clear } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = new FormData(event.currentTarget).get('name')
    run(async () => {
      await api(`/wallets/${shares.wallet_id}`, 'PUT', { name })
      wallets.reload()
      onRenamed()
      setEditing(false)
    })
  }

  if (!editing) {
    return (
      <div className="flex items-center gap-1">
        <CardTitle>{shares.name}: parte de cada um</CardTitle>
        <Button
          type="button"
          variant="ghost"
          size="icon-sm"
          aria-label={`Renomear a carteira ${shares.name}`}
          title="Renomear"
          onClick={() => {
            clear()
            setEditing(true)
          }}
        >
          <Pencil aria-hidden="true" />
        </Button>
      </div>
    )
  }

  return (
    <form onSubmit={submit} className="flex flex-col gap-1">
      <div className="flex gap-1">
        <Input
          autoFocus
          name="name"
          aria-label="Nome da carteira"
          defaultValue={shares.name}
          required
          maxLength={30}
          className="w-44 bg-card"
          onKeyDown={(event) => event.key === 'Escape' && setEditing(false)}
        />
        <Button type="submit" disabled={busy}>
          Salvar nome
        </Button>
        <Button type="button" variant="ghost" onClick={() => setEditing(false)}>
          Cancelar
        </Button>
      </div>
      <ErrorMessage>{error}</ErrorMessage>
    </form>
  )
}

const personColors = ['#0f766e', '#f47230', '#257de0', '#ee7fac', '#f2a600']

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
  const [editing, setEditing] = useState(false)
  const { error, busy, run } = useSubmit()
  // sem percentuais gravados não há o que mostrar na personalizada
  const method = selected === 'custom' && !shares.custom_defined ? shares.method : selected
  const color = (id: number) =>
    personColors[Math.max(owners.findIndex((o) => o.id === id), 0) % personColors.length]

  function save(value: SplitMethod, percents?: () => { owner_id: number; basis_points: number }[]) {
    run(async () => {
      await api(`/shares/division?wallet=${shares.wallet_id}`, 'PUT', {
        method: value,
        percents: percents?.(),
      })
      onChanged()
    })
  }

  function choose(value: SplitMethod) {
    setSelected(value)
    if (value !== 'custom' || shares.custom_defined) save(value)
  }

  return (
    <Card>
      <CardHeader className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-col gap-1">
          <WalletTitle shares={shares} onRenamed={onChanged} />
          <p className="text-sm text-muted-foreground">
            Total {formatMoney(shares.total_cents)}: {formatMoney(shares.invested_cents)} investidos
            e {formatMoney(shares.cash_cents)} em saldo.
          </p>
        </div>
        <Button
          type="button"
          variant="outline"
          aria-expanded={editing}
          onClick={() => setEditing(!editing)}
        >
          <SlidersHorizontal aria-hidden="true" />
          Divisão: {methods[method].name}
        </Button>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {editing && (
          <div className="flex flex-col gap-3 rounded-xl bg-muted p-4">
            <fieldset className="flex flex-wrap gap-4">
              <legend className="mb-2 text-sm font-medium">Método de divisão</legend>
              {(Object.keys(methods) as SplitMethod[]).map((key) => (
                <label key={key} className="flex min-h-8 items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name={`metodo-${shares.wallet_id}`}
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
          </div>
        )}
        <ErrorMessage>{error}</ErrorMessage>
        {shares.people.length === 0 && (
          <p className="text-sm text-muted-foreground">Ainda sem aportes nesta carteira.</p>
        )}
        {method === 'quotas' && shares.estimated_movements > 0 && (
          <p className="text-sm text-muted-foreground">
            Estimado: {shares.estimated_movements} movimento(s) sem o valor da carteira.
          </p>
        )}
        <div aria-hidden="true" className="flex h-3 gap-0.5 overflow-hidden rounded-full">
          {shares.people.map((p) => (
            <div
              key={p.owner_id}
              className="transition-all"
              style={{ flex: `${p[method].share} 1 0`, background: color(p.owner_id) }}
            />
          ))}
        </div>
        <ul aria-label="Parte de cada pessoa" className="flex flex-col divide-y">
          {shares.people.map((p) => {
            const result = p[method].value_cents - p.contributed_cents
            return (
              <li key={p.owner_id} className="flex items-center gap-3 py-3">
                <span
                  aria-hidden="true"
                  className="flex size-10 shrink-0 items-center justify-center rounded-full text-sm font-bold text-white"
                  style={{ background: color(p.owner_id) }}
                >
                  {p.owner_name.slice(0, 1)}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold">
                    {p.owner_name}{' '}
                    <span className="font-normal text-muted-foreground">
                      {formatPercent(p[method].share)}
                    </span>
                  </p>
                  <p className="text-xs text-muted-foreground">
                    Colocou {formatMoney(p.contributed_cents)}
                  </p>
                </div>
                <div className="text-right">
                  <p className="money text-base font-semibold">{formatMoney(p[method].value_cents)}</p>
                  <p className={`money text-xs ${resultColor(result)}`}>
                    {formatSigned(result)}{' '}
                    <span className="hidden sm:inline">
                      {method === 'custom' ? 'sobre o que colocou' : 'de resultado'}
                    </span>
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      </CardContent>
    </Card>
  )
}
