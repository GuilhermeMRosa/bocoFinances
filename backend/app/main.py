from fastapi import FastAPI

from app.routers import cash, fixed_income, owners, portfolio, transactions

app = FastAPI(title="bocoFinances")

for module in (owners, transactions, cash, fixed_income, portfolio):
    app.include_router(module.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
