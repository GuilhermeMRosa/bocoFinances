import { ErrorMessage } from '@/components/field'
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card'
import type { HistoryEntry } from '@/lib/api'
import { useLoad } from '@/lib/hooks'
import { formatDate } from '@/lib/money'

const actions: Record<string, string> = { criar: 'Criou', editar: 'Editou', apagar: 'Apagou' }

function Changes({ entry }: { entry: HistoryEntry }) {
  const fields = Object.keys(entry.after ?? entry.before ?? {})
  // numa edição, só interessa o que mudou
  const shown =
    entry.before && entry.after
      ? fields.filter((f) => entry.before?.[f] !== entry.after?.[f])
      : fields
  if (shown.length === 0) return <p className="text-muted-foreground">Nada mudou.</p>
  return (
    <ul className="mt-1 text-muted-foreground">
      {shown.map((field) => (
        <li key={field}>
          {field}:{' '}
          {entry.before && entry.after
            ? `${entry.before[field] || 'vazio'} → ${entry.after[field] || 'vazio'}`
            : (entry.after ?? entry.before)?.[field] || 'vazio'}
        </li>
      ))}
    </ul>
  )
}

export function HistoryPage() {
  const history = useLoad<HistoryEntry[]>('/history', [])
  return (
    <Card>
      <CardHeader>
        <CardTitle>O que foi criado, editado e apagado</CardTitle>
      </CardHeader>
      <CardContent className="flex flex-col gap-3">
        <ErrorMessage>{history.error}</ErrorMessage>
        {history.data.length === 0 ? (
          <p className="text-sm text-muted-foreground">Nenhuma alteração registrada ainda.</p>
        ) : (
          <ul className="flex flex-col divide-y text-sm">
            {history.data.map((entry) => (
              <li key={entry.id} className="py-3">
                <p className="text-xs text-muted-foreground">
                  {formatDate(entry.at)} {entry.at.slice(11, 16)} ·{' '}
                  {entry.origin === 'mcp' ? 'Claude (MCP)' : 'Site'}
                </p>
                <p className="font-medium">
                  {actions[entry.action] ?? entry.action} {entry.entity}: {entry.summary}
                </p>
                {(entry.before || entry.after) && (
                  <details className="mt-1">
                    <summary className="cursor-pointer">Detalhes</summary>
                    <Changes entry={entry} />
                  </details>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
