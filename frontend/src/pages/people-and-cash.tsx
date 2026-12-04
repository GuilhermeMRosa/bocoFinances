import type { FormEvent } from 'react'
import { ErrorMessage, Field, Select } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type CashMovement, type Owner } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import { formatDate, formatMoney, today } from '@/lib/money'
import { OwnerSelect, readMoney } from '@/pages/shared'

export function People({ owners, onChanged }: { owners: Owner[]; onChanged: () => void }) {
  const { error, busy, run } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const name = String(new FormData(form).get('name'))
    run(async () => {
      await api('/owners', 'POST', { name })
      form.reset()
      onChanged()
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Pessoas</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          {owners.length
            ? owners.map((o) => o.name).join(', ')
            : 'Cadastre uma pessoa para começar a lançar.'}
        </p>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <Field id="owner-name" label="Nome">
            <Input
              id="owner-name"
              name="name"
              required
              maxLength={60}
              pattern=".*\S.*"
              className="bg-card"
            />
          </Field>
          <Button type="submit" disabled={busy}>
            Adicionar pessoa
          </Button>
          <ErrorMessage>{error}</ErrorMessage>
        </form>
      </CardContent>
    </Card>
  )
}

export function Cash({ owners, query }: { owners: Owner[]; query: string }) {
  const movements = useLoad<CashMovement[]>(`/cash-movements${query}`, [])
  const { error, busy, run } = useSubmit()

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
      })
      form.reset()
      movements.reload()
    })
  }

  function remove(m: CashMovement) {
    if (!confirm(`Excluir o movimento de ${formatMoney(m.amount_cents)}?`)) return
    run(async () => {
      await api(`/cash-movements/${m.id}`, 'DELETE')
      movements.reload()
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
          className="grid items-end gap-4 sm:grid-cols-5"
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
                {m.kind === 'deposit' ? 'Aporte' : 'Retirada'} de {formatMoney(m.amount_cents)}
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
