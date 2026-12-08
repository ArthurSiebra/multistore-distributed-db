from fastapi import APIRouter, Path, Query

from gateway.schemas.cliente import (
    ClienteCreate,
    ClienteUpdate
)

from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)

from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/clientes",
    tags=["Clientes"],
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
    summary="Cadastrar cliente"
)
def criar_cliente(dados: ClienteCreate):

    service = GlobalCRUDService()

    cliente = service.criar(
        "Cliente",
        dados.model_dump()
    )

    return SuccessResponse(
        message="Cliente cadastrado com sucesso",
        data=cliente
    )


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar clientes"
)
def listar_clientes(
    regiao: str | None = Query(default=None)
):

    service = GlobalCRUDService()

    filtros = {}

    if regiao is not None:
        filtros["regiao"] = regiao

    clientes = service.listar(
        "Cliente",
        filtros=filtros or None
    )

    return SuccessResponse(
        message="Clientes consultados com sucesso",
        data=clientes
    )


@router.get(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Buscar cliente por ID"
)
def buscar_cliente(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    cliente = service.buscar_por_id(
        "Cliente",
        identificador
    )

    return SuccessResponse(
        message="Cliente encontrado",
        data=cliente
    )


@router.put(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Atualizar cliente"
)
def atualizar_cliente(
    dados: ClienteUpdate,
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    cliente = service.atualizar(
        "Cliente",
        identificador,
        dados.model_dump(exclude_unset=True)
    )

    return SuccessResponse(
        message="Cliente atualizado com sucesso",
        data=cliente
    )


@router.delete(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Excluir cliente"
)
def excluir_cliente(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    cliente = service.excluir(
        "Cliente",
        identificador
    )

    return SuccessResponse(
        message="Cliente excluido com sucesso",
        data=cliente
    )
