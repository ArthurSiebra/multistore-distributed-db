import json
import os
import unittest

from collections import defaultdict
from decimal import Decimal
from urllib.request import urlopen

from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import FragmentRoute, Operation


@unittest.skipUnless(
    os.getenv("RUN_RANKING_INTEGRATION") == "1",
    "Teste de integracao desabilitado"
)
class TestRankingHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"

    def setUp(self):

        self.catalogo = Catalog()
        self.registry = AdapterRegistry(self.catalogo)

    def consultar(self, rota):

        with urlopen(
            self.BASE_URL + rota,
            timeout=60
        ) as resposta:

            self.assertEqual(resposta.status, 200)

            resultado = json.load(resposta)

        self.assertTrue(resultado["success"])

        return resultado["data"]

    def obter_fragmentos(self, entidade):

        registros = []

        fragmentos = self.catalogo.listar_fragmentos(
            entidade
        )

        for nome, config in fragmentos.items():

            rota = FragmentRoute(
                entidade=entidade,
                fragmento=nome,
                sgbd=config["sgbd"]
            )

            resultado = self.registry.executar_rota(
                rota,
                Operation.FIND
            )

            self.assertTrue(
                resultado.sucesso,
                str(resultado.erro)
            )

            registros.extend(resultado.dados or [])

        return registros

    def test_endpoint_disponivel(self):

        resultado = self.consultar("/ranking/produtos")

        campos = {
            "total_produtos",
            "produtos_avaliados",
            "total_unidades_vendidas",
            "faturamento_total",
            "ranking"
        }

        self.assertTrue(
            campos.issubset(resultado)
        )

    def test_total_produtos(self):

        produtos = self.consultar(
            "/reconstrucao/Produto"
        )

        ranking = self.consultar(
            "/ranking/produtos"
        )

        self.assertEqual(
            ranking["total_produtos"],
            produtos["total"]
        )

        self.assertEqual(
            len(ranking["ranking"]),
            produtos["total"]
        )

    def test_juncao_e_agregacao_global(self):

        produtos = self.consultar(
            "/reconstrucao/Produto"
        )["registros"]

        itens = self.obter_fragmentos(
            "Item_Pedido"
        )

        avaliacoes = self.obter_fragmentos(
            "Avaliacao"
        )

        vendas = defaultdict(
            lambda: [0, 0, Decimal("0.00")]
        )

        notas = defaultdict(list)

        for item in itens:

            identificador = item["id_produto"]
            quantidade = int(item["quantidade"])

            vendas[identificador][0] += quantidade
            vendas[identificador][1] += 1

            vendas[identificador][2] += (
                quantidade
                * Decimal(str(item["preco_unitario"]))
            )

        for avaliacao in avaliacoes:

            notas[avaliacao["id_produto"]].append(
                Decimal(str(avaliacao["nota"]))
            )

        esperados = {}

        for produto in produtos:

            identificador = produto["id_produto"]

            unidades, quantidade_itens, faturamento = (
                vendas[identificador]
            )

            avaliacoes_produto = notas[identificador]

            media = (
                sum(avaliacoes_produto)
                / len(avaliacoes_produto)
                if avaliacoes_produto
                else None
            )

            esperados[identificador] = {
                "nome": produto["nome"],
                "unidades_vendidas": unidades,
                "quantidade_itens": quantidade_itens,
                "faturamento": faturamento,
                "nota_media": media,
                "quantidade_avaliacoes": len(
                    avaliacoes_produto
                )
            }

        resultado = self.consultar(
            "/ranking/produtos"
        )

        ranking = resultado["ranking"]

        self.assertEqual(
            len(ranking),
            len(esperados)
        )

        self.assertEqual(
            {p["id_produto"] for p in ranking},
            set(esperados)
        )

        for produto in ranking:

            esperado = esperados[
                produto["id_produto"]
            ]

            for campo in [
                "nome",
                "unidades_vendidas",
                "quantidade_itens",
                "quantidade_avaliacoes"
            ]:

                self.assertEqual(
                    produto[campo],
                    esperado[campo]
                )

            self.assertEqual(
                Decimal(str(produto["faturamento"])),
                esperado["faturamento"]
            )

            if esperado["nota_media"] is None:

                self.assertIsNone(
                    produto["nota_media"]
                )

            else:

                self.assertEqual(
                    Decimal(str(produto["nota_media"])),
                    round(esperado["nota_media"], 2)
                )

        ordem_esperada = sorted(
            esperados,
            key=lambda identificador: (
                esperados[identificador]["nota_media"] is None,
                -(esperados[identificador]["nota_media"] or Decimal("0")),
                -esperados[identificador]["quantidade_avaliacoes"],
                -esperados[identificador]["unidades_vendidas"],
                identificador
            )
        )

        self.assertEqual(
            [p["id_produto"] for p in ranking],
            ordem_esperada
        )

        self.assertEqual(
            resultado["total_unidades_vendidas"],
            sum(
                p["unidades_vendidas"]
                for p in esperados.values()
            )
        )

        self.assertEqual(
            Decimal(str(resultado["faturamento_total"])),
            sum(
                (
                    p["faturamento"]
                    for p in esperados.values()
                ),
                Decimal("0.00")
            )
        )

        self.assertEqual(
            resultado["produtos_avaliados"],
            sum(
                p["quantidade_avaliacoes"] > 0
                for p in esperados.values()
            )
        )

        print(
            f"\n[OK] {len(ranking)} produtos, "
            "zero divergencias"
        )

    def test_posicoes_ranking(self):

        ranking = self.consultar(
            "/ranking/produtos"
        )["ranking"]

        self.assertEqual(
            [p["posicao"] for p in ranking],
            list(range(1, len(ranking) + 1))
        )


if __name__ == "__main__":
    unittest.main()
