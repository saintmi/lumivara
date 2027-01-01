from api.accounting import router as accounting_router
from api.finance import router as finance_router
from api.main import app
from api.workflows import router as workflows_router

app.include_router(workflows_router)
app.include_router(accounting_router)
app.include_router(finance_router)

__all__ = ["app"]
