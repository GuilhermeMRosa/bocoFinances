import { Field, Select } from '@/components/field'
import type { Owner } from '@/lib/api'
import { scopeOf, useWallets } from '@/lib/wallets'
import { parseCents } from '@/lib/money'

// oxlint-disable-next-line react/only-export-components
export function readMoney(data: FormData, name: string, label: string): number {
  const cents = parseCents(String(data.get(name)))
  if (cents === null) throw new Error(`${label}: use o formato 1.234,56`)
  return cents
}

export function OwnerSelect(props: {
  id: string
  owners: Owner[]
  value?: number | null
  joint?: boolean
  label?: string
}) {
  const { id, owners, value, joint } = props
  const wallets = useWallets()
  return (
    <Field id={id} label={props.label ?? 'Pessoa'}>
      <Select id={id} name="owner_id" defaultValue={value ?? undefined} required={!joint}>
        {joint &&
          wallets.list.map((w) => (
            <option key={`c${w.id}`} value={scopeOf(w.id)}>
              {w.name}
            </option>
          ))}
        {owners.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </Select>
    </Field>
  )
}
