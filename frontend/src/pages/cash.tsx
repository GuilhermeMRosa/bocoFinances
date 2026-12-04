import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field, Select } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type CashMovement, type Owner, type Shares } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import { useJointWallet } from '@/lib/joint'
import { centsToInput, formatDate, formatMoney, today } from '@/lib/money'
import { OwnerSelect, readMoney } from '@/pages/shared'

function PoolValue({ current }: { current: number }) {
  const wallet = useJointWallet()
  return (
    <div className="flex flex-col gap-1 sm:col-span-3">
      <Field id="pool-value" label={`Quanto ${wallet.name} valia antes (R$)`}>
        <Input
          key={current}
          id="pool-value"
          name="pool_value"
          inputMode="decimal"
          defaultValue={centsToInput(Math.max(current, 0))}
          aria-describedby="pool-value-help"
          className="bg-card"
        />
      </Field>
      <p id="pool-value-help" className="text-xs text-muted-foreground">
        Usado no método de cotas. Sugerido pelas cotações salvas. Em data passada, informe o valor
        daquele dia ou deixe em branco.
      </p>
    </div>
  )
}

export function Cash({ owners, query }: { owners: Owner[]; query: string }) {
  const wallet = useJointWallet()
  const movements = useLoad<CashMovement[]>(`/cash-movements${query}`, [])
  const shares = useLoad<Shares | null>('/shares', null)
  const [shared, setShared] = useState(true)
  const { error, busy, run } = useSubmit()

  function reload() {
    movements.reload()
    shares.reload()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    run(async () => {
      await api('/cash-movements', 'POST', {
        owner_id: Number(data.get('owner_id')),
        date: data.get('date'),
        kind: data.get('kind'),
        amount_cents: readMoney(data, 'amount', 'Valor'),
        shared,
        pool_value_cents:
          shared && data.get('pool_value')
            ? readMoney(data, 'pool_value', 'Valor da carteira')
            : null,
      })
      form.reset()
      setShared(true)
      reload()
    })
  }

  function remove(m: CashMovement) {
    if (!confirm(`Excluir o movimento de ${formatMoney(m.amount_cents)}?`)) return
    run(async () => {
      await api(`/cash-movements/${m.id}`, 'DELETE')
      reload()
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle id="titulo-aporte">Aportes e retiradas</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <form
          onSubmit={submit}
          aria-labelledby="titulo-aporte"
          className="grid items-end gap-4 sm:grid-cols-4"
        >
          <OwnerSelect id="cash-owner" owners={owners} />
          <Field id="cash-kind" label="Tipo">
            <Select id="cash-kind" name="kind">
              <option value="deposit">Aporte</option>
              <option value="withdrawal">Retirada</option>
            </Select>
          </Field>
          <Field id="cash-date" label="Data">
            <Input
              id="cash-date"
              name="date"
              type="date"
              defaultValue={today()}
              required
              className="bg-card"
            />
          </Field>
          <Field id="cash-amount" label="Valor (R$)">
            <Input
              id="cash-amount"
              name="amount"
              inputMode="decimal"
              required
              className="bg-card"
            />
          </Field>
          <label className="flex min-h-8 items-center gap-2 text-sm sm:col-span-4">
            <input
              type="checkbox"
              checked={shared}
              onChange={(event) => setShared(event.target.checked)}
              className="accent-primary"
            />
            Vai para a carteira conjunta ({wallet.name})
          </label>
          {shared && shares.data?.method === 'quotas' && (
            <PoolValue current={shares.data.total_cents} />
          )}
          <Button type="submit" disabled={busy}>
            Registrar
          </Button>
        </form>
        <ErrorMessage>{error || movements.error}</ErrorMessage>
        <ul className="flex flex-col divide-y text-sm">
          {movements.data.map((m) => (
            <li key={m.id} className="flex flex-wrap items-center justify-between gap-2 py-2">
              <span>
                {formatDate(m.date)} · {m.owner_name} ·{' '}
                {m.kind === 'deposit' ? 'Aporte' : 'Retirada'} de {formatMoney(m.amount_cents)} ·{' '}
                {m.shared ? wallet.name : 'individual'}
              </span>
              <Button type="button" variant="ghost" onClick={() => remove(m)}>
                Excluir
              </Button>
            </li>
          ))}
        </ul>
      </CardContent>
    </Card>
  )
}
