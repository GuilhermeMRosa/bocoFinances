from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.paths import FRONTEND_DIST
from app.routers import (
    cash,
    fixed_income,
    history,
    imports,
    owners,
    portfolio,
    quotes,
    reports,
    transactions,
    wallets,
)
from app.services.entries import EntryError
from app.web import mount_frontend

app = FastAPI(title="bocoFinances")

for module in (
    owners,
    transactions,
    cash,
    fixed_income,
    portfolio,
    quotes,
    history,
    reports,
    imports,
    wallets,
):
    app.include_router(module.router)


@app.exception_handler(EntryError)
def entry_error(_: Request, error: EntryError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=error.status)


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


mount_frontend(app, FRONTEND_DIST)
