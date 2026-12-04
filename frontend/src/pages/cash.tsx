import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field, Select } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type CashMovement, type Owner, type Shares } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import { useWallets } from '@/lib/wallets'
import { centsToInput, formatDate, formatMoney, today } from '@/lib/money'
import { OwnerSelect, readMoney } from '@/pages/shared'

function PoolValue({ walletId }: { walletId: number }) {
  const wallets = useWallets()
  const shares = useLoad<Shares | null>(`/shares?wallet=${walletId}`, null)
  if (shares.data?.method !== 'quotas') return null
  const current = shares.data.total_cents
  return (
    <div className="flex flex-col gap-1 sm:col-span-2">
      <Field id="pool-value" label={`Quanto ${wallets.nameOf(walletId)} valia antes (R$)`}>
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
  const wallets = useWallets()
  const movements = useLoad<CashMovement[]>(`/cash-movements${query}`, [])
  // id da carteira conjunta que recebe; vazio é aporte individual
  const [destination, setDestination] = useState('0')
  const shared = destination !== ''
  const { error, busy, run } = useSubmit()

  const reload = movements.reload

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
        wallet_id: Number(destination),
        pool_value_cents:
          shared && data.get('pool_value')
            ? readMoney(data, 'pool_value', 'Valor da carteira')
            : null,
      })
      form.reset()
      setDestination('0')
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
          <div className="sm:col-span-2">
            <Field id="cash-destination" label="Vai para">
              <Select
                id="cash-destination"
                value={destination}
                onChange={(event) => setDestination(event.target.value)}
              >
                {wallets.list.map((w) => (
                  <option key={w.id} value={w.id}>
                    {w.name}
                  </option>
                ))}
                <option value="">Só da pessoa (individual)</option>
              </Select>
            </Field>
          </div>
          {shared && (
            <PoolValue
              key={`${destination}-${movements.data.length}`}
              walletId={Number(destination)}
            />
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
                {m.shared ? wallets.nameOf(m.wallet_id) : 'individual'}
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
