import { createContext, useContext } from 'react'
import type { Wallet } from '@/lib/api'

export const FIRST_WALLET: Wallet = { id: 0, name: 'Conjunta' }

export const Wallets = createContext({ list: [FIRST_WALLET], reload: () => {} })

export function useWallets() {
  const { list, reload } = useContext(Wallets)
  const nameOf = (id: number) => list.find((w) => w.id === id)?.name ?? FIRST_WALLET.name
  return { list, reload, nameOf }
}

// no filtro e nos formulários: maior que zero é pessoa, zero ou negativo é carteira conjunta
export const scopeOf = (walletId: number) => 0 - walletId

export function target(value: unknown): { owner_id: number | null; wallet_id: number } {
  const scope = Number(value ?? 0)
  return scope > 0 ? { owner_id: scope, wallet_id: 0 } : { owner_id: null, wallet_id: 0 - scope }
}
