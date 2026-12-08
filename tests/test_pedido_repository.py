import unittest

from gateway.repositories.pedido import PedidoRepository
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


class TestPedidoRepository(unittest.TestCase):

    def setUp(self):

        self.repository = PedidoRepository()

    def verificar_regiao(
        self, regiao, sgbd, sufixo
    ):

        resultado = (
            self.repository._resolver_fragmentos(
                regiao
            )
        )

        self.assertEqual(
            resultado,
            {
                "regiao": regiao,
                "sgbd": sgbd,
                "cliente": f"CLI_{sufixo}",
                "pedido": f"PED_{sufixo}",
                "item": f"ITEM_{sufixo}"
            }
        )

    def test_norte(self):

        self.verificar_regiao(
            "Norte", "postgresql", "N"
        )

    def test_nordeste(self):

        self.verificar_regiao(
            "Nordeste", "postgresql", "NE"
        )

    def test_centro_oeste(self):

        self.verificar_regiao(
            "Centro-Oeste", "postgresql", "CO"
        )

    def test_sudeste(self):

        self.verificar_regiao(
            "Sudeste", "mysql", "SE"
        )

    def test_sul(self):

        self.verificar_regiao(
            "Sul", "mysql", "S"
        )

    def test_regiao_invalida(self):

        with self.assertRaises(CRUDGlobalError) as erro:

            self.repository._resolver_fragmentos(
                "Exterior"
            )

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_tabela_postgresql(self):

        self.assertEqual(
            self.repository._tabela(
                "postgresql", "PED_NE"
            ),
            'public."ped_ne"'
        )

    def test_tabela_mysql(self):

        self.assertEqual(
            self.repository._tabela(
                "mysql", "PED_S"
            ),
            '`PED_S`'
        )


if __name__ == "__main__":
    unittest.main()
