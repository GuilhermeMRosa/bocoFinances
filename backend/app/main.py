from fastapi import FastAPI

from app.routers import cash, owners, portfolio, transactions

app = FastAPI(title="bocoFinances")

for module in (owners, transactions, cash, portfolio):
    app.include_router(module.router)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
