from fastapi import APIRouter, Path

from gateway.schemas.produto import (
    ProdutoCreate,
    ProdutoUpdate
)

from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)

from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/produtos",
    tags=["Produtos"],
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
    summary="Cadastrar produto"
)
def criar_produto(dados: ProdutoCreate):

    service = GlobalCRUDService()

    produto = service.criar(
        "Produto",
        dados.model_dump()
    )

    return SuccessResponse(
        message="Produto cadastrado com sucesso",
        data=produto
    )


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar produtos"
)
def listar_produtos():

    service = GlobalCRUDService()

    produtos = service.listar("Produto")

    return SuccessResponse(
        message="Produtos consultados com sucesso",
        data=produtos
    )


@router.get(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Buscar produto por ID"
)
def buscar_produto(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    produto = service.buscar_por_id(
        "Produto",
        identificador
    )

    return SuccessResponse(
        message="Produto encontrado",
        data=produto
    )


@router.put(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Atualizar produto"
)
def atualizar_produto(
    dados: ProdutoUpdate,
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    produto = service.atualizar(
        "Produto",
        identificador,
        dados.model_dump(exclude_unset=True)
    )

    return SuccessResponse(
        message="Produto atualizado com sucesso",
        data=produto
    )


@router.delete(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Excluir produto"
)
def excluir_produto(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    produto = service.excluir(
        "Produto",
        identificador
    )

    return SuccessResponse(
        message="Produto excluido com sucesso",
        data=produto
    )
