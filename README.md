# bocoFinances

**Boco Finances**, o seu pequeno app para bocós em finanças. Acompanhe ações, FIIs, renda fixa e proventos, sozinho ou em carteira conjunta, com os dados guardados no seu próprio computador.

Estado atual: dá para cadastrar pessoas, registrar aportes, compras, vendas e proventos, manter uma carteira conjunta e ver a parte de cada pessoa por proporção ou por cotas, distribuir o saldo entre vários ativos e acompanhar renda fixa com valor informado à mão. A cotação pode ser digitada, buscada na brapi ou gravada pelo Claude via MCP. A importação dos extratos da B3 ainda não foi implementada.

Valores em reais são guardados como centavos inteiros, nunca como `float`.

## Como rodar em desenvolvimento

Precisa de Python 3.12 ou mais novo e Node 24. Os comandos são para PowerShell, a partir da raiz do projeto.

Back-end:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m alembic upgrade head
.venv\Scripts\python -m uvicorn app.main:app --reload
```

Front-end, em outro terminal:

```powershell
cd frontend
npm install
npm run dev
```

Abra o endereço que o Vite mostrar (normalmente http://localhost:5173).

## Criptomoedas

Escolha a classe **Criptomoeda** e informe a quantidade com até 8 casas e o valor da operação sem as taxas. A brapi não é consultada para cripto: digite a cotação ou peça ao Claude.

## Cotações

A digitação manual sempre funciona. Para usar a [brapi](https://brapi.dev), copie `.env.example` para `.env`, preencha `BRAPI_TOKEN` e reinicie o back-end. O botão **Atualizar cotações** faz uma consulta por ativo e não repete a consulta por 30 minutos. Ao lançar uma compra ou venda de hoje, o app compara o preço digitado com a referência e avisa quando a diferença passa do limite, sem bloquear.

## MCP: conversar com a carteira pelo Claude

O servidor MCP lê a carteira, grava cotações e cria, edita e apaga lançamentos e aportes. Tudo o que muda fica na tela **Histórico**, com o antes e o depois, seja feito pelo site ou pelo Claude. Cotação com salto maior que 10% fica marcada para conferência.

Depois de atualizar o projeto, rode `alembic upgrade head` e abra uma sessão nova do Claude para ele enxergar as ferramentas novas.

Claude Code, no PowerShell, trocando o caminho pelo da sua cópia do projeto:

```powershell
claude mcp add --scope user bocofinances -- "C:\caminho\bocoFinances\backend\.venv\Scripts\python.exe" -m app.mcp_server
```

Claude Desktop, em `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "bocofinances": {
      "command": "C:\\caminho\\bocoFinances\\backend\\.venv\\Scripts\\python.exe",
      "args": ["-m", "app.mcp_server"]
    }
  }
}
```

Depois é só pedir, por exemplo: "atualize as cotações da minha carteira e me dê o resumo do dia".

## Testes

```powershell
cd backend
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check .
```

```powershell
cd frontend
npm run lint
npm run build
```

## Sobre o desenvolvimento

IA foi usada como apoio e ferramenta de construção.

## Licença

MIT. Veja [LICENSE](LICENSE).
