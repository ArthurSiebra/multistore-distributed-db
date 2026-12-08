from fastapi import APIRouter, Query

from gateway.schemas.response import SuccessResponse
from gateway.services.aggregation import AggregationService


router = APIRouter(
    prefix="/agregacao",
    tags=["Agregacao Distribuida"]
)


@router.get(
    "/faturamento/regiao",
    response_model=SuccessResponse[dict]
)
def faturamento_por_regiao(
    status: str | None = Query(default=None),
    regiao: str | None = Query(default=None)
):
    filtros = {}

    if status is not None:
        filtros["status"] = status

    if regiao is not None:
        filtros["regiao"] = regiao

    filtros = filtros or None

    resultado = AggregationService().agregar_pedidos(
        agrupamento="regiao",
        filtros=filtros
    )

    return SuccessResponse(
        message="Faturamento por regiao consultado com sucesso.",
        data=resultado
    )


@router.get(
    "/faturamento/mes",
    response_model=SuccessResponse[dict]
)
def faturamento_por_mes(
    status: str | None = Query(default=None),
    regiao: str | None = Query(default=None)
):
    filtros = {}

    if status is not None:
        filtros["status"] = status

    if regiao is not None:
        filtros["regiao"] = regiao

    filtros = filtros or None

    resultado = AggregationService().agregar_pedidos(
        agrupamento="mes",
        filtros=filtros
    )

    return SuccessResponse(
        message="Faturamento por mes consultado com sucesso.",
        data=resultado
    )


@router.get(
    "/faturamento/total",
    response_model=SuccessResponse[dict]
)
def faturamento_total(
    status: str | None = Query(default=None),
    regiao: str | None = Query(default=None)
):
    filtros = {}

    if status is not None:
        filtros["status"] = status

    if regiao is not None:
        filtros["regiao"] = regiao

    filtros = filtros or None

    resultado = AggregationService().agregar_pedidos(
        agrupamento="total",
        filtros=filtros
    )

    return SuccessResponse(
        message="Faturamento total consultado com sucesso.",
        data=resultado
    )
