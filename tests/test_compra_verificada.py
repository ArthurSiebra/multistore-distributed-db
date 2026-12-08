import unittest

from unittest.mock import Mock

from gateway.adapters.types import (
    AdapterResult,
    ErrorCode
)

from gateway.distribution.routing import FragmentRouter

from gateway.services.crud import CRUDGlobalError
from gateway.services.integrity import IntegrityService


class TestCompraVerificada(unittest.TestCase):

    def setUp(self):

        self.service = Mock()
        self.service.router = FragmentRouter()

        self.integrity = IntegrityService(self.service)

    def configurar_resultados(self, pedidos, itens):

        self.service._executar_leitura.side_effect = [
            [AdapterResult.success(dados=pedidos)],
            [AdapterResult.success(dados=itens)]
        ]

    def test_status_validos(self):

        for status in (
            "pago", "Confirmado", "Enviado",
            "Entregue", " PAGO "
        ):

            with self.subTest(status=status):

                self.configurar_resultados(
                    [{"id_pedido": 10, "status": status}],
                    [{"id_item": 20, "id_produto": 1}]
                )

                self.integrity.validar_compra_verificada(
                    1, 1
                )

    def test_status_invalidos(self):

        for status in (
            "Pendente", "Cancelado", "Desconhecido"
        ):

            with self.subTest(status=status):

                self.configurar_resultados(
                    [{"id_pedido": 10, "status": status}],
                    []
                )

                with self.assertRaises(CRUDGlobalError) as erro:

                    self.integrity.validar_compra_verificada(
                        1, 1
                    )

                self.assertEqual(
                    erro.exception.codigo,
                    ErrorCode.VALIDATION_ERROR
                )

    def test_cliente_sem_pedidos(self):

        self.configurar_resultados([], [])

        with self.assertRaises(CRUDGlobalError):

            self.integrity.validar_compra_verificada(
                1, 1
            )

        self.service._executar_leitura.assert_called_once()

    def test_produto_nao_comprado(self):

        self.configurar_resultados(
            [{"id_pedido": 10, "status": "pago"}],
            []
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            self.integrity.validar_compra_verificada(
                1, 2
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_filtro_por_cliente(self):

        self.configurar_resultados(
            [{"id_pedido": 10, "status": "pago"}],
            [{"id_item": 20}]
        )

        self.integrity.validar_compra_verificada(
            7, 3
        )

        chamadas = (
            self.service._executar_leitura.call_args_list
        )

        plano = chamadas[0].args[0]

        self.assertEqual(plano.entidade, "Pedido")
        self.assertEqual(len(plano.rotas), 5)

        for rota in plano.rotas:

            self.assertEqual(
                rota.filtros,
                {"id_cliente": 7}
            )

    def test_filtro_por_pedido_e_produto(self):

        self.configurar_resultados(
            [
                {"id_pedido": 10, "status": "pago"},
                {"id_pedido": 11, "status": "Cancelado"},
                {"id_pedido": 12, "status": "Entregue"}
            ],
            [{"id_item": 20}]
        )

        self.integrity.validar_compra_verificada(
            1, 5
        )

        chamadas = (
            self.service._executar_leitura.call_args_list
        )

        plano = chamadas[1].args[0]

        self.assertEqual(plano.entidade, "Item_Pedido")
        self.assertEqual(len(plano.rotas), 5)

        for rota in plano.rotas:

            self.assertEqual(
                rota.filtros,
                {
                    "id_pedido": {"in": [10, 12]},
                    "id_produto": 5
                }
            )

    def test_falha_consulta_pedidos(self):

        self.service._executar_leitura.side_effect = (
            CRUDGlobalError(
                ErrorCode.CONNECTION_ERROR,
                "Banco indisponivel"
            )
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            self.integrity.validar_compra_verificada(
                1, 1
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )

    def test_falha_consulta_itens(self):

        self.service._executar_leitura.side_effect = [
            [
                AdapterResult.success(
                    dados=[
                        {"id_pedido": 10, "status": "pago"}
                    ]
                )
            ],
            CRUDGlobalError(
                ErrorCode.CONNECTION_ERROR,
                "Banco indisponivel"
            )
        ]

        with self.assertRaises(CRUDGlobalError) as erro:

            self.integrity.validar_compra_verificada(
                1, 1
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.CONNECTION_ERROR
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
