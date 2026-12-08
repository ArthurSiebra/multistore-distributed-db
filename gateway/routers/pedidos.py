from fastapi import APIRouter, Path, Query

from gateway.schemas.pedido import (
    PedidoCreate,
    PedidoUpdate
)

from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)

from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/pedidos",
    tags=["Pedidos"],
    responses={
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse},
        422: {"model": ErrorResponse},
        500: {"model": ErrorResponse},
        503: {"model": ErrorResponse}
    }
)


@router.post(
    "",
    status_code=201,
    response_model=SuccessResponse[dict],
    summary="Cadastrar pedido"
)
def criar_pedido(dados: PedidoCreate):

    service = GlobalCRUDService()

    pedido = service.criar(
        "Pedido",
        dados.model_dump()
    )

    return SuccessResponse(
        message="Pedido cadastrado com sucesso",
        data=pedido
    )


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar pedidos"
)
def listar_pedidos(
    regiao: str | None = Query(default=None),
    status: str | None = Query(default=None)
):

    service = GlobalCRUDService()

    filtros = {}

    if regiao is not None:
        filtros["regiao"] = regiao

    if status is not None:
        filtros["status"] = status

    pedidos = service.listar(
        "Pedido",
        filtros=filtros or None
    )

    return SuccessResponse(
        message="Pedidos consultados com sucesso",
        data=pedidos
    )


@router.get(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Buscar pedido por ID"
)
def buscar_pedido(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    pedido = service.buscar_por_id(
        "Pedido",
        identificador
    )

    return SuccessResponse(
        message="Pedido encontrado",
        data=pedido
    )


@router.put(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Atualizar pedido"
)
def atualizar_pedido(
    dados: PedidoUpdate,
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    pedido = service.atualizar(
        "Pedido",
        identificador,
        dados.model_dump(exclude_unset=True)
    )

    return SuccessResponse(
        message="Pedido atualizado com sucesso",
        data=pedido
    )


@router.delete(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Excluir pedido"
)
def excluir_pedido(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    pedido = service.excluir(
        "Pedido",
        identificador
    )

    return SuccessResponse(
        message="Pedido excluido com sucesso",
        data=pedido
    )
