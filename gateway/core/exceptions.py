import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from gateway.schemas.response import ErrorResponse
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


logger = logging.getLogger(__name__)


CRUD_STATUS_CODES = {
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.DUPLICATE_KEY: 409,
    ErrorCode.RECORD_NOT_FOUND: 404,
    ErrorCode.CONNECTION_ERROR: 503,
    ErrorCode.FRAGMENT_NOT_FOUND: 500,
    ErrorCode.DATABASE_ERROR: 500,
    ErrorCode.PARTIAL_FAILURE: 500
}


def register_exception_handlers(app: FastAPI):

    @app.exception_handler(CRUDGlobalError)
    async def crud_exception_handler(
        request: Request, exc: CRUDGlobalError
    ):
        status_code = CRUD_STATUS_CODES.get(
            exc.codigo,
            500
        )

        mensagem = exc.mensagem

        if status_code >= 500:
            logger.error(
                "Falha no CRUD global: %s",
                exc.mensagem
            )

            mensagem = (
                "Banco de dados indisponivel"
                if status_code == 503
                else "Falha interna no CRUD global"
            )

        response = ErrorResponse(
            message=mensagem,
            details={"code": exc.codigo.value}
        )

        return JSONResponse(
            status_code=status_code,
            content=response.model_dump(mode="json")
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request, exc: HTTPException
    ):
        response = ErrorResponse(
            message=str(exc.detail)
        )

        return JSONResponse(
            status_code=exc.status_code,
            content=response.model_dump(mode="json"),
            headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request, exc: RequestValidationError
    ):
        details = [
            {
                "field": ".".join(map(str, error["loc"])),
                "message": error["msg"]
            }
            for error in exc.errors()
        ]

        response = ErrorResponse(
            message="Dados invalidos na requisicao",
            details=details
        )

        return JSONResponse(
            status_code=422,
            content=response.model_dump(mode="json")
        )

    @app.exception_handler(Exception)
    async def generic_exception_handler(
        request: Request, exc: Exception
    ):
        logger.error(
            "Erro interno no gateway",
            exc_info=exc
        )

        response = ErrorResponse(
            message="Erro interno do servidor"
        )

        return JSONResponse(
            status_code=500,
            content=response.model_dump(mode="json")
        )
