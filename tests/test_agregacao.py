import unittest
from decimal import Decimal
from unittest.mock import Mock

from gateway.adapters.types import AdapterResult, ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import Operation
from gateway.services.aggregation import AggregationService
from gateway.services.crud import CRUDGlobalError


class TestAgregacaoDistribuida(unittest.TestCase):

    def setUp(self):
        self.catalogo = Catalog()
        self.registry = Mock(spec=AdapterRegistry)

        self.service = AggregationService(
            catalogo=self.catalogo,
            registry=self.registry
        )

    def configurar_fragmentos(self, fragmentos):

        def executar(rota, operacao):
            self.assertEqual(operacao, Operation.AGGREGATE)

            registros = fragmentos.get(rota.fragmento, [])

            return AdapterResult.success(
                dados=registros,
                total=len(registros)
            )

        self.registry.executar_rota.side_effect = executar

    def registro(self, grupo, valor, quantidade):
        return {
            "grupo": grupo,
            "faturamento": Decimal(valor),
            "quantidade_pedidos": quantidade
        }

    def test_faturamento_por_regiao(self):

        self.configurar_fragmentos({
            "PED_N": [self.registro("Norte", "100.00", 2)],
            "PED_NE": [self.registro("Nordeste", "200.00", 2)],
            "PED_CO": [self.registro("Centro-Oeste", "300.00", 2)],
            "PED_SE": [self.registro("Sudeste", "400.00", 2)],
            "PED_S": [self.registro("Sul", "500.00", 2)]
        })

        resultado = self.service.agregar_pedidos("regiao")

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("1500.00")
        )

        self.assertEqual(resultado["quantidade_pedidos"], 10)
        self.assertEqual(resultado["total_fragmentos"], 5)
        self.assertEqual(len(resultado["grupos"]), 5)
        self.assertEqual(self.registry.executar_rota.call_count, 5)

    def test_consolidacao_mes_multiplos_bancos(self):

        self.configurar_fragmentos({
            "PED_N": [
                self.registro("2026-11", "100.00", 2)
            ],
            "PED_SE": [
                self.registro("2026-11", "200.00", 3)
            ],
            "PED_S": [
                self.registro("2026-12", "400.00", 4)
            ]
        })

        resultado = self.service.agregar_pedidos("mes")

        self.assertEqual(resultado["grupos"], [
            {
                "grupo": "2026-11",
                "faturamento": Decimal("300.00"),
                "quantidade_pedidos": 5
            },
            {
                "grupo": "2026-12",
                "faturamento": Decimal("400.00"),
                "quantidade_pedidos": 4
            }
        ])

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("700.00")
        )

    def test_faturamento_total(self):

        self.configurar_fragmentos({
            "PED_N": [{
                "faturamento": Decimal("150.00"),
                "quantidade_pedidos": 2
            }],
            "PED_SE": [{
                "faturamento": Decimal("350.00"),
                "quantidade_pedidos": 3
            }]
        })

        resultado = self.service.agregar_pedidos("total")

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("500.00")
        )

        self.assertEqual(resultado["quantidade_pedidos"], 5)
        self.assertEqual(len(resultado["grupos"]), 1)
        self.assertEqual(resultado["grupos"][0]["grupo"], "total")

    def test_precisao_decimal(self):

        self.configurar_fragmentos({
            "PED_N": [
                self.registro("2026-11", "0.10", 1)
            ],
            "PED_SE": [
                self.registro("2026-11", "0.20", 1)
            ]
        })

        resultado = self.service.agregar_pedidos("mes")

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("0.30")
        )

        self.assertIsInstance(
            resultado["faturamento_total"],
            Decimal
        )

    def test_fragmentos_vazios(self):

        self.configurar_fragmentos({})

        resultado = self.service.agregar_pedidos("regiao")

        self.assertEqual(
            resultado["faturamento_total"],
            Decimal("0.00")
        )

        self.assertEqual(resultado["quantidade_pedidos"], 0)
        self.assertEqual(resultado["grupos"], [])
        self.assertEqual(resultado["total_fragmentos"], 5)

    def test_encaminhamento_filtros(self):

        self.configurar_fragmentos({})

        filtros = {"status": "pago"}

        self.service.agregar_pedidos("regiao", filtros)

        self.assertEqual(
            self.registry.executar_rota.call_count,
            5
        )

        for chamada in self.registry.executar_rota.call_args_list:

            rota, operacao = chamada.args

            self.assertEqual(rota.filtros, filtros)
            self.assertEqual(rota.agrupamento, "regiao")
            self.assertEqual(rota.entidade, "Pedido")
            self.assertEqual(operacao, Operation.AGGREGATE)

    def test_agrupamento_invalido(self):

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.agregar_pedidos("invalido")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

        self.registry.executar_rota.assert_not_called()

    def test_falha_conexao(self):

        self.registry.executar_rota.return_value = (
            AdapterResult.failure(
                ErrorCode.CONNECTION_ERROR,
                "Banco indisponivel"
            )
        )

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.agregar_pedidos("total")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )

    def test_falha_parcial_nao_retorna_total_incompleto(self):

        self.registry.executar_rota.side_effect = [
            AdapterResult.success(
                dados=[{
                    "faturamento": Decimal("100.00"),
                    "quantidade_pedidos": 1
                }],
                total=1
            ),
            AdapterResult.failure(
                ErrorCode.CONNECTION_ERROR,
                "Segundo fragmento indisponivel"
            )
        ]

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.agregar_pedidos("total")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )

        self.assertEqual(
            self.registry.executar_rota.call_count,
            2
        )


if __name__ == "__main__":
    unittest.main()
