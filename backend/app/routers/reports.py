import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app import schemas
from app.routers.deps import Db
from app.services import benchmark, cash, export, reports
from app.services.indices import BcbProvider, IndexProvider

router = APIRouter(prefix="/api", tags=["relatórios"])


def get_indices() -> IndexProvider:
    return BcbProvider()


Indices = Annotated[IndexProvider, Depends(get_indices)]


@router.get("/reports/dividends", response_model=schemas.DividendReport)
def dividend_report(db: Db, owner: int | None = None):
    return reports.dividends(db, owner, dt.date.today())


@router.get("/reports/sales", response_model=list[schemas.SalesMonth])
def sales_report(db: Db, owner: int | None = None):
    return reports.sales(db, owner)


@router.get("/reports/benchmark", response_model=schemas.BenchmarkOut)
def benchmark_report(db: Db, provider: Indices, owner: int | None = None):
    return benchmark.compare(db, owner, provider, dt.date.today())


@router.get("/reports/cash", response_model=schemas.CashStatement)
def cash_report(db: Db, owner: int | None = None, until: dt.date | None = None):
    return cash.statement(db, owner, until or dt.date.today())


@router.get("/export")
def export_data(db: Db):
    name = f"bocofinances-{dt.date.today().isoformat()}.zip"
    return Response(
        export.build_zip(db),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )
