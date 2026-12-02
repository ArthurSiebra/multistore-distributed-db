import unittest

from unittest.mock import Mock

from gateway.distribution.registry import (
    AdapterRegistry,
    RegistryError
)

from gateway.distribution.routing import FragmentRouter
from gateway.distribution.types import Operation

from gateway.adapters.base import DatabaseAdapter
from gateway.adapters.types import AdapterResult
from gateway.adapters.postgresql import PostgreSQLAdapter
from gateway.adapters.mysql import MySQLAdapter
from gateway.adapters.mongodb import MongoDBAdapter


class TestRegistry(unittest.TestCase):

    def setUp(self):
        self.registry = AdapterRegistry()
        self.router = FragmentRouter(
            self.registry.catalogo
        )

    def test_total_adapters(self):
        self.assertEqual(
            len(self.registry.listar_adapters()), 3
        )

    def test_adapter_postgresql(self):
        self.assertIsInstance(
            self.registry.obter_adapter("postgresql"),
            PostgreSQLAdapter
        )

    def test_adapter_mysql(self):
        self.assertIsInstance(
            self.registry.obter_adapter("mysql"),
            MySQLAdapter
        )

    def test_adapter_mongodb(self):
        self.assertIsInstance(
            self.registry.obter_adapter("mongodb"),
            MongoDBAdapter
        )

    def test_fragmento_postgresql(self):
        self.assertIsInstance(
            self.registry.obter_adapter_fragmento(
                "Cliente", "CLI_NE"
            ),
            PostgreSQLAdapter
        )

    def test_fragmento_mysql(self):
        self.assertIsInstance(
            self.registry.obter_adapter_fragmento(
                "Cliente", "CLI_S"
            ),
            MySQLAdapter
        )

    def test_fragmento_mongodb(self):
        self.assertIsInstance(
            self.registry.obter_adapter_fragmento(
                "Avaliacao", "AVALIACAO"
            ),
            MongoDBAdapter
        )

    def test_sgbd_inexistente(self):
        with self.assertRaises(RegistryError):
            self.registry.obter_adapter("oracle")

    def test_adapter_invalido(self):
        with self.assertRaises(RegistryError):
            self.registry.registrar(
                "postgresql", object()
            )

    def test_registro_sgbd_invalido(self):
        with self.assertRaises(RegistryError):
            self.registry.registrar(
                "oracle", Mock(spec=DatabaseAdapter)
            )

    def test_rota_inconsistente(self):
        plano = self.router.planejar_leitura(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        rota = plano.rotas[0]
        rota.sgbd = "mysql"

        with self.assertRaises(RegistryError):
            self.registry.executar_rota(
                rota, Operation.FIND
            )

    def test_executar_operacoes(self):
        adapter = Mock(spec=DatabaseAdapter)

        self.registry.registrar(
            "mongodb", adapter
        )

        filtros = {"id_avaliacao": 101}
        dados = {"nota": 5}

        cenarios = [
            (
                Operation.FIND,
                self.router.planejar_leitura(
                    "Avaliacao", filtros=filtros
                ),
                (filtros,)
            ),
            (
                Operation.COUNT,
                self.router.planejar_leitura(
                    "Avaliacao",
                    filtros=filtros,
                    operacao=Operation.COUNT
                ),
                (filtros,)
            ),
            (
                Operation.INSERT,
                self.router.planejar_escrita(
                    "Avaliacao",
                    Operation.INSERT,
                    dados=dados
                ),
                (dados,)
            ),
            (
                Operation.UPDATE,
                self.router.planejar_escrita(
                    "Avaliacao",
                    Operation.UPDATE,
                    filtros=filtros,
                    dados=dados
                ),
                (filtros, dados)
            ),
            (
                Operation.DELETE,
                self.router.planejar_escrita(
                    "Avaliacao",
                    Operation.DELETE,
                    filtros=filtros
                ),
                (filtros,)
            )
        ]

        for operacao, plano, argumentos in cenarios:

            with self.subTest(operacao=operacao):

                metodo = getattr(
                    adapter, operacao.value
                )

                metodo.return_value = (
                    AdapterResult.success(total=1)
                )

                resultado = self.registry.executar_rota(
                    plano.rotas[0], operacao
                )

                self.assertTrue(resultado.sucesso)

                metodo.assert_called_once_with(
                    "AVALIACAO", *argumentos
                )

    def test_logs_acesso(self):
        adapter = Mock(spec=DatabaseAdapter)

        adapter.find.return_value = (
            AdapterResult.success(dados=[], total=0)
        )

        self.registry.registrar(
            "postgresql", adapter
        )

        plano = self.router.planejar_leitura(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        with self.assertLogs(
            "multistore.distribution",
            level="INFO"
        ) as logs:

            self.registry.executar_rota(
                plano.rotas[0],
                Operation.FIND
            )

        saida = "\n".join(logs.output)

        self.assertIn("CLI_NE", saida)
        self.assertIn("postgresql", saida)
        self.assertIn("status=iniciado", saida)
        self.assertIn("status=sucesso", saida)
        self.assertIn("duracao_ms=", saida)

    def test_log_excecao(self):
        adapter = Mock(spec=DatabaseAdapter)

        adapter.find.side_effect = RuntimeError(
            "Falha simulada"
        )

        self.registry.registrar(
            "postgresql", adapter
        )

        plano = self.router.planejar_leitura(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        with self.assertLogs(
            "multistore.distribution",
            level="INFO"
        ) as logs:

            with self.assertRaises(RuntimeError):
                self.registry.executar_rota(
                    plano.rotas[0],
                    Operation.FIND
                )

        self.assertIn(
            "status=excecao",
            "\n".join(logs.output)
        )


if __name__ == "__main__":
    unittest.main()
