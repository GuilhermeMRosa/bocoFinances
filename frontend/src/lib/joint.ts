import { createContext, useContext } from 'react'

/** Nome que o usuário deu à carteira conjunta, e como recarregá-lo depois de trocar. */
export const JointWallet = createContext({ name: 'Conjunta', reload: () => {} })

export const useJointWallet = () => useContext(JointWallet)
