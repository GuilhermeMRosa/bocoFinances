import { Field, Select } from '@/components/field'
import type { Owner } from '@/lib/api'
import { parseCents } from '@/lib/money'

// oxlint-disable-next-line react/only-export-components
export function readMoney(data: FormData, name: string, label: string): number {
  const cents = parseCents(String(data.get(name)))
  if (cents === null) throw new Error(`${label}: use o formato 1.234,56`)
  return cents
}

export function OwnerSelect({ id, owners, value }: { id: string; owners: Owner[]; value?: number }) {
  return (
    <Field id={id} label="Pessoa">
      <Select id={id} name="owner_id" defaultValue={value} required>
        {owners.map((o) => (
          <option key={o.id} value={o.id}>
            {o.name}
          </option>
        ))}
      </Select>
    </Field>
  )
}
