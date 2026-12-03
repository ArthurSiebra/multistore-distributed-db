import unittest

from gateway.adapters.types import AdapterResult, ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.types import Operation
from gateway.services.stats import StatsService


class FakeRegistry:

    def __init__(self, catalogo, contagens=None, falhas=None):
        self.catalogo = catalogo
        self.contagens = contagens or {}
        self.falhas = falhas or set()
        self.chamadas = []

    def executar_rota(self, rota, operacao):
        self.chamadas.append((rota, operacao))

        if rota.fragmento in self.falhas:
            return AdapterResult.failure(
                ErrorCode.CONNECTION_ERROR,
                "Falha simulada de conexao."
            )

        total = self.contagens.get(
            rota.fragmento,
            1
        )

        return AdapterResult.success(total=total)


class TestStatsService(unittest.TestCase):

    def setUp(self):
        self.catalogo = Catalog()
        self.registry = FakeRegistry(self.catalogo)

        self.service = StatsService(
            catalogo=self.catalogo,
            registry=self.registry
        )

    def test_consulta_todos_os_fragmentos(self):
        resultado = self.service.gerar_estatisticas()

        self.assertEqual(
            resultado["resumo"]["total_fragmentos"],
            18
        )

        self.assertEqual(
            len(self.registry.chamadas),
            18
        )

        for rota, operacao in self.registry.chamadas:
            self.assertEqual(operacao, Operation.COUNT)

    def test_soma_fragmentos_horizontais(self):
        self.registry.contagens = {
            "CLI_N": 10,
            "CLI_NE": 20,
            "CLI_CO": 30,
            "CLI_SE": 40,
            "CLI_S": 50
        }

        resultado = self.service.gerar_estatisticas()

        cliente = resultado["entidades"]["Cliente"]

        self.assertEqual(
            cliente["total_logico"],
            150
        )

        self.assertTrue(cliente["consistente"])
        self.assertEqual(cliente["status"], "sucesso")

    def test_fragmentacao_derivada(self):
        self.registry.contagens = {
            "ITEM_N": 10,
            "ITEM_NE": 20,
            "ITEM_CO": 30,
            "ITEM_SE": 40,
            "ITEM_S": 50
        }

        resultado = self.service.gerar_estatisticas()

        itens = resultado["entidades"]["Item_Pedido"]

        self.assertEqual(
            itens["total_logico"],
            150
        )

        self.assertTrue(itens["consistente"])

    def test_fragmentacao_vertical_sem_duplicar_total(self):
        self.registry.contagens = {
            "PROD_COMERCIAL": 100,
            "PROD_OPERACIONAL": 100
        }

        resultado = self.service.gerar_estatisticas()

        produto = resultado["entidades"]["Produto"]

        self.assertEqual(
            produto["total_logico"],
            100
        )

        self.assertTrue(produto["consistente"])

        self.assertEqual(
            produto["fragmentos"]["PROD_COMERCIAL"]["total"],
            100
        )

        self.assertEqual(
            produto["fragmentos"]["PROD_OPERACIONAL"]["total"],
            100
        )

    def test_fragmentacao_vertical_inconsistente(self):
        self.registry.contagens = {
            "PROD_COMERCIAL": 100,
            "PROD_OPERACIONAL": 90
        }

        resultado = self.service.gerar_estatisticas()

        produto = resultado["entidades"]["Produto"]

        self.assertIsNone(produto["total_logico"])
        self.assertFalse(produto["consistente"])
        self.assertEqual(produto["status"], "inconsistente")

    def test_falha_em_fragmento(self):
        self.registry.falhas = {"CLI_N"}

        resultado = self.service.gerar_estatisticas()

        cliente = resultado["entidades"]["Cliente"]
        fragmento = cliente["fragmentos"]["CLI_N"]

        self.assertIsNone(cliente["total_logico"])
        self.assertIsNone(cliente["consistente"])
        self.assertEqual(cliente["status"], "parcial")

        self.assertFalse(fragmento["sucesso"])
        self.assertIsNone(fragmento["total"])

        self.assertEqual(
            resultado["resumo"]["total_falhas"],
            1
        )

        self.assertFalse(resultado["resumo"]["completo"])

    def test_totais_fisicos_por_sgbd(self):
        self.registry.contagens = {
            "PROD_COMERCIAL": 100,
            "PROD_OPERACIONAL": 100
        }

        resultado = self.service.gerar_estatisticas()

        bancos = resultado["bancos"]

        self.assertIn("postgresql", bancos)
        self.assertIn("mysql", bancos)
        self.assertIn("mongodb", bancos)

        self.assertGreater(
            bancos["postgresql"]["fragmentos_consultados"],
            0
        )

        self.assertGreater(
            bancos["mysql"]["fragmentos_consultados"],
            0
        )

        self.assertEqual(
            bancos["postgresql"]["total_registros"],
            sum(
                resultado["entidades"][entidade]["fragmentos"][fragmento]["total"]
                for entidade in resultado["entidades"]
                for fragmento, dados in resultado["entidades"][entidade]["fragmentos"].items()
                if dados["sgbd"] == "postgresql"
            )
        )


if __name__ == "__main__":
    unittest.main()
