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

export interface Wallet {
  id: number // a primeira carteira conjunta é a 0
  name: string
}

export interface TransactionInput {
  owner_id: number | null // null: carteira conjunta
  wallet_id: number // qual conjunta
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
  settlement_date: string | null // dia em que o dinheiro se moveu, se informado
}

export interface Transaction extends TransactionInput {
  expected_settlement: string | null
  settlement_estimated: boolean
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
  wallet_id: number
  pool_value_cents: number | null
}

export interface FixedIncome {
  id: number
  owner_id: number | null
  wallet_id: number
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

export type SplitMethod = 'proportion' | 'quotas' | 'custom'

export interface Shares {
  wallet_id: number
  name: string
  method: SplitMethod
  custom_defined: boolean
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
    custom: Slice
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

export interface DividendReport {
  total_cents: number
  last_12_months_cents: number
  months: { month: string; value_cents: number }[]
  assets: { ticker: string; value_cents: number }[]
}

export interface SalesMonth {
  month: string
  asset_class: AssetClass
  sold_cents: number
  result_cents: number
}

export interface IndexValue {
  value_cents: number
  until: string
}

export interface Benchmark {
  contributed_cents: number
  current_cents: number
  missing_quotes: number
  since: string | null
  cdi: IndexValue | null
  ipca: IndexValue | null
  errors: string[]
}

export interface ImportRow {
  hash: string
  date: string
  settlement_date: string | null
  match_id: number | null
  date_estimated: boolean
  kind: TransactionKind
  ticker: string
  asset_class: AssetClass
  quantity: number
  price_cents: number
  status: 'new' | 'similar' | 'imported'
  detail: string
}

export interface ImportPreview {
  kind: 'movements' | 'trades' | 'income' | 'upcoming' | 'position'
  movements: ImportRow[]
  upcoming: { ticker: string; label: string; date: string; value_cents: number }[]
  holdings: {
    ticker: string
    b3_quantity: number
    app_quantity: number
    close_cents: number | null
    matches: boolean
  }[]
  bonds: { code: string; name: string; value_cents: number }[]
  app_fixed_cents: number
  ignored: string[]
}

export interface ImportResult {
  created: number
  skipped: number
}

export interface CashStatement {
  until: string
  people: { name: string; amount_cents: number }[]
  contributed_cents: number
  sales_cents: number
  dividends_cents: number
  purchases_cents: number
  fees_cents: number
  fixed_income_cents: number
  balance_cents: number
  unsettled_sales_cents: number
  unsettled_purchases_cents: number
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
  unsettled_sales_cents: number
  contributions: { owner_id: number; owner_name: string; contributed_cents: number }[]
  distribution: { asset_class: AssetClass | 'fixed'; value_cents: number }[]
}

function errorMessage(detail: unknown): string {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) return 'Dados inválidos. Confira os campos.'
  return 'Não foi possível concluir. Confira se o back-end está rodando.'
}

export async function api<T>(path: string, method = 'GET', body?: unknown): Promise<T> {
  const file = body instanceof Blob
  const response = await fetch(`/api${path}`, {
    method,
    headers: body
      ? { 'Content-Type': file ? 'application/octet-stream' : 'application/json' }
      : undefined,
    body: file ? body : body ? JSON.stringify(body) : undefined,
  }).catch(() => null)
  if (!response?.ok) {
    const data = await response?.json().catch(() => null)
    throw new Error(errorMessage(data?.detail))
  }
  return (response.status === 204 ? undefined : await response.json()) as T
}
