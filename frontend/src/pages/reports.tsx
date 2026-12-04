import { Download } from 'lucide-react'
import { ErrorMessage } from '@/components/field'
import { Button } from '@/components/ui/button'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import {
  Table,
  TableBody,
  TableCaption,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table'
import { type Benchmark, classNames, type DividendReport, type SalesMonth } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { formatDate, formatMoney, formatMonth, formatSigned, resultColor } from '@/lib/money'

const empty = 'text-sm text-muted-foreground'

/** Tabela com uma barra proporcional ao maior valor, para comparar de relance. */
function Bars({ caption, rows }: { caption: string; rows: [string, number][] }) {
  const top = Math.max(...rows.map(([, value]) => value), 1)
  return (
    <Table>
      <TableCaption className="caption-top text-left font-medium text-foreground">
        {caption}
      </TableCaption>
      <TableBody>
        {rows.map(([label, value]) => (
          <TableRow key={label}>
            <TableHead scope="row" className="w-24">
              {label}
            </TableHead>
            <TableCell>
              <div
                aria-hidden="true"
                className="h-3 rounded-r-full bg-[linear-gradient(90deg,#0b3b37,#0f766e)]"
                style={{ width: `${Math.max((value / top) * 100, 0)}%` }}
              />
            </TableCell>
            <TableCell className="w-32 text-right">{formatMoney(value)}</TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  )
}

function Dividends({ query }: { query: string }) {
  const report = useLoad<DividendReport | null>(`/reports/dividends${query}`, null)
  const data = report.data
  return (
    <Card>
      <CardHeader>
        <CardTitle>Proventos</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <ErrorMessage>{report.error}</ErrorMessage>
        {data && data.months.length === 0 && (
          <p className={empty}>
            Nenhum provento ainda. Registre em{' '}
            <a className="underline" href="#lancamentos">
              Lançamentos
            </a>
            , com o tipo Provento.
          </p>
        )}
        {data && data.months.length > 0 && (
          <>
            <p className="text-sm">
              Total recebido: <strong>{formatMoney(data.total_cents)}</strong>. Nos últimos 12
              meses: <strong>{formatMoney(data.last_12_months_cents)}</strong>.
            </p>
            <div className="grid gap-6 lg:grid-cols-2">
              <Bars
                caption="Por mês"
                rows={data.months.map((m) => [formatMonth(m.month), m.value_cents])}
              />
              <Bars caption="Por ativo" rows={data.assets.map((a) => [a.ticker, a.value_cents])} />
            </div>
          </>
        )}
      </CardContent>
    </Card>
  )
}

function Comparison({ query }: { query: string }) {
  const report = useLoad<Benchmark | null>(`/reports/benchmark${query}`, null)
  const data = report.data
  const indices = data
    ? ([
        ['No CDI', data.cdi],
        ['Corrigido pelo IPCA', data.ipca],
      ] as const)
    : []
  return (
    <Card>
      <CardHeader>
        <CardTitle>Comparação com CDI e IPCA</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ErrorMessage>{report.error}</ErrorMessage>
        {!data && !report.error && <p className={empty}>Consultando o Banco Central…</p>}
        {data && !data.since && <p className={empty}>Registre um aporte para comparar.</p>}
        {data?.since && (
          <>
            <p className="text-sm">
              Aportado desde {formatDate(data.since)}:{' '}
              <strong>{formatMoney(data.contributed_cents)}</strong>. Hoje a carteira, com o saldo,
              está em <strong>{formatMoney(data.current_cents)}</strong>.
            </p>
            <dl className="flex flex-wrap gap-8">
              {indices.map(([label, index]) => {
                if (!index) return null
                const difference = data.current_cents - index.value_cents
                return (
                  <div key={label}>
                    <dt className="text-sm text-muted-foreground">{label}</dt>
                    <dd className="text-2xl font-bold">{formatMoney(index.value_cents)}</dd>
                    <dd className={`text-sm ${resultColor(difference)}`}>
                      carteira: {formatSigned(difference)}
                    </dd>
                    <dd className="text-xs text-muted-foreground">
                      dados até {formatDate(index.until)}
                    </dd>
                  </div>
                )
              })}
            </dl>
            {data.errors.map((error) => (
              <p key={error} className={empty}>
                {error}.
              </p>
            ))}
            {data.missing_quotes > 0 && (
              <p className="text-sm font-medium text-destructive">
                {data.missing_quotes} ativo(s) sem cotação contam pelo custo: a comparação ainda não
                vale.
              </p>
            )}
            <p className="text-xs text-muted-foreground">
              Sem impostos nem taxas sobre o CDI e o IPCA. A data de cada aporte pesa no resultado.
            </p>
          </>
        )}
      </CardContent>
    </Card>
  )
}

function Sales({ query }: { query: string }) {
  const report = useLoad<SalesMonth[]>(`/reports/sales${query}`, [])
  return (
    <Card>
      <CardHeader>
        <CardTitle>Vendas por mês</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ErrorMessage>{report.error}</ErrorMessage>
        {report.data.length === 0 ? (
          <p className={empty}>Nenhuma venda registrada.</p>
        ) : (
          <Table aria-label="Vendas por mês e classe">
            <TableHeader>
              <TableRow>
                <TableHead>Mês</TableHead>
                <TableHead>Classe</TableHead>
                <TableHead className="text-right">Total vendido</TableHead>
                <TableHead className="text-right">Resultado</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {report.data.map((s) => (
                <TableRow key={s.month + s.asset_class}>
                  <TableCell>{formatMonth(s.month)}</TableCell>
                  <TableCell>{classNames[s.asset_class]}</TableCell>
                  <TableCell className="text-right">{formatMoney(s.sold_cents)}</TableCell>
                  <TableCell className={`text-right ${resultColor(s.result_cents)}`}>
                    {formatSigned(s.result_cents)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        <p className="text-xs text-muted-foreground">
          Serve de apoio para o imposto de renda. O app não calcula o imposto, não separa day trade
          e não compensa prejuízo.
        </p>
      </CardContent>
    </Card>
  )
}

export function ReportsPage({ query }: { query: string }) {
  return (
    <div className="flex flex-col gap-4">
      <Dividends query={query} />
      <Comparison query={query} />
      <Sales query={query} />
      <Button asChild variant="outline" className="self-start">
        <a href="/api/export" download>
          <Download aria-hidden="true" />
          Baixar cópia dos dados (CSV)
        </a>
      </Button>
    </div>
  )
}
