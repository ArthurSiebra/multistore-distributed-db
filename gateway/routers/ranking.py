from fastapi import APIRouter

from gateway.schemas.response import SuccessResponse
from gateway.services.ranking import RankingService


router = APIRouter(
    prefix="/ranking",
    tags=["Ranking de Produtos"]
)


@router.get(
    "/produtos",
    response_model=SuccessResponse[dict],
    summary="Consultar ranking global de produtos"
)
def ranking_produtos():

    resultado = RankingService().gerar_ranking()

    return SuccessResponse(
        message="Ranking de produtos consultado com sucesso.",
        data=resultado
    )
