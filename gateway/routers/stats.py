from fastapi import APIRouter

from gateway.schemas.response import SuccessResponse
from gateway.services.stats import StatsService


router = APIRouter(
    prefix="/stats",
    tags=["Estatisticas"]
)


@router.get(
    "",
    response_model=SuccessResponse[dict],
    summary="Consultar estatisticas da fragmentacao",
    description=(
        "Retorna as contagens dos fragmentos, "
        "totais logicos das entidades e estatisticas por SGBD."
    )
)
def consultar_estatisticas():
    service = StatsService()
    estatisticas = service.gerar_estatisticas()

    return SuccessResponse(
        message="Estatisticas consultadas com sucesso.",
        data=estatisticas
    )
