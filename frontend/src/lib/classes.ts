import { type AssetClass, classNames } from '@/lib/api'

export type Slice = AssetClass | 'fixed'

export const sliceNames: Record<Slice, string> = { ...classNames, fixed: 'Renda fixa' }

// cor fixa por classe, conferida para daltonismo; o nome sempre acompanha a cor
export const classColors: Record<Slice, string> = {
  etf: '#257de0',
  stock: '#f47230',
  fixed: '#00b894',
  fii: '#f2a600',
  bdr: '#ee7fac',
  crypto: '#008a17',
}
