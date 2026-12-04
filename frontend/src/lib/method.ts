export type Method = 'proportion' | 'quotas'

const KEY = 'metodo-divisao'

// proporção é o padrão; cotas só para quem escolher
export const savedMethod = (): Method =>
  localStorage.getItem(KEY) === 'quotas' ? 'quotas' : 'proportion'

export const saveMethod = (method: Method) => localStorage.setItem(KEY, method)
