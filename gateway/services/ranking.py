from decimal import Decimal

from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import FragmentRoute, Operation
from gateway.services.crud import (
    GlobalCRUDService,
    CRUDGlobalError
)


class RankingService:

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

        self.crud = GlobalCRUDService(
            catalogo=self.catalogo,
            registry=self.registry
        )

    def _agregar_fragmentos(self, entidade, operacao):

        fragmentos = self.catalogo.listar_fragmentos(
            entidade
        )

        registros = []

        for identificador, config in fragmentos.items():

            rota = FragmentRoute(
                entidade=entidade,
                fragmento=identificador,
                sgbd=config["sgbd"]
            )

            resultado = self.registry.executar_rota(
                rota,
                operacao
            )

            if not resultado.sucesso:
                raise CRUDGlobalError(
                    resultado.erro.codigo,
                    f"{identificador}: "
                    f"{resultado.erro.mensagem}"
                )

            registros.extend(resultado.dados or [])

        return registros

    def _consolidar_vendas(self):

        registros = self._agregar_fragmentos(
            "Item_Pedido",
            Operation.AGGREGATE_SALES
        )

        vendas = {}

        for registro in registros:

            identificador = registro["id_produto"]

            if identificador not in vendas:
                vendas[identificador] = {
                    "unidades_vendidas": 0,
                    "quantidade_itens": 0,
                    "faturamento": Decimal("0.00")
                }

            vendas[identificador]["unidades_vendidas"] += int(
                registro["unidades_vendidas"]
            )

            vendas[identificador]["quantidade_itens"] += int(
                registro["quantidade_itens"]
            )

            vendas[identificador]["faturamento"] += Decimal(
                str(registro["faturamento"])
            )

        return vendas

    def _consolidar_avaliacoes(self):

        registros = self._agregar_fragmentos(
            "Avaliacao",
            Operation.AGGREGATE_REVIEWS
        )

        avaliacoes = {}

        for registro in registros:

            identificador = registro["id_produto"]

            quantidade = int(
                registro["quantidade_avaliacoes"]
            )

            media = Decimal(
                str(registro["nota_media"])
            )

            if identificador not in avaliacoes:
                avaliacoes[identificador] = {
                    "soma_ponderada": Decimal("0"),
                    "quantidade_avaliacoes": 0
                }

            avaliacoes[identificador]["soma_ponderada"] += (
                media * quantidade
            )

            avaliacoes[identificador]["quantidade_avaliacoes"] += (
                quantidade
            )

        return avaliacoes

    def gerar_ranking(self):

        produtos = self.crud.listar("Produto")

        vendas = self._consolidar_vendas()

        avaliacoes = self._consolidar_avaliacoes()

        ranking = []

        for produto in produtos:

            identificador = produto["id_produto"]

            dados_vendas = vendas.get(
                identificador,
                {
                    "unidades_vendidas": 0,
                    "quantidade_itens": 0,
                    "faturamento": Decimal("0.00")
                }
            )

            dados_avaliacoes = avaliacoes.get(
                identificador
            )

            quantidade = 0
            nota_media = None

            if dados_avaliacoes:

                quantidade = dados_avaliacoes[
                    "quantidade_avaliacoes"
                ]

                if quantidade > 0:
                    nota_media = (
                        dados_avaliacoes["soma_ponderada"]
                        / quantidade
                    )

            ranking.append({
                "id_produto": identificador,
                "nome": produto["nome"],
                "categoria": produto["categoria"],
                "preco": produto["preco"],
                "estoque": produto["estoque"],
                "nota_media": nota_media,
                "quantidade_avaliacoes": quantidade,
                **dados_vendas
            })

        ranking.sort(
            key=lambda produto: (
                produto["nota_media"] is None,
                -(produto["nota_media"] or Decimal("0")),
                -produto["quantidade_avaliacoes"],
                -produto["unidades_vendidas"],
                produto["id_produto"]
            )
        )

        for posicao, produto in enumerate(ranking, start=1):

            produto["posicao"] = posicao

            if produto["nota_media"] is not None:
                produto["nota_media"] = round(
                    produto["nota_media"], 2
                )

        return {
            "total_produtos": len(ranking),
            "produtos_avaliados": sum(
                produto["quantidade_avaliacoes"] > 0
                for produto in ranking
            ),
            "total_unidades_vendidas": sum(
                produto["unidades_vendidas"]
                for produto in ranking
            ),
            "faturamento_total": sum(
                (
                    produto["faturamento"]
                    for produto in ranking
                ),
                Decimal("0.00")
            ),
            "ranking": ranking
        }
