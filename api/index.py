from api.main import app
from api.workflows import router as workflows_router
from api.accounting import router as accounting_router

app.include_router(workflows_router)
app.include_router(accounting_router)

__all__ = ["app"]
