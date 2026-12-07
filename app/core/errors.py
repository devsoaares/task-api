import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas.errors import ProblemDetail

logger = logging.getLogger(__name__)


def _title_for_status(status_code: int) -> str:
    try:
        return HTTPStatus(status_code).phrase
    except ValueError:
        return "Erro"


def _problem_response(
    request: Request,
    status_code: int,
    detail: str,
    *,
    errors: list[dict[str, str]] | None = None,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    problem = ProblemDetail(
        type="about:blank",
        title=_title_for_status(status_code),
        status=status_code,
        detail=detail,
        instance=request.url.path,
        errors=errors,
    )
    return JSONResponse(
        status_code=status_code,
        content=problem.model_dump(exclude_none=True),
        headers=headers,
        media_type="application/problem+json",
    )


def register_exception_handlers(application: FastAPI) -> None:
    @application.exception_handler(StarletteHTTPException)
    async def handle_http_exception(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        route_details = {
            404: "Rota não encontrada.",
            405: "Método HTTP não permitido para esta rota.",
        }
        detail = (
            exc.detail
            if isinstance(exc.detail, str)
            else "A solicitação não pôde ser atendida."
        )
        if exc.detail in {"Not Found", "Method Not Allowed"}:
            detail = route_details[exc.status_code]
        return _problem_response(request, exc.status_code, detail, headers=exc.headers)

    @application.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors: list[dict[str, str]] = []
        for error in exc.errors():
            location = ".".join(str(part) for part in error.get("loc", ()))
            errors.append(
                {
                    "location": location,
                    "message": error.get("msg", "Valor inválido."),
                    "code": error.get("type", "value_error"),
                }
            )
        return _problem_response(
            request,
            422,
            "Um ou mais campos são inválidos.",
            errors=errors,
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_exception(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Erro inesperado ao processar %s", request.url.path, exc_info=exc)
        return _problem_response(
            request,
            500,
            "Ocorreu um erro interno. Tente novamente mais tarde.",
        )
