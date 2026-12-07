from typing import Literal

from fastapi import APIRouter

from gateway.schemas.response import SuccessResponse
from gateway.services.crud import GlobalCRUDService


router = APIRouter(
    prefix="/reconstrucao",
    tags=["Reconstrucao Global"]
)


Entidade = Literal[
    "Cliente",
    "Produto",
    "Pedido",
    "Item_Pedido",
    "Avaliacao"
]


@router.get(
    "/{entidade}",
    response_model=SuccessResponse[dict],
    summary="Reconstruir entidade global",
    description=(
        "Reconstrucao de entidades distribuidas "
        "por uniao horizontal ou juncao vertical."
    )
)
def reconstruir_entidade(entidade: Entidade):

    service = GlobalCRUDService()

    tipo = service.catalogo.obter_tipo_fragmentacao(
        entidade
    )

    fragmentos = service.catalogo.listar_fragmentos(
        entidade
    )

    registros = service.listar(entidade)

    operacoes = {
        "horizontal_primaria": "UNION",
        "horizontal_derivada": "UNION",
        "vertical": "JOIN",
        "nao_fragmentada": "NONE"
    }

    return SuccessResponse(
        message="Reconstrucao realizada com sucesso.",
        data={
            "entidade": entidade,
            "tipo_fragmentacao": tipo,
            "operacao": operacoes[tipo],
            "chave_primaria": (
                service.catalogo.obter_chave_primaria(
                    entidade
                )
            ),
            "fragmentos": [
                {
                    "fragmento": nome,
                    "sgbd": config["sgbd"]
                }
                for nome, config in fragmentos.items()
            ],
            "total": len(registros),
            "registros": registros
        }
    )
