# bocoFinances

App local para acompanhar uma carteira de ações, FIIs e renda fixa simples. Os dados ficam no seu computador.

Estado atual: núcleo pronto. Dá para cadastrar pessoas, lançar compras, vendas, proventos e aportes, e ver a carteira com preço médio, resultado em aberto e realizado. A cotação é informada à mão. Importação da B3, cotação automática e renda fixa ainda não foram implementadas.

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
