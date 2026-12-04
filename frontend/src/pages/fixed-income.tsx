import type { FormEvent } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type FixedIncome, type Owner } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { centsToInput, formatMoney, today } from '@/lib/money'
import { OwnerSelect, readMoney } from '@/pages/shared'

function Item({ item, onChanged }: { item: FixedIncome; onChanged: () => void }) {
  const { error, busy, run } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    run(async () => {
      const value_cents = readMoney(data, 'value', 'Valor atual')
      await api(`/fixed-income/${item.id}`, 'PUT', { ...item, value_cents })
      onChanged()
    })
  }

  function remove() {
    if (!confirm(`Excluir a aplicação ${item.name}?`)) return
    run(async () => {
      await api(`/fixed-income/${item.id}`, 'DELETE')
      onChanged()
    })
  }

  return (
    <li className="flex flex-wrap items-center justify-between gap-2 py-2">
      <span>
        {item.name} · {item.owner_name} · aplicado {formatMoney(item.invested_cents)}
      </span>
      <form onSubmit={submit} className="flex items-center gap-1">
        <Input
          key={item.value_cents}
          name="value"
          aria-label={`Valor atual de ${item.name}`}
          inputMode="decimal"
          defaultValue={centsToInput(item.value_cents)}
          className="w-24 bg-card text-right"
        />
        <Button type="submit" variant="outline" disabled={busy}>
          Salvar
        </Button>
        <Button type="button" variant="ghost" onClick={remove}>
          Excluir
        </Button>
      </form>
      <ErrorMessage>{error}</ErrorMessage>
    </li>
  )
}

export function FixedIncomeCard(props: {
  items: FixedIncome[]
  owners: Owner[]
  onChanged: () => void
}) {
  const { error, busy, run } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const data = new FormData(form)
    run(async () => {
      const invested = readMoney(data, 'invested', 'Valor aplicado')
      await api('/fixed-income', 'POST', {
        owner_id: data.get('owner_id') ? Number(data.get('owner_id')) : null,
        name: data.get('name'),
        date: data.get('date'),
        invested_cents: invested,
        value_cents: invested,
      })
      form.reset()
      props.onChanged()
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle id="titulo-renda-fixa">Renda fixa (valor informado à mão)</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ul className="flex flex-col divide-y text-sm">
          {props.items.map((item) => (
            <Item key={item.id} item={item} onChanged={props.onChanged} />
          ))}
        </ul>
        <form
          onSubmit={submit}
          aria-labelledby="titulo-renda-fixa"
          className="grid items-end gap-4 sm:grid-cols-5"
        >
          <Field id="fixed-name" label="Nome">
            <Input id="fixed-name" name="name" required maxLength={60} className="bg-card" />
          </Field>
          <OwnerSelect id="fixed-owner" label="Carteira" owners={props.owners} joint />
          <Field id="fixed-date" label="Data">
            <Input
              id="fixed-date"
              name="date"
              type="date"
              defaultValue={today()}
              required
              className="bg-card"
            />
          </Field>
          <Field id="fixed-invested" label="Valor aplicado (R$)">
            <Input
              id="fixed-invested"
              name="invested"
              inputMode="decimal"
              required
              className="bg-card"
            />
          </Field>
          <Button type="submit" disabled={busy}>
            Adicionar
          </Button>
        </form>
        <ErrorMessage>{error}</ErrorMessage>
      </CardContent>
    </Card>
  )
}
