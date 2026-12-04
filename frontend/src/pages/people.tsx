import type { FormEvent } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Owner } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'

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
