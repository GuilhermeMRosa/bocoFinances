// dinheiro circula como inteiro em centavos; o texto nunca passa por float
const FORMATO = /^(\d{1,3}(\.\d{3})+|\d+)(,\d{1,2})?$/

export function parseCents(text: string): number | null {
  const value = text.trim().replace(/^R\$\s*/, '')
  if (!FORMATO.test(value)) return null
  const [reais, centavos = ''] = value.replaceAll('.', '').split(',')
  const cents = Number(reais + centavos.padEnd(2, '0'))
  return Number.isSafeInteger(cents) ? cents : null
}

const moeda = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' })

export const formatMoney = (cents: number) => moeda.format(cents / 100)

export const formatSigned = (cents: number) => (cents > 0 ? '+ ' : '') + formatMoney(cents)

export const centsToInput = (cents: number) => (cents / 100).toFixed(2).replace('.', ',')

export const formatPercent = (ratio: number) =>
  new Intl.NumberFormat('pt-BR', { style: 'percent', maximumFractionDigits: 2 }).format(ratio)

export const formatDate = (iso: string) => iso.slice(0, 10).split('-').reverse().join('/')

export function today(): string {
  const now = new Date()
  const two = (n: number) => String(n).padStart(2, '0')
  return `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`
}

export const resultColor = (cents: number) =>
  cents > 0 ? 'text-[#067647]' : cents < 0 ? 'text-[#b42318]' : ''
