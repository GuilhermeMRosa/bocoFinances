import { useCallback, useEffect, useState } from 'react'
import { api } from '@/lib/api'

export function useLoad<T>(path: string, initial: T) {
  const [data, setData] = useState<T>(initial)
  const [error, setError] = useState('')
  const [version, setVersion] = useState(0)

  useEffect(() => {
    let active = true
    api<T>(path).then(
      (result) => {
        if (!active) return
        setData(result)
        setError('')
      },
      (reason: Error) => active && setError(reason.message),
    )
    return () => {
      active = false
    }
  }, [path, version])

  const reload = useCallback(() => setVersion((v) => v + 1), [])

  return { data, error, reload }
}

/** Executa uma ação, guarda o erro e evita envio duplicado. */
export function useSubmit() {
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  async function run(action: () => Promise<unknown>) {
    setBusy(true)
    setError('')
    try {
      await action()
    } catch (reason) {
      setError((reason as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return { error, busy, run, clear: () => setError('') }
}
