from fastapi import APIRouter, Path

from gateway.schemas.avaliacao import (
    AvaliacaoCreate,
    AvaliacaoUpdate
)

from gateway.schemas.response import (
    SuccessResponse,
    ErrorResponse
)

from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/avaliacoes",
    tags=["Avaliacoes"],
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
    summary="Cadastrar avaliacao"
)
def criar_avaliacao(dados: AvaliacaoCreate):

    service = GlobalCRUDService()

    avaliacao = service.criar(
        "Avaliacao",
        dados.model_dump()
    )

    return SuccessResponse(
        message="Avaliacao cadastrada com sucesso",
        data=avaliacao
    )


@router.get(
    "",
    response_model=SuccessResponse[list[dict]],
    summary="Listar avaliacoes"
)
def listar_avaliacoes():

    service = GlobalCRUDService()

    avaliacoes = service.listar("Avaliacao")

    return SuccessResponse(
        message="Avaliacoes consultadas com sucesso",
        data=avaliacoes
    )


@router.get(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Buscar avaliacao por ID"
)
def buscar_avaliacao(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    avaliacao = service.buscar_por_id(
        "Avaliacao",
        identificador
    )

    return SuccessResponse(
        message="Avaliacao encontrada",
        data=avaliacao
    )


@router.put(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Atualizar avaliacao"
)
def atualizar_avaliacao(
    dados: AvaliacaoUpdate,
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    avaliacao = service.atualizar(
        "Avaliacao",
        identificador,
        dados.model_dump(exclude_unset=True)
    )

    return SuccessResponse(
        message="Avaliacao atualizada com sucesso",
        data=avaliacao
    )


@router.delete(
    "/{identificador}",
    response_model=SuccessResponse[dict],
    summary="Excluir avaliacao"
)
def excluir_avaliacao(
    identificador: int = Path(
        gt=0,
        le=9223372036854775807
    )
):

    service = GlobalCRUDService()

    avaliacao = service.excluir(
        "Avaliacao",
        identificador
    )

    return SuccessResponse(
        message="Avaliacao excluida com sucesso",
        data=avaliacao
    )
