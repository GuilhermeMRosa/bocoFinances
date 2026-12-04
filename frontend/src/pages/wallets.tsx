import { Trash2 } from 'lucide-react'
import type { FormEvent } from 'react'
import { ErrorMessage, Field } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import { Input } from '@/components/ui/input'
import { api, type Wallet } from '@/lib/api'
import { useSubmit } from '@/lib/hooks'
import { useWallets } from '@/lib/wallets'

function Item({ wallet, onChanged }: { wallet: Wallet; onChanged: () => void }) {
  const { error, busy, run } = useSubmit()

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const name = new FormData(event.currentTarget).get('name')
    run(async () => {
      await api(`/wallets/${wallet.id}`, 'PUT', { name })
      onChanged()
    })
  }

  function remove() {
    if (!confirm(`Excluir a carteira ${wallet.name}?`)) return
    run(async () => {
      await api(`/wallets/${wallet.id}`, 'DELETE')
      onChanged()
    })
  }

  return (
    <li className="flex flex-col gap-1 py-2">
      <form onSubmit={submit} className="flex items-center gap-1">
        <Input
          key={wallet.name}
          name="name"
          aria-label={`Nome da carteira ${wallet.name}`}
          defaultValue={wallet.name}
          required
          maxLength={30}
          className="bg-card"
        />
        <Button type="submit" variant="outline" disabled={busy}>
          Renomear
        </Button>
        {wallet.id !== 0 && (
          <Button
            type="button"
            variant="ghost"
            size="icon-lg"
            aria-label={`Excluir ${wallet.name}`}
            title="Excluir"
            onClick={remove}
          >
            <Trash2 aria-hidden="true" />
          </Button>
        )}
      </form>
      <ErrorMessage>{error}</ErrorMessage>
    </li>
  )
}

export function WalletsCard({ onChanged }: { onChanged: () => void }) {
  const wallets = useWallets()
  const { error, busy, run } = useSubmit()

  function changed() {
    wallets.reload()
    onChanged()
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = event.currentTarget
    const name = new FormData(form).get('name')
    run(async () => {
      await api('/wallets', 'POST', { name })
      form.reset()
      changed()
    })
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Carteiras conjuntas</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm text-muted-foreground">
          Cada uma tem saldo, posições e divisão próprios. Só dá para excluir carteira vazia.
        </p>
        <ul className="flex flex-col divide-y">
          {wallets.list.map((w) => (
            <Item key={w.id} wallet={w} onChanged={changed} />
          ))}
        </ul>
        <form onSubmit={submit} className="flex flex-wrap items-end gap-3">
          <Field id="wallet-name" label="Nova carteira">
            <Input
              id="wallet-name"
              name="name"
              required
              maxLength={30}
              pattern=".*\S.*"
              className="bg-card"
            />
          </Field>
          <Button type="submit" disabled={busy}>
            Criar carteira
          </Button>
          <ErrorMessage>{error}</ErrorMessage>
        </form>
      </CardContent>
    </Card>
  )
}
