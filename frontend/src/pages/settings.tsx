import type { FormEvent } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Settings } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'

export function SettingsCard() {
  const settings = useLoad<Settings | null>('/settings', null)
  const { error, busy, run } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const data = new FormData(event.currentTarget)
    run(async () => {
      await api('/settings', 'PUT', { price_warning_percent: Number(data.get('limit')) })
      settings.reload()
    })
  }

  if (!settings.data) return <ErrorMessage>{settings.error}</ErrorMessage>

  return (
    <Card>
      <CardHeader>
        <CardTitle>Conferência de preço</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          {settings.data.brapi_configured
            ? 'Token da brapi configurado.'
            : 'Sem token da brapi. Para ativar, preencha BRAPI_TOKEN no arquivo .env e reinicie o back-end.'}
        </p>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <Field id="limit" label="Avisar quando a diferença passar de (%)">
            <Input
              key={settings.data.price_warning_percent}
              id="limit"
              name="limit"
              type="number"
              min={1}
              max={100}
              step={1}
              required
              defaultValue={settings.data.price_warning_percent}
              className="bg-card"
            />
          </Field>
          <Button type="submit" disabled={busy}>
            Salvar limite
          </Button>
          <ErrorMessage>{error}</ErrorMessage>
        </form>
      </CardContent>
    </Card>
  )
}
