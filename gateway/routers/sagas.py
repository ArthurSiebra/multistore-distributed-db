from uuid import UUID

from fastapi import APIRouter, Query

from gateway.repositories.saga import SagaRepository
from gateway.schemas.response import SuccessResponse


router = APIRouter(
    prefix="/sagas",
    tags=["Monitoramento de Sagas"]
)


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar transacoes Saga"
)
def listar_sagas(
    estado: str | None = None,
    limite: int = Query(default=100, ge=1, le=1000)
):

    resultado = SagaRepository().listar(
        estado=estado,
        limite=limite
    )

    return SuccessResponse(
        message="Sagas consultadas com sucesso.",
        data=resultado
    )


@router.get(
    "/{id_saga}",
    response_model=SuccessResponse[dict],
    summary="Consultar estado de uma Saga"
)
def consultar_saga(id_saga: UUID):

    resultado = SagaRepository().buscar(str(id_saga))

    return SuccessResponse(
        message="Saga consultada com sucesso.",
        data=resultado
    )


@router.get(
    "/{id_saga}/etapas",
    response_model=SuccessResponse[list[dict]],
    summary="Consultar historico de execucao da Saga"
)
def consultar_etapas(id_saga: UUID):

    repositorio = SagaRepository()

    repositorio.buscar(str(id_saga))

    resultado = repositorio.listar_etapas(str(id_saga))

    return SuccessResponse(
        message="Etapas consultadas com sucesso.",
        data=resultado
    )
