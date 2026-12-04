import { Trash2 } from 'lucide-react'
import type { FormEvent } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type FixedIncome, type Owner } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { centsToInput, formatMoney, formatSigned, resultColor, today } from '@/lib/money'
import { target } from '@/lib/wallets'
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
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-40 flex-1">
        <p className="font-semibold">{item.name}</p>
        <p className="text-xs text-muted-foreground">
          {item.owner_name} · aplicado {formatMoney(item.invested_cents)} ·{' '}
          <span className={resultColor(item.value_cents - item.invested_cents)}>
            {formatSigned(item.value_cents - item.invested_cents)}
          </span>
        </p>
      </div>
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
        <Button
          type="button"
          variant="ghost"
          size="icon-lg"
          aria-label={`Excluir ${item.name}`}
          title="Excluir"
          onClick={remove}
        >
          <Trash2 aria-hidden="true" />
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
        ...target(data.get('owner_id')),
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
        <CardTitle id="titulo-renda-fixa">Renda fixa</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ul className="flex flex-col divide-y text-sm">
          {props.items.map((item) => (
            <Item key={item.id} item={item} onChanged={props.onChanged} />
          ))}
        </ul>
        <details className="text-sm">
          <summary className="py-1 font-medium text-primary">Nova aplicação</summary>
          <form
            onSubmit={submit}
            aria-labelledby="titulo-renda-fixa"
            className="mt-3 grid items-end gap-4 sm:grid-cols-2"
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
        </details>
        <ErrorMessage>{error}</ErrorMessage>
      </CardContent>
    </Card>
  )
}
