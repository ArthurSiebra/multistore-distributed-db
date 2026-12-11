import unittest

from unittest.mock import MagicMock

from gateway.adapters.types import ErrorCode
from gateway.services.crud import (
    CRUDGlobalError,
    GlobalCRUDService
)
from gateway.services.identificadores import (
    IdentificadorService,
    ID_MINIMO_SAGA
)


class TestIdentificadores(unittest.TestCase):

    def setUp(self):

        self.registry = MagicMock()

        self.adapter = (
            self.registry.obter_adapter.return_value
        )

        self.cursor = (
            self.adapter._cursor.return_value
            .__enter__.return_value
        )

        self.service = IdentificadorService(
            registry=self.registry
        )

    def test_gerar_id_pedido(self):

        self.cursor.fetchone.return_value = {
            "identificador": ID_MINIMO_SAGA
        }

        identificador = self.service.gerar("Pedido")

        self.assertEqual(
            identificador,
            ID_MINIMO_SAGA
        )

        self.cursor.execute.assert_called_once_with(
            "SELECT nextval(%s::regclass) AS identificador",
            ("saga_pedido_id_seq",)
        )

    def test_gerar_id_item(self):

        self.cursor.fetchone.return_value = {
            "identificador": ID_MINIMO_SAGA
        }

        identificador = self.service.gerar(
            "Item_Pedido"
        )

        self.assertEqual(
            identificador,
            ID_MINIMO_SAGA
        )

        self.cursor.execute.assert_called_once_with(
            "SELECT nextval(%s::regclass) AS identificador",
            ("saga_item_id_seq",)
        )

    def test_entidade_invalida(self):

        with self.assertRaises(CRUDGlobalError) as erro:

            self.service.gerar("Cliente")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

        self.registry.obter_adapter.assert_not_called()

    def test_falha_banco(self):

        self.cursor.execute.side_effect = RuntimeError(
            "Banco indisponivel"
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            self.service.gerar("Pedido")

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.DATABASE_ERROR
        )

    def test_crud_bloquear_id_pedido_comercial(self):

        crud = GlobalCRUDService(
            registry=self.registry
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            crud.criar(
                "Pedido",
                {
                    "id_pedido": ID_MINIMO_SAGA,
                    "id_cliente": 1,
                    "data_pedido": "2026-12-08T12:00:00",
                    "valor_total": "100.00",
                    "status": "Pendente",
                    "regiao": "Nordeste"
                }
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

        self.registry.executar_rota.assert_not_called()

    def test_crud_bloquear_id_item_comercial(self):

        crud = GlobalCRUDService(
            registry=self.registry
        )

        with self.assertRaises(CRUDGlobalError) as erro:

            crud.criar(
                "Item_Pedido",
                {
                    "id_item": ID_MINIMO_SAGA,
                    "id_pedido": 1,
                    "id_produto": 1,
                    "quantidade": 2,
                    "preco_unitario": "50.00"
                }
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

        self.registry.executar_rota.assert_not_called()


if __name__ == "__main__":
    unittest.main()
