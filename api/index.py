from api.main import app
from api.workflows import router as workflows_router
from api.owner_mfa import router as owner_mfa_router

app.include_router(workflows_router)
app.include_router(owner_mfa_router)

__all__ = ["app"]
