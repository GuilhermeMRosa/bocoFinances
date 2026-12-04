import { useState } from 'react'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import type { Shares } from '@/lib/api'
import { type Method, savedMethod, saveMethod } from '@/lib/method'
import { formatMoney, formatPercent, formatSigned, resultColor } from '@/lib/money'

const methods = {
  proportion: {
    name: 'Proporção',
    help: 'Cada um tem a mesma fatia do total que colocou, não importa quando.',
  },
  quotas: {
    name: 'Cotas',
    help: 'Cada aporte compra um pedaço da carteira pelo valor que ela tinha naquele momento.',
  },
}

export function SharesCard({ shares }: { shares: Shares }) {
  const [method, setMethod] = useState(savedMethod)

  function choose(value: Method) {
    setMethod(value)
    saveMethod(value)
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Carteira conjunta: parte de cada um</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <p className="text-sm">
          Total {formatMoney(shares.total_cents)}: {formatMoney(shares.invested_cents)} investidos e{' '}
          {formatMoney(shares.cash_cents)} em saldo.
        </p>
        <fieldset className="flex flex-wrap gap-4">
          <legend className="mb-1 text-sm font-medium">Método de divisão</legend>
          {(Object.keys(methods) as Method[]).map((key) => (
            <label key={key} className="flex min-h-8 items-center gap-2 text-sm">
              <input
                type="radio"
                name="metodo"
                checked={method === key}
                onChange={() => choose(key)}
                className="accent-primary"
              />
              {methods[key].name}
            </label>
          ))}
        </fieldset>
        <p className="text-sm text-muted-foreground">{methods[method].help}</p>
        {method === 'quotas' && shares.estimated_movements > 0 && (
          <p className="text-sm text-muted-foreground">
            Estimado: {shares.estimated_movements} movimento(s) sem o valor da carteira.
          </p>
        )}
        <Table aria-label="Parte de cada pessoa">
          <TableHeader>
            <TableRow>
              <TableHead>Pessoa</TableHead>
              <TableHead className="text-right">Colocou</TableHead>
              <TableHead className="text-right">Parte</TableHead>
              <TableHead className="text-right">Vale hoje</TableHead>
              <TableHead className="text-right">Resultado</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {shares.people.map((p) => {
              const result = p[method].value_cents - p.contributed_cents
              return (
                <TableRow key={p.owner_id}>
                  <TableHead scope="row">{p.owner_name}</TableHead>
                  <TableCell className="text-right">{formatMoney(p.contributed_cents)}</TableCell>
                  <TableCell className="text-right">{formatPercent(p[method].share)}</TableCell>
                  <TableCell className="text-right font-semibold">
                    {formatMoney(p[method].value_cents)}
                  </TableCell>
                  <TableCell className={`text-right ${resultColor(result)}`}>
                    {formatSigned(result)}
                  </TableCell>
                </TableRow>
              )
            })}
          </TableBody>
        </Table>
      </CardContent>
    </Card>
  )
}
