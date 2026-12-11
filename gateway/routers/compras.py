from typing import Annotated

from fastapi import APIRouter, Header
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from gateway.schemas.compra import CompraCreate
from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)
from gateway.services.saga import SagaService
from gateway.monitoring.metrics import registrar_saga


router = APIRouter(
    prefix="/compras",
    tags=["Compras Distribuidas"]
)


@router.post(
    "",
    response_model=SuccessResponse[dict],
    responses={
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse}
    },
    summary="Executar compra distribuida com Saga"
)
def realizar_compra(
    compra: CompraCreate,
    chave: Annotated[
        str,
        Header(
            alias="Idempotency-Key",
            min_length=1,
            max_length=128
        )
    ]
):

    resultado = SagaService().executar_compra(
        chave=chave,
        solicitacao=compra.model_dump(mode="json")
    )

    estado = resultado["estado"]

    registrar_saga(estado)

    if estado == "CONCLUIDA":

        return SuccessResponse(
            message="Compra concluida com sucesso.",
            data=resultado
        )

    respostas = {
        "REJEITADA": (
            422,
            "Compra rejeitada."
        ),
        "COMPENSADA": (
            409,
            "Compra nao concluida. Operacoes compensadas."
        ),
        "FALHA_COMPENSACAO": (
            500,
            "Compra necessita de recuperacao."
        ),
        "RECUPERACAO_PENDENTE": (
            500,
            "Compra necessita de recuperacao."
        )
    }

    codigo, mensagem = respostas.get(
        estado,
        (500, "Compra em estado inesperado.")
    )

    detalhes = {
        "id_saga": str(resultado["id_saga"]),
        "estado": estado
    }

    if codigo < 500:
        detalhes["erro"] = resultado.get("erro")

    resposta = ErrorResponse(
        message=mensagem,
        details=detalhes
    )

    return JSONResponse(
        status_code=codigo,
        content=jsonable_encoder(resposta)
    )
