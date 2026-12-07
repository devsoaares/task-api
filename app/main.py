import logging

from fastapi import Depends, FastAPI
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.v1.router import api_router
from app.core.errors import register_exception_handlers
from app.db.session import get_db

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    application = FastAPI(
        title="Task API",
        summary="API REST para gerenciamento de tarefas",
        description=(
            "API de estudo com autenticação Bearer, validação, persistência SQLite, "
            "migrações e tratamento uniforme de erros."
        ),
        version="0.1.0",
    )
    register_exception_handlers(application)
    application.include_router(api_router, prefix="/api/v1")

    @application.get(
        "/health",
        tags=["health"],
        summary="Verifica a disponibilidade da API e do banco",
    )
    def health_check(db: Session = Depends(get_db)) -> dict[str, str]:
        db.execute(text("SELECT 1"))
        return {"status": "ok"}

    return application


app = create_app()
