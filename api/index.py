from api.main import app
from api.workflows import router as workflows_router

app.include_router(workflows_router)

__all__ = ["app"]
