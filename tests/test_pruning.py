import unittest

from unittest.mock import Mock

from gateway.adapters.types import AdapterResult
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import Operation
from gateway.services.crud import (
    GlobalCRUDService,
    CRUDGlobalError
)
from gateway.services.aggregation import AggregationService


class TestPruning(unittest.TestCase):

    def setUp(self):

        self.catalogo = Catalog()

        self.registry = Mock(spec=AdapterRegistry)

        self.registry.executar_rota.return_value = (
            AdapterResult.success([], total=0)
        )

        self.crud = GlobalCRUDService(
            catalogo=self.catalogo,
            registry=self.registry
        )

        self.aggregation = AggregationService(
            catalogo=self.catalogo,
            registry=self.registry
        )

    def _fragmentos_acessados(self):

        return [
            chamada.args[0].fragmento
            for chamada in
            self.registry.executar_rota.call_args_list
        ]

    def test_clientes_nordeste(self):

        self.crud.listar(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        self.assertEqual(
            self._fragmentos_acessados(),
            ["CLI_NE"]
        )

    def test_clientes_todas_as_regioes(self):

        regioes = {
            "Norte": "CLI_N",
            "Nordeste": "CLI_NE",
            "Centro-Oeste": "CLI_CO",
            "Sudeste": "CLI_SE",
            "Sul": "CLI_S"
        }

        for regiao, fragmento in regioes.items():

            with self.subTest(regiao=regiao):

                self.registry.reset_mock()

                self.crud.listar(
                    "Cliente",
                    filtros={"regiao": regiao}
                )

                self.assertEqual(
                    self._fragmentos_acessados(),
                    [fragmento]
                )

    def test_pedidos_sul(self):

        self.crud.listar(
            "Pedido",
            filtros={"regiao": "Sul"}
        )

        self.assertEqual(
            self._fragmentos_acessados(),
            ["PED_S"]
        )

    def test_pedidos_regiao_e_status(self):

        self.crud.listar(
            "Pedido",
            filtros={
                "regiao": "Sudeste",
                "status": "Pago"
            }
        )

        self.assertEqual(
            self._fragmentos_acessados(),
            ["PED_SE"]
        )

        rota = (
            self.registry.executar_rota.call_args.args[0]
        )

        self.assertEqual(
            rota.filtros["status"],
            "Pago"
        )

    def test_clientes_sem_filtro(self):

        self.crud.listar("Cliente")

        self.assertCountEqual(
            self._fragmentos_acessados(),
            [
                "CLI_N",
                "CLI_NE",
                "CLI_CO",
                "CLI_SE",
                "CLI_S"
            ]
        )

    def test_pedidos_apenas_status(self):

        self.crud.listar(
            "Pedido",
            filtros={"status": "Pago"}
        )

        self.assertCountEqual(
            self._fragmentos_acessados(),
            [
                "PED_N",
                "PED_NE",
                "PED_CO",
                "PED_SE",
                "PED_S"
            ]
        )

    def test_multiplas_regioes(self):

        self.crud.listar(
            "Cliente",
            filtros={
                "regiao": {
                    "in": ["Norte", "Sul"]
                }
            }
        )

        self.assertCountEqual(
            self._fragmentos_acessados(),
            ["CLI_N", "CLI_S"]
        )

    def test_regiao_invalida_sem_acesso(self):

        with self.assertRaises(CRUDGlobalError):

            self.crud.listar(
                "Cliente",
                filtros={"regiao": "Inexistente"}
            )

        self.registry.executar_rota.assert_not_called()

    def test_agregacao_regional(self):

        resultado = self.aggregation.agregar_pedidos(
            agrupamento="total",
            filtros={"regiao": "Sul"}
        )

        self.assertEqual(
            self._fragmentos_acessados(),
            ["PED_S"]
        )

        self.assertEqual(
            resultado["total_fragmentos"],
            1
        )

        self.assertEqual(
            self.registry.executar_rota.call_args.args[1],
            Operation.AGGREGATE
        )

    def test_agregacao_global(self):

        resultado = self.aggregation.agregar_pedidos(
            agrupamento="total"
        )

        self.assertEqual(
            resultado["total_fragmentos"],
            5
        )

        self.assertCountEqual(
            self._fragmentos_acessados(),
            [
                "PED_N",
                "PED_NE",
                "PED_CO",
                "PED_SE",
                "PED_S"
            ]
        )

    def test_agregacao_regiao_invalida(self):

        with self.assertRaises(CRUDGlobalError):

            self.aggregation.agregar_pedidos(
                agrupamento="total",
                filtros={"regiao": "Inexistente"}
            )

        self.registry.executar_rota.assert_not_called()

    def test_logs_fragmentos_descartados(self):

        with self.assertLogs(
            "multistore.distribution",
            level="INFO"
        ) as logs:

            self.crud.listar(
                "Cliente",
                filtros={"regiao": "Nordeste"}
            )

        texto = "\n".join(logs.output)

        self.assertIn(
            "fragmentos_selecionados=['CLI_NE']",
            texto
        )

        self.assertIn(
            "total_descartados=4",
            texto
        )

        self.assertIn(
            "reducao_planejada_pct=80.0",
            texto
        )

        self.assertIn(
            "consulta_id=",
            texto
        )

    def test_identificadores_distintos(self):

        self.crud.listar(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        primeira = (
            self.registry.executar_rota.call_args.args[0]
        )

        self.crud.listar(
            "Cliente",
            filtros={"regiao": "Nordeste"}
        )

        segunda = (
            self.registry.executar_rota.call_args.args[0]
        )

        self.assertIsNotNone(primeira.consulta_id)
        self.assertIsNotNone(segunda.consulta_id)

        self.assertNotEqual(
            primeira.consulta_id,
            segunda.consulta_id
        )


if __name__ == "__main__":
    unittest.main()
