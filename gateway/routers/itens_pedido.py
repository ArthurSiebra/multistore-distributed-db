from fastapi import APIRouter, Path

from gateway.schemas.item_pedido import (
    ItemPedidoCreate,
    ItemPedidoUpdate
)

from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)

from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/itens-pedido",
    tags=["Itens de Pedido"],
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
    summary="Cadastrar item de pedido"
)
def criar_item_pedido(dados: ItemPedidoCreate):

    service = GlobalCRUDService()

    item_pedido = service.criar(
        "Item_Pedido",
        dados.model_dump()
    )

    return SuccessResponse(
        message="Item de pedido cadastrado com sucesso",
        data=item_pedido
    )


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar itens de pedido"
)
def listar_itens_pedido():

    service = GlobalCRUDService()

    itens_pedido = service.listar("Item_Pedido")

    return SuccessResponse(
        message="Itens de Pedido consultados com sucesso",
        data=itens_pedido
    )


@router.get(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Buscar item de pedido por ID"
)
def buscar_item_pedido(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    item_pedido = service.buscar_por_id(
        "Item_Pedido",
        identificador
    )

    return SuccessResponse(
        message="Item de pedido encontrado",
        data=item_pedido
    )


@router.put(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Atualizar item de pedido"
)
def atualizar_item_pedido(
    dados: ItemPedidoUpdate,
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    item_pedido = service.atualizar(
        "Item_Pedido",
        identificador,
        dados.model_dump(exclude_unset=True)
    )

    return SuccessResponse(
        message="Item de pedido atualizado com sucesso",
        data=item_pedido
    )


@router.delete(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Excluir item de pedido"
)
def excluir_item_pedido(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    item_pedido = service.excluir(
        "Item_Pedido",
        identificador
    )

    return SuccessResponse(
        message="Item de pedido excluido com sucesso",
        data=item_pedido
    )
