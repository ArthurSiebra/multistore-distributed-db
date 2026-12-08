import unittest

from pydantic import ValidationError

from gateway.schemas.compra import (
    CompraCreate,
    MAX_INTEGER
)


class TestCompraSchema(unittest.TestCase):

    def test_compra_valida(self):

        compra = CompraCreate(
            id_cliente=101,
            itens=[
                {
                    "id_produto": 501,
                    "quantidade": 2
                }
            ]
        )

        self.assertEqual(compra.id_cliente, 101)
        self.assertEqual(len(compra.itens), 1)
        self.assertEqual(compra.itens[0].quantidade, 2)

    def test_compra_multiplos_produtos(self):

        compra = CompraCreate(
            id_cliente=101,
            itens=[
                {"id_produto": 501, "quantidade": 2},
                {"id_produto": 502, "quantidade": 3}
            ]
        )

        self.assertEqual(len(compra.itens), 2)

    def test_consolidar_produtos_repetidos(self):

        compra = CompraCreate(
            id_cliente=101,
            itens=[
                {"id_produto": 501, "quantidade": 2},
                {"id_produto": 501, "quantidade": 3}
            ]
        )

        self.assertEqual(len(compra.itens), 1)
        self.assertEqual(compra.itens[0].quantidade, 5)

    def test_ordenar_produtos(self):

        compra = CompraCreate(
            id_cliente=101,
            itens=[
                {"id_produto": 503, "quantidade": 1},
                {"id_produto": 501, "quantidade": 1},
                {"id_produto": 502, "quantidade": 1}
            ]
        )

        self.assertEqual(
            [item.id_produto for item in compra.itens],
            [501, 502, 503]
        )

    def test_cliente_invalido(self):

        for identificador in [0, -1, "101", True]:

            with self.subTest(identificador=identificador):

                with self.assertRaises(ValidationError):

                    CompraCreate(
                        id_cliente=identificador,
                        itens=[
                            {
                                "id_produto": 501,
                                "quantidade": 1
                            }
                        ]
                    )

    def test_produto_invalido(self):

        for identificador in [0, -1, "501", True]:

            with self.subTest(identificador=identificador):

                with self.assertRaises(ValidationError):

                    CompraCreate(
                        id_cliente=101,
                        itens=[
                            {
                                "id_produto": identificador,
                                "quantidade": 1
                            }
                        ]
                    )

    def test_quantidade_invalida(self):

        for quantidade in [0, -1, 1.5, "2", True]:

            with self.subTest(quantidade=quantidade):

                with self.assertRaises(ValidationError):

                    CompraCreate(
                        id_cliente=101,
                        itens=[
                            {
                                "id_produto": 501,
                                "quantidade": quantidade
                            }
                        ]
                    )

    def test_compra_sem_itens(self):

        with self.assertRaises(ValidationError):

            CompraCreate(
                id_cliente=101,
                itens=[]
            )

    def test_exceder_limite_itens(self):

        with self.assertRaises(ValidationError):

            CompraCreate(
                id_cliente=101,
                itens=[
                    {
                        "id_produto": i,
                        "quantidade": 1
                    }
                    for i in range(1, 102)
                ]
            )

    def test_overflow_quantidade_consolidada(self):

        with self.assertRaises(ValidationError):

            CompraCreate(
                id_cliente=101,
                itens=[
                    {
                        "id_produto": 501,
                        "quantidade": MAX_INTEGER
                    },
                    {
                        "id_produto": 501,
                        "quantidade": 1
                    }
                ]
            )

    def test_rejeitar_preco_informado(self):

        with self.assertRaises(ValidationError):

            CompraCreate(
                id_cliente=101,
                itens=[
                    {
                        "id_produto": 501,
                        "quantidade": 1,
                        "preco_unitario": 0.01
                    }
                ]
            )

    def test_rejeitar_campos_controlados_gateway(self):

        campos = {
            "valor_total": 0.01,
            "status": "Entregue",
            "regiao": "Nordeste",
            "id_pedido": 123
        }

        for campo, valor in campos.items():

            with self.subTest(campo=campo):

                with self.assertRaises(ValidationError):

                    CompraCreate(
                        id_cliente=101,
                        itens=[
                            {
                                "id_produto": 501,
                                "quantidade": 1
                            }
                        ],
                        **{campo: valor}
                    )


if __name__ == "__main__":
    unittest.main()
