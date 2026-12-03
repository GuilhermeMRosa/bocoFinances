import { useCallback, useEffect, useState } from 'react'
import { Button } from '@/components/ui/button'

type Status = 'verificando' | 'ok' | 'erro'

const mensagens: Record<Status, string> = {
  verificando: 'Verificando o servidor...',
  ok: 'Servidor conectado.',
  erro: 'Sem resposta do servidor. Confira se o back-end está rodando.',
}

async function consultarServidor(): Promise<Status> {
  try {
    const resposta = await fetch('/api/health')
    return resposta.ok ? 'ok' : 'erro'
  } catch {
    return 'erro'
  }
}

function App() {
  const [status, setStatus] = useState<Status>('verificando')

  useEffect(() => {
    consultarServidor().then(setStatus)
  }, [])

  const tentarDeNovo = useCallback(() => {
    setStatus('verificando')
    consultarServidor().then(setStatus)
  }, [])

  return (
    <main className="flex min-h-svh flex-col items-center justify-center gap-4 p-6 text-center">
      <h1 className="text-3xl font-semibold">bocoFinances</h1>
      <p role="status" className="text-muted-foreground">
        {mensagens[status]}
      </p>
      <Button onClick={tentarDeNovo} disabled={status === 'verificando'}>
        Verificar de novo
      </Button>
    </main>
  )
}

export default App
