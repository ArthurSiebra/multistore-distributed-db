import unittest

from decimal import Decimal
from unittest.mock import Mock

from gateway.adapters.types import AdapterResult, ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import Operation
from gateway.services.ranking import RankingService
from gateway.services.crud import CRUDGlobalError


class TestRankingProdutos(unittest.TestCase):

    def setUp(self):

        self.catalogo = Catalog()
        self.registry = Mock(spec=AdapterRegistry)

        self.service = RankingService(
            catalogo=self.catalogo,
            registry=self.registry
        )

        self.service.crud = Mock()

        self.service.crud.listar.return_value = []

        self.configurar_fragmentos({})

    def produto(self, identificador):

        return {
            "id_produto": identificador,
            "nome": f"Produto {identificador}",
            "categoria": "Eletronicos",
            "preco": Decimal("100.00"),
            "estoque": 50
        }

    def venda(self, identificador, unidades, itens, valor):

        return {
            "id_produto": identificador,
            "unidades_vendidas": unidades,
            "quantidade_itens": itens,
            "faturamento": Decimal(valor)
        }

    def avaliacao(self, identificador, media, quantidade):

        return {
            "id_produto": identificador,
            "nota_media": media,
            "quantidade_avaliacoes": quantidade
        }

    def configurar_produtos(self, *identificadores):

        self.service.crud.listar.return_value = [
            self.produto(i)
            for i in identificadores
        ]

    def configurar_fragmentos(self, fragmentos, falha=None):

        def executar(rota, operacao):

            if rota.entidade == "Item_Pedido":
                self.assertEqual(
                    operacao,
                    Operation.AGGREGATE_SALES
                )

            elif rota.entidade == "Avaliacao":
                self.assertEqual(
                    operacao,
                    Operation.AGGREGATE_REVIEWS
                )

            else:
                self.fail("Entidade inesperada")

            if rota.fragmento == falha:

                return AdapterResult.failure(
                    ErrorCode.CONNECTION_ERROR,
                    "Banco indisponivel"
                )

            registros = fragmentos.get(
                rota.fragmento, []
            )

            return AdapterResult.success(
                dados=registros,
                total=len(registros)
            )

        self.registry.executar_rota.side_effect = executar

    def ranking(self):

        return self.service.gerar_ranking()["ranking"]

    def ids_ranking(self):

        return [
            produto["id_produto"]
            for produto in self.ranking()
        ]

    def test_base_vazia(self):

        resultado = self.service.gerar_ranking()

        self.assertEqual(resultado["total_produtos"], 0)
        self.assertEqual(resultado["produtos_avaliados"], 0)
        self.assertEqual(resultado["total_unidades_vendidas"], 0)
        self.assertEqual(resultado["faturamento_total"], Decimal("0"))
        self.assertEqual(resultado["ranking"], [])

    def test_consulta_todos_fragmentos(self):

        self.service.gerar_ranking()

        fragmentos = {
            chamada.args[0].fragmento
            for chamada in
            self.registry.executar_rota.call_args_list
        }

        self.assertEqual(fragmentos, {
            "ITEM_N",
            "ITEM_NE",
            "ITEM_CO",
            "ITEM_SE",
            "ITEM_S",
            "AVALIACAO"
        })

        self.assertEqual(
            self.registry.executar_rota.call_count,
            6
        )

        self.service.crud.listar.assert_called_once_with(
            "Produto"
        )

    def test_consolidacao_vendas_multiplos_bancos(self):

        self.configurar_produtos(1)

        self.configurar_fragmentos({
            "ITEM_N": [
                self.venda(1, 3, 2, "300.00")
            ],
            "ITEM_SE": [
                self.venda(1, 5, 3, "500.00")
            ]
        })

        produto = self.ranking()[0]

        self.assertEqual(produto["unidades_vendidas"], 8)
        self.assertEqual(produto["quantidade_itens"], 5)
        self.assertEqual(
            produto["faturamento"],
            Decimal("800.00")
        )

    def test_precisao_decimal(self):

        self.configurar_produtos(1)

        self.configurar_fragmentos({
            "ITEM_N": [
                self.venda(1, 1, 1, "0.10")
            ],
            "ITEM_S": [
                self.venda(1, 1, 1, "0.20")
            ]
        })

        resultado = self.service.gerar_ranking()

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("0.30")
        )

    def test_nota_media(self):

        self.configurar_produtos(1)

        self.configurar_fragmentos({
            "AVALIACAO": [
                self.avaliacao(1, 4.6666666667, 3)
            ]
        })

        produto = self.ranking()[0]

        self.assertEqual(
            produto["nota_media"],
            Decimal("4.67")
        )

        self.assertEqual(
            produto["quantidade_avaliacoes"],
            3
        )

    def test_juncao_por_id(self):

        self.configurar_produtos(1, 2)

        self.configurar_fragmentos({
            "ITEM_N": [
                self.venda(2, 7, 2, "700.00"),
                self.venda(1, 3, 1, "300.00")
            ],
            "AVALIACAO": [
                self.avaliacao(1, 5, 1),
                self.avaliacao(2, 4, 2)
            ]
        })

        produtos = {
            p["id_produto"]: p
            for p in self.ranking()
        }

        self.assertEqual(produtos[1]["unidades_vendidas"], 3)
        self.assertEqual(produtos[2]["unidades_vendidas"], 7)
        self.assertEqual(produtos[1]["nota_media"], Decimal("5"))
        self.assertEqual(produtos[2]["nota_media"], Decimal("4"))

    def test_ordenacao_nota_media(self):

        self.configurar_produtos(1, 2, 3)

        self.configurar_fragmentos({
            "AVALIACAO": [
                self.avaliacao(1, 3, 2),
                self.avaliacao(2, 5, 2),
                self.avaliacao(3, 4, 2)
            ]
        })

        self.assertEqual(
            self.ids_ranking(),
            [2, 3, 1]
        )

    def test_desempate_quantidade_avaliacoes(self):

        self.configurar_produtos(1, 2)

        self.configurar_fragmentos({
            "AVALIACAO": [
                self.avaliacao(1, 4.5, 2),
                self.avaliacao(2, 4.5, 10)
            ]
        })

        self.assertEqual(self.ids_ranking(), [2, 1])

    def test_desempate_unidades_vendidas(self):

        self.configurar_produtos(1, 2)

        self.configurar_fragmentos({
            "AVALIACAO": [
                self.avaliacao(1, 5, 2),
                self.avaliacao(2, 5, 2)
            ],
            "ITEM_N": [
                self.venda(1, 2, 1, "200.00"),
                self.venda(2, 8, 1, "800.00")
            ]
        })

        self.assertEqual(self.ids_ranking(), [2, 1])

    def test_desempate_id(self):

        self.configurar_produtos(3, 2, 1)

        self.assertEqual(
            self.ids_ranking(),
            [1, 2, 3]
        )

    def test_produto_sem_avaliacoes(self):

        self.configurar_produtos(1, 2)

        self.configurar_fragmentos({
            "AVALIACAO": [
                self.avaliacao(2, 4, 1)
            ],
            "ITEM_N": [
                self.venda(1, 10, 1, "1000.00")
            ]
        })

        ranking = self.ranking()

        self.assertEqual(ranking[0]["id_produto"], 2)
        self.assertEqual(ranking[1]["id_produto"], 1)
        self.assertIsNone(ranking[1]["nota_media"])
        self.assertEqual(
            ranking[1]["quantidade_avaliacoes"],
            0
        )

    def test_produto_sem_vendas(self):

        self.configurar_produtos(1)

        produto = self.ranking()[0]

        self.assertEqual(produto["unidades_vendidas"], 0)
        self.assertEqual(produto["quantidade_itens"], 0)
        self.assertEqual(produto["faturamento"], Decimal("0"))
        self.assertIsNone(produto["nota_media"])

    def test_posicoes_ranking(self):

        self.configurar_produtos(1, 2, 3)

        self.assertEqual(
            [p["posicao"] for p in self.ranking()],
            [1, 2, 3]
        )

    def validar_falha(self, fragmento):

        self.configurar_produtos(1)

        self.configurar_fragmentos(
            {
                "ITEM_N": [
                    self.venda(1, 2, 1, "200.00")
                ]
            },
            falha=fragmento
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            self.service.gerar_ranking()

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )

    def test_falha_postgresql(self):

        self.validar_falha("ITEM_N")

    def test_falha_mysql(self):

        self.validar_falha("ITEM_SE")

    def test_falha_mongodb(self):

        self.validar_falha("AVALIACAO")


if __name__ == "__main__":
    unittest.main()
