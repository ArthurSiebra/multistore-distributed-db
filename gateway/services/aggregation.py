from decimal import Decimal

from gateway.adapters.types import ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import Operation, Reconstruction
from gateway.distribution.logging import registrar_plano
from gateway.distribution.routing import FragmentRouter, RoutingError
from gateway.adapters.exceptions import ValidationException
from gateway.services.crud import CRUDGlobalError


class AggregationService:

    def __init__(self, catalogo=None, registry=None):
        self.catalogo = (
            catalogo
            if catalogo is not None
            else (
                registry.catalogo
                if registry is not None
                else Catalog()
            )
        )

        self.registry = (
            registry
            if registry is not None
            else AdapterRegistry(self.catalogo)
        )

    def agregar_pedidos(
        self,
        agrupamento="regiao",
        filtros=None
    ):
        if agrupamento not in {"regiao", "mes", "total"}:
            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Agrupamento invalido."
            )

        router = FragmentRouter(self.catalogo)

        try:

            plano = router.planejar_leitura(
                "Pedido",
                filtros=filtros
            )

        except (RoutingError, ValidationException) as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                str(erro)
            ) from erro

        plano.operacao = Operation.AGGREGATE
        plano.reconstrucao = Reconstruction.NONE

        registrar_plano(plano, self.catalogo)

        grupos = {}
        detalhes = []

        total_faturamento = Decimal("0.00")
        total_pedidos = 0

        for rota in plano.rotas:

            identificador = rota.fragmento

            rota.agrupamento = agrupamento

            resultado = self.registry.executar_rota(
                rota,
                Operation.AGGREGATE
            )

            if not resultado.sucesso:
                raise CRUDGlobalError(
                    resultado.erro.codigo,
                    f"{identificador}: {resultado.erro.mensagem}"
                )

            faturamento_fragmento = Decimal("0.00")
            pedidos_fragmento = 0

            for registro in resultado.dados or []:

                grupo = (
                    "total"
                    if agrupamento == "total"
                    else registro["grupo"]
                )

                faturamento = Decimal(
                    str(registro["faturamento"])
                )

                quantidade = int(
                    registro["quantidade_pedidos"]
                )

                if grupo not in grupos:
                    grupos[grupo] = {
                        "faturamento": Decimal("0.00"),
                        "quantidade_pedidos": 0
                    }

                grupos[grupo]["faturamento"] += faturamento
                grupos[grupo]["quantidade_pedidos"] += quantidade

                faturamento_fragmento += faturamento
                pedidos_fragmento += quantidade

            total_faturamento += faturamento_fragmento
            total_pedidos += pedidos_fragmento

            detalhes.append({
                "fragmento": identificador,
                "sgbd": rota.sgbd,
                "faturamento": faturamento_fragmento,
                "quantidade_pedidos": pedidos_fragmento
            })

        return {
            "agrupamento": agrupamento,
            "total_fragmentos": len(detalhes),
            "faturamento_total": total_faturamento,
            "quantidade_pedidos": total_pedidos,
            "grupos": [
                {
                    "grupo": grupo,
                    **dados
                }
                for grupo, dados in sorted(grupos.items())
            ],
            "fragmentos": detalhes
        }
