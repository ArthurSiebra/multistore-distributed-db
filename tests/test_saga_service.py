import unittest

from decimal import Decimal
from unittest.mock import Mock

from gateway.services.saga import SagaService
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


class TestSagaService(unittest.TestCase):

    def setUp(self):

        self.service = SagaService()

        self.service.crud = Mock()

        self.service.identificadores = Mock()

        self.service.identificadores.gerar.side_effect = [
            1000000000100,
            1000000000200,
            1000000000201
        ]

        self.cliente = {
            "id_cliente": 1,
            "regiao": "Nordeste"
        }

        self.produtos = {
            10: {
                "id_produto": 10,
                "preco": Decimal("100.00"),
                "estoque": 10
            },
            20: {
                "id_produto": 20,
                "preco": Decimal("250.00"),
                "estoque": 10
            }
        }

        def buscar(entidade, identificador):

            if entidade == "Cliente":

                if identificador != 1:

                    raise CRUDGlobalError(
                        ErrorCode.RECORD_NOT_FOUND,
                        "Cliente inexistente."
                    )

                return self.cliente

            if identificador not in self.produtos:

                raise CRUDGlobalError(
                    ErrorCode.RECORD_NOT_FOUND,
                    "Produto inexistente."
                )

            return self.produtos[identificador]

        self.service.crud.buscar_por_id.side_effect = buscar

        self.solicitacao = {
            "id_cliente": 1,
            "itens": [
                {
                    "id_produto": 10,
                    "quantidade": 2
                },
                {
                    "id_produto": 20,
                    "quantidade": 1
                }
            ]
        }

    def test_preparar_plano(self):

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            plano["pedido"]["valor_total"],
            "450.00"
        )

        self.assertEqual(
            len(plano["itens"]), 2
        )

    def test_regiao_do_cliente(self):

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            plano["pedido"]["regiao"],
            "Nordeste"
        )

    def test_preco_do_banco(self):

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            plano["itens"][0]["preco_unitario"],
            "100.00"
        )

    def test_identificadores(self):

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            plano["pedido"]["id_pedido"],
            1000000000100
        )

        self.assertEqual(
            plano["itens"][0]["id_item"],
            1000000000200
        )

        self.assertEqual(
            plano["itens"][1]["id_item"],
            1000000000201
        )

    def test_status_inicial(self):

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            plano["pedido"]["status"],
            "Confirmado"
        )

    def test_cliente_inexistente(self):

        self.solicitacao["id_cliente"] = 999

        with self.assertRaises(CRUDGlobalError) as ctx:

            self.service._preparar_plano(
                self.solicitacao
            )

        self.assertEqual(
            ctx.exception.codigo,
            ErrorCode.RECORD_NOT_FOUND
        )

        self.service.identificadores.gerar.assert_not_called()

    def test_produto_inexistente(self):

        self.solicitacao["itens"][0]["id_produto"] = 999

        with self.assertRaises(CRUDGlobalError) as ctx:

            self.service._preparar_plano(
                self.solicitacao
            )

        self.assertEqual(
            ctx.exception.codigo,
            ErrorCode.RECORD_NOT_FOUND
        )

        self.service.identificadores.gerar.assert_not_called()

    def test_consolidar_produtos(self):

        self.solicitacao["itens"].append({
            "id_produto": 10,
            "quantidade": 3
        })

        plano = self.service._preparar_plano(
            self.solicitacao
        )

        self.assertEqual(
            len(plano["itens"]), 2
        )

        self.assertEqual(
            plano["itens"][0]["quantidade"], 5
        )

        self.assertEqual(
            plano["pedido"]["valor_total"],
            "750.00"
        )

    def test_valor_total_excedido(self):

        self.produtos[10]["preco"] = Decimal(
            "9999999999.99"
        )

        with self.assertRaises(CRUDGlobalError) as ctx:

            self.service._preparar_plano(
                self.solicitacao
            )

        self.assertEqual(
            ctx.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_rejeitar_preco_informado(self):

        self.solicitacao["itens"][0]["preco"] = "1.00"

        with self.assertRaises(CRUDGlobalError) as ctx:

            self.service._preparar_plano(
                self.solicitacao
            )

        self.assertEqual(
            ctx.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )


if __name__ == "__main__":

    unittest.main()
