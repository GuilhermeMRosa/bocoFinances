# bocoFinances

**Boco Finances**, o seu pequeno app para bocós em finanças. Acompanhe ações, FIIs, renda fixa e proventos, sozinho ou em carteira conjunta, com os dados guardados no seu próprio computador.

Estado atual: dá para cadastrar pessoas, registrar aportes, compras, vendas e proventos, manter várias carteiras conjuntas com nome, saldo e divisão próprios, ver a parte de cada pessoa por proporção, por cotas ou por um percentual combinado, distribuir o saldo entre vários ativos e acompanhar renda fixa com valor informado à mão. Há relatórios de proventos e vendas por mês, comparação com CDI e IPCA e exportação em CSV. A cotação pode ser digitada, buscada na brapi ou gravada pelo Claude via MCP. Também importa as planilhas de movimentação e de posição da B3.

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

## Rodar com um só processo

Depois da preparação acima, dá para usar o app sem o Vite:

```powershell
cd frontend
npm run build
cd ..\backend
.venv\Scripts\python -m app.launcher
```

Ele atualiza o banco (guardando uma cópia antes, se já havia dados), sobe o servidor só para a sua máquina e abre o navegador. Ainda não existe executável pronto para baixar.

## Importar da B3

Baixe as planilhas na [Área do Investidor](https://www.investidor.b3.com.br/) e envie na tela **Importar**. Nada é gravado antes de você confirmar, e o arquivo não é guardado.

- **Movimentação:** entram compras e vendas liquidadas, rendimentos, dividendos e JCP. A planilha informa a liquidação, então a data da negociação é estimada e pode ser corrigida na prévia. As taxas não vêm na planilha. Linha já importada não entra de novo, e linha parecida com um lançamento feito à mão vem desmarcada, com um botão para só completar o lançamento existente. Outros tipos, como bonificação e desdobramento, ainda são ignorados e aparecem na lista de linhas ignoradas.
- **Negociação:** o dia certo de cada compra e venda.
- **Proventos recebidos:** entram como proventos. **Proventos a receber** são só mostrados.
- A mesma operação presente em duas planilhas não entra duas vezes. Em linha parecida com um lançamento do app, dá para manter o seu dado ou corrigir com o da B3.
- **Posição:** compara as quantidades da B3 com as do app, mostra a renda fixa para conferência e pode gravar o preço de fechamento como cotação.

Depois de atualizar o projeto, rode `alembic upgrade head`.

## Datas e conferência do saldo

Compra e venda têm a data da negociação e a da liquidação, quando o dinheiro se move. Sem a liquidação informada, o app prevê dois dias úteis, sem contar feriados. Venda ainda não liquidada entra no saldo marcada como a receber.

O quadro **Conferência do saldo**, na Carteira, mostra até uma data o que cada pessoa colocou, vendas, proventos, compras, taxas, renda fixa e o saldo que sobra. Digite o saldo que a corretora mostra para ver a diferença.

## Relatórios e cópia dos dados

A tela **Relatórios** mostra proventos por mês e por ativo, quanto os seus aportes valeriam no CDI ou corrigidos pelo IPCA (dados do [Banco Central](https://www3.bcb.gov.br/sgspub/), precisa de internet) e as vendas por mês. Ela não calcula imposto. No fim da tela dá para baixar lançamentos, aportes e renda fixa em CSV.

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
