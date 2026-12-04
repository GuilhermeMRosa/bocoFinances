import type { FormEvent } from 'react'
import { useState } from 'react'
import { ErrorMessage, Field, Select } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import {
  api,
  type AssetClass,
  classNames,
  kindNames,
  type Owner,
  type Transaction,
  type TransactionInput,
  type TransactionKind,
} from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { centsToInput, formatQuantity, parseCoin, today } from '@/lib/money'
import { PriceCheck, useReference } from '@/pages/price-check'
import { scopeOf, target } from '@/lib/wallets'
import { OwnerSelect, readMoney } from '@/pages/shared'

export function TransactionForm(props: {
  owners: Owner[]
  editing: Transaction | null
  onSaved: () => void
  onCancel: () => void
}) {
  const { editing } = props
  const [kind, setKind] = useState<TransactionKind>(editing?.kind ?? 'buy')
  const { error, busy, run } = useSubmit()
  const dividend = kind === 'dividend'
  const [assetClass, setAssetClass] = useState<AssetClass>(editing?.asset_class ?? 'stock')
  const crypto = assetClass === 'crypto'
  // em cripto digita-se o valor da operação, e não o preço de uma unidade inteira
  const byAmount = crypto && !dividend
  const [ticker, setTicker] = useState(editing?.ticker ?? '')
  const [date, setDate] = useState(editing?.date ?? today())
  const [price, setPrice] = useState(
    editing ? centsToInput(editing.amount_cents ?? editing.price_cents) : '',
  )
  const { reference, failure, lookup } = useReference()
  // a referência é o preço de agora: só serve para operação de hoje
  const comparable = !dividend && !crypto && date === today()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    run(async () => {
      const symbol = ticker.trim().toUpperCase()
      const checked = comparable && reference?.ticker === symbol ? reference : null
      const unchanged = editing?.ticker === symbol && editing.date === date
      let quantity = 0
      if (!dividend) {
        const text = String(data.get('quantity'))
        const parsed = crypto ? parseCoin(text) : Number(text)
        if (!parsed) throw new Error('Quantidade: use até 8 casas, como 0,00012345')
        quantity = parsed
      }
      const money = readMoney(
        data,
        'price',
        dividend ? 'Valor recebido' : byAmount ? 'Valor' : 'Preço',
      )
      const body: TransactionInput = {
        ...target(data.get('owner_id')),
        ticker: String(data.get('ticker')),
        asset_class: assetClass,
        kind,
        date: String(data.get('date')),
        quantity,
        price_cents: byAmount ? 0 : money,
        amount_cents: byAmount ? money : null,
        fees_cents: data.get('fees') ? readMoney(data, 'fees', 'Taxas') : 0,
        notes: String(data.get('notes')),
        reference_price_cents:
          checked?.price_cents ?? (unchanged ? editing.reference_price_cents : null),
        reference_at: checked?.at ?? (unchanged ? editing.reference_at : null),
        settlement_date: dividend ? null : String(data.get('settlement') ?? '') || null,
      }
      if (editing) await api(`/transactions/${editing.id}`, 'PUT', body)
      else await api('/transactions', 'POST', body)
      props.onSaved()
    })
  }

  return (
    <form
      onSubmit={submit}
      aria-labelledby="titulo-lancamento"
      className="grid gap-4 sm:grid-cols-3"
    >
      <fieldset className="flex flex-wrap gap-4 sm:col-span-3">
        <legend className="mb-1.5 text-sm font-medium">Tipo</legend>
        {Object.entries(kindNames).map(([value, name]) => (
          <label key={value} className="flex min-h-8 items-center gap-2 text-sm">
            <input
              type="radio"
              name="kind"
              value={value}
              checked={kind === value}
              onChange={() => setKind(value as TransactionKind)}
              className="accent-primary"
            />
            {name}
          </label>
        ))}
      </fieldset>
      <OwnerSelect
        id="owner"
        label="Carteira"
        owners={props.owners}
        value={editing ? (editing.owner_id ?? scopeOf(editing.wallet_id)) : undefined}
        joint
      />
      <Field id="ticker" label="Ticker">
        <Input
          id="ticker"
          name="ticker"
          value={ticker}
          onChange={(event) => setTicker(event.target.value)}
          onBlur={() => comparable && lookup(ticker)}
          required
          pattern={crypto ? '\\s*[A-Za-z0-9]{2,12}\\s*' : '\\s*[A-Za-z0-9]{4,12}\\s*'}
          title={crypto ? 'Sigla da moeda, como BTC' : 'Código do ativo, como ABCD3'}
          autoCapitalize="characters"
          autoComplete="off"
          spellCheck={false}
          className="bg-card uppercase"
        />
      </Field>
      <Field id="asset-class" label="Classe">
        <Select
          id="asset-class"
          name="asset_class"
          value={assetClass}
          onChange={(event) => setAssetClass(event.target.value as AssetClass)}
        >
          {Object.entries(classNames).map(([value, name]) => (
            <option key={value} value={value}>
              {name}
            </option>
          ))}
        </Select>
      </Field>
      <Field id="date" label={dividend ? 'Data do pagamento' : 'Data da negociação'}>
        <Input
          id="date"
          name="date"
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
          required
          className="bg-card"
        />
      </Field>
      {!dividend && (
        <Field id="settlement" label="Data da liquidação (opcional)">
          <Input
            id="settlement"
            name="settlement"
            type="date"
            min={date}
            defaultValue={editing?.settlement_date ?? ''}
            className="bg-card"
          />
        </Field>
      )}
      {!dividend && (
        <Field id="quantity" label="Quantidade">
          <Input
            key={crypto ? 'coin' : 'units'}
            id="quantity"
            name="quantity"
            type={crypto ? 'text' : 'number'}
            inputMode={crypto ? 'decimal' : 'numeric'}
            min={crypto ? undefined : 1}
            step={crypto ? undefined : 1}
            placeholder={crypto ? '0,00012345' : undefined}
            defaultValue={
              editing?.quantity && (editing.asset_class === 'crypto') === crypto
                ? formatQuantity(editing.quantity, assetClass).replaceAll('.', '')
                : undefined
            }
            required
            className="bg-card"
          />
        </Field>
      )}
      <Field
        id="price"
        label={
          dividend
            ? 'Valor total recebido (R$)'
            : byAmount
              ? 'Valor da operação, sem taxas (R$)'
              : 'Preço por unidade (R$)'
        }
      >
        <Input
          id="price"
          name="price"
          inputMode="decimal"
          value={price}
          onChange={(event) => setPrice(event.target.value)}
          onFocus={() => comparable && lookup(ticker)}
          required
          className="bg-card"
        />
      </Field>
      <Field id="fees" label="Taxas (R$, opcional)">
        <Input
          id="fees"
          name="fees"
          inputMode="decimal"
          defaultValue={editing?.fees_cents ? centsToInput(editing.fees_cents) : ''}
          className="bg-card"
        />
      </Field>
      <div className="sm:col-span-2">
        <Field id="notes" label="Observação (opcional)">
          <Input
            id="notes"
            name="notes"
            maxLength={200}
            defaultValue={editing?.notes}
            className="bg-card"
          />
        </Field>
      </div>
      {comparable && (!reference || reference.ticker === ticker.trim().toUpperCase()) && (
        <div className="sm:col-span-3">
          <PriceCheck reference={reference} failure={failure} price={price} />
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3 sm:col-span-3">
        <Button type="submit" disabled={busy}>
          {editing ? 'Salvar alterações' : 'Registrar lançamento'}
        </Button>
        {editing && (
          <Button type="button" variant="outline" onClick={props.onCancel}>
            Cancelar
          </Button>
        )}
        <ErrorMessage>{error}</ErrorMessage>
      </div>
    </form>
  )
}
