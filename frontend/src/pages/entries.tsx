import { useRef, useState } from 'react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { api, kindNames, type Owner, type Transaction } from '@/lib/api'
import { useLoad, useSubmit } from '@/lib/hooks'
import { formatDate, formatMoney, formatQuantity } from '@/lib/money'
import { Cash } from '@/pages/cash'
import { People } from '@/pages/people'
import { SettingsCard } from '@/pages/settings'
import { TransactionForm } from '@/pages/transaction-form'
import { WalletsCard } from '@/pages/wallets'

export function EntriesPage(props: { owners: Owner[]; query: string; onOwnersChanged: () => void }) {
  const list = useLoad<Transaction[]>(`/transactions${props.query}`, [])
  const [editing, setEditing] = useState<Transaction | null>(null)
  const [formVersion, setFormVersion] = useState(0)
  const { error, run } = useSubmit()
  const top = useRef<HTMLDivElement>(null)
  const people = <People owners={props.owners} onChanged={props.onOwnersChanged} />

  if (props.owners.length === 0) return people

  function finish() {
    setEditing(null)
    setFormVersion((v) => v + 1)
    list.reload()
  }

  function edit(t: Transaction) {
    setEditing(t)
    top.current?.scrollIntoView({ block: 'start' })
  }

  function remove(t: Transaction) {
    const what = `${kindNames[t.kind].toLowerCase()} de ${t.ticker} em ${formatDate(t.date)}`
    if (!confirm(`Excluir ${what}?`)) return
    run(async () => {
      await api(`/transactions/${t.id}`, 'DELETE')
      finish()
    })
  }

  return (
    <div className="flex flex-col gap-4" ref={top}>
      <Card>
        <CardHeader>
          <CardTitle id="titulo-lancamento">
            {editing ? `Editar lançamento de ${editing.ticker}` : 'Novo lançamento'}
          </CardTitle>
        </CardHeader>
        <CardContent>
          <TransactionForm
            key={editing?.id ?? `novo-${formVersion}`}
            owners={props.owners}
            editing={editing}
            onSaved={finish}
            onCancel={() => setEditing(null)}
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Histórico</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <ErrorMessage>{error || list.error}</ErrorMessage>
          {list.data.length === 0 ? (
            <p className="text-sm text-muted-foreground">Nenhum lançamento ainda.</p>
          ) : (
            <Table aria-label="Histórico de lançamentos">
              <TableHeader>
                <TableRow>
                  <TableHead>Data</TableHead>
                  <TableHead>Liquidação</TableHead>
                  <TableHead>Carteira</TableHead>
                  <TableHead>Tipo</TableHead>
                  <TableHead>Ativo</TableHead>
                  <TableHead className="text-right">Qtd</TableHead>
                  <TableHead className="text-right">Valor</TableHead>
                  <TableHead className="text-right">Ações</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {list.data.map((t) => (
                  <TableRow key={t.id}>
                    <TableCell>{formatDate(t.date)}</TableCell>
                    <TableCell>
                      {t.expected_settlement && formatDate(t.expected_settlement)}
                      {t.settlement_estimated && (
                        <div className="text-xs text-muted-foreground">prevista</div>
                      )}
                    </TableCell>
                    <TableCell>{t.owner_name}</TableCell>
                    <TableCell>{kindNames[t.kind]}</TableCell>
                    <TableCell className="font-semibold">{t.ticker}</TableCell>
                    <TableCell className="text-right">
                      {t.quantity ? formatQuantity(t.quantity, t.asset_class) : ''}
                    </TableCell>
                    <TableCell className="text-right">
                      {formatMoney(t.amount_cents ?? t.price_cents)}
                      {t.amount_cents !== null && (
                        <div className="text-xs text-muted-foreground">total</div>
                      )}
                    </TableCell>
                    <TableCell className="text-right">
                      <Button type="button" variant="ghost" onClick={() => edit(t)}>
                        Editar
                      </Button>
                      <Button type="button" variant="ghost" onClick={() => remove(t)}>
                        Excluir
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      <Cash owners={props.owners} query={props.query} />
      <WalletsCard onChanged={list.reload} />
      {people}
      <SettingsCard />
    </div>
  )
}
