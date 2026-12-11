import unittest
from unittest.mock import Mock

from gateway.adapters.types import AdapterResult, ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.services.crud import (
    GlobalCRUDService,
    CRUDGlobalError
)


class TestReconstrucaoGlobal(unittest.TestCase):

    def setUp(self):
        self.catalogo = Catalog()
        self.registry = Mock(spec=AdapterRegistry)

        self.service = GlobalCRUDService(
            catalogo=self.catalogo,
            registry=self.registry
        )

    def configurar_fragmentos(self, fragmentos):

        def executar(rota, operacao):
            registros = fragmentos.get(
                rota.fragmento, []
            )

            return AdapterResult.success(
                dados=registros,
                total=len(registros)
            )

        self.registry.executar_rota.side_effect = executar

    def test_union_horizontal_cliente(self):

        self.configurar_fragmentos({
            "CLI_N": [{"id_cliente": 5, "regiao": "Norte"}],
            "CLI_NE": [{"id_cliente": 3, "regiao": "Nordeste"}],
            "CLI_CO": [{"id_cliente": 1, "regiao": "Centro-Oeste"}],
            "CLI_SE": [{"id_cliente": 4, "regiao": "Sudeste"}],
            "CLI_S": [{"id_cliente": 2, "regiao": "Sul"}]
        })

        registros = self.service.listar("Cliente")

        self.assertEqual(
            [r["id_cliente"] for r in registros],
            [1, 2, 3, 4, 5]
        )

        self.assertEqual(
            self.registry.executar_rota.call_count,
            5
        )

    def test_union_horizontal_pedido(self):

        self.configurar_fragmentos({
            "PED_N": [{"id_pedido": 1}],
            "PED_SE": [{"id_pedido": 2}],
            "PED_S": [{"id_pedido": 3}]
        })

        registros = self.service.listar("Pedido")

        self.assertEqual(len(registros), 3)

        self.assertEqual(
            [r["id_pedido"] for r in registros],
            [1, 2, 3]
        )

    def test_union_horizontal_derivada(self):

        self.configurar_fragmentos({
            "ITEM_N": [{"id_item": 1, "id_pedido": 10}],
            "ITEM_SE": [{"id_item": 2, "id_pedido": 20}]
        })

        registros = self.service.listar("Item_Pedido")

        self.assertEqual(registros, [
            {"id_item": 1, "id_pedido": 10},
            {"id_item": 2, "id_pedido": 20}
        ])

    def test_join_vertical_por_id(self):

        self.configurar_fragmentos({
            "PROD_COMERCIAL": [
                {"id_produto": 1, "nome": "Mouse"},
                {"id_produto": 2, "nome": "Teclado"}
            ],
            "PROD_OPERACIONAL": [
                {"id_produto": 2, "estoque": 20},
                {"id_produto": 1, "estoque": 10}
            ]
        })

        registros = self.service.listar("Produto")

        self.assertEqual(registros, [
            {
                "id_produto": 1,
                "nome": "Mouse",
                "estoque": 10
            },
            {
                "id_produto": 2,
                "nome": "Teclado",
                "estoque": 20
            }
        ])

        self.assertEqual(
            self.registry.executar_rota.call_count,
            2
        )

    def test_union_identificador_duplicado(self):

        self.configurar_fragmentos({
            "CLI_N": [{"id_cliente": 1}],
            "CLI_SE": [{"id_cliente": 1}]
        })

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.listar("Cliente")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.DUPLICATE_KEY
        )

    def test_join_identificador_duplicado(self):

        self.configurar_fragmentos({
            "PROD_COMERCIAL": [
                {"id_produto": 1},
                {"id_produto": 1}
            ],
            "PROD_OPERACIONAL": [
                {"id_produto": 1}
            ]
        })

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.listar("Produto")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.DUPLICATE_KEY
        )

    def test_join_fragmentos_inconsistentes(self):

        self.configurar_fragmentos({
            "PROD_COMERCIAL": [
                {"id_produto": 1}
            ],
            "PROD_OPERACIONAL": [
                {"id_produto": 2}
            ]
        })

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.listar("Produto")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.PARTIAL_FAILURE
        )

    def test_join_fragmento_ausente(self):

        self.configurar_fragmentos({
            "PROD_COMERCIAL": [
                {"id_produto": 1}
            ],
            "PROD_OPERACIONAL": []
        })

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.listar("Produto")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.PARTIAL_FAILURE
        )

    def test_union_vazio(self):

        self.configurar_fragmentos({})

        self.assertEqual(
            self.service.listar("Cliente"),
            []
        )

    def test_join_vazio(self):

        self.configurar_fragmentos({})

        self.assertEqual(
            self.service.listar("Produto"),
            []
        )

    def test_avaliacao_nao_fragmentada(self):

        documentos = [
            {"id_avaliacao": 1, "nota": 5},
            {"id_avaliacao": 2, "nota": 4}
        ]

        self.configurar_fragmentos({
            "AVALIACAO": documentos
        })

        self.assertEqual(
            self.service.listar("Avaliacao"),
            documentos
        )

        self.assertEqual(
            self.registry.executar_rota.call_count,
            1
        )

    def test_falha_conexao(self):

        self.registry.executar_rota.return_value = (
            AdapterResult.failure(
                ErrorCode.CONNECTION_ERROR,
                "Banco indisponivel"
            )
        )

        with self.assertRaises(CRUDGlobalError) as erro:
            self.service.listar("Cliente")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )


if __name__ == "__main__":
    unittest.main()
