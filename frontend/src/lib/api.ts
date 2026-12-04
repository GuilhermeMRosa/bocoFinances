export type AssetClass = 'stock' | 'fii' | 'etf' | 'bdr' | 'crypto'
export type TransactionKind = 'buy' | 'sell' | 'dividend'
export type CashKind = 'deposit' | 'withdrawal'

export const classNames: Record<AssetClass, string> = {
  stock: 'Ação',
  fii: 'Fundo imobiliário',
  etf: 'ETF',
  bdr: 'BDR',
  crypto: 'Criptomoeda',
}

export const kindNames: Record<TransactionKind, string> = {
  buy: 'Compra',
  sell: 'Venda',
  dividend: 'Provento',
}

export interface Owner {
  id: number
  name: string
}

export interface TransactionInput {
  owner_id: number | null // null: carteira conjunta
  ticker: string
  asset_class: AssetClass
  kind: TransactionKind
  date: string
  quantity: number // em cripto, em unidades de 0,00000001
  price_cents: number
  amount_cents: number | null // só cripto: valor da operação sem taxas
  fees_cents: number
  notes: string
  reference_price_cents: number | null
  reference_at: string | null
}

export interface Transaction extends TransactionInput {
  id: number
  owner_name: string
}

export interface CashMovement {
  id: number
  owner_id: number
  owner_name: string
  date: string
  kind: CashKind
  amount_cents: number
  shared: boolean
  pool_value_cents: number | null
}

export interface FixedIncome {
  id: number
  owner_id: number | null
  owner_name: string
  name: string
  date: string
  invested_cents: number
  value_cents: number
}

export interface Slice {
  share: number
  value_cents: number
}

export interface Shares {
  total_cents: number
  invested_cents: number
  cash_cents: number
  estimated_movements: number
  people: {
    owner_id: number
    owner_name: string
    contributed_cents: number
    proportion: Slice
    quotas: Slice
  }[]
}

export interface Reference {
  price_cents: number
  at: string
  source: string
}

export interface RefreshResult {
  updated: string[]
  recent: string[]
  failed: { ticker: string; error: string }[]
}

export interface Settings {
  price_warning_percent: number
  brapi_configured: boolean
}

export interface HistoryEntry {
  id: number
  at: string
  origin: 'site' | 'mcp'
  action: string
  entity: string
  summary: string
  before: Record<string, string | null> | null
  after: Record<string, string | null> | null
}

export interface Asset {
  id: number
  ticker: string
  asset_class: AssetClass
}

export interface Position {
  asset_id: number
  ticker: string
  asset_class: AssetClass
  quantity: number
  average_price_cents: number
  cost_cents: number
  quote_cents: number | null
  quote_at: string | null
  quote_source: string | null
  quote_needs_review: boolean
  value_cents: number | null
  unrealized_cents: number | null
}

export interface Summary {
  cost_cents: number
  value_cents: number
  unrealized_cents: number
  quoted_cost_cents: number
  missing_quotes: number
  realized_cents: number
  dividends_cents: number
  contributed_cents: number
  cash_cents: number
  contributions: { owner_id: number; owner_name: string; contributed_cents: number }[]
  distribution: { asset_class: AssetClass | 'fixed'; value_cents: number }[]
}

function errorMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Dados inválidos. Confira os campos.'
  return 'Não foi possível concluir. Confira se o back-end está rodando.'
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  }).catch(() => null)
  if (!response?.ok) {
    const data = await response?.json().catch(() => null)
    throw new Error(errorMessage(data?.detail))
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}
