import unittest

from gateway.distribution.routing import (
    FragmentRouter,
    RoutingError
)

from gateway.distribution.types import (
    Operation,
    Reconstruction
)


class TestRouting(unittest.TestCase):

    def setUp(self):
        self.router = FragmentRouter()

    def fragmentos(self, plano):
        return [rota.fragmento for rota in plano.rotas]

    # HORIZONTAL PRIMARIA

    def test_cliente_nordeste(self):
        plano = self.router.planejar_leitura(
            "Cliente", filtros={"regiao": "Nordeste"}
        )
        self.assertEqual(self.fragmentos(plano), ["CLI_NE"])
        self.assertEqual(plano.sgbds, ["postgresql"])

    def test_cliente_sul(self):
        plano = self.router.planejar_leitura(
            "Cliente", filtros={"regiao": "Sul"}
        )
        self.assertEqual(self.fragmentos(plano), ["CLI_S"])
        self.assertEqual(plano.sgbds, ["mysql"])

    def test_cliente_todas_regioes(self):
        plano = self.router.planejar_leitura("Cliente")
        self.assertEqual(plano.total_fragmentos, 5)
        self.assertEqual(plano.reconstrucao, Reconstruction.UNION)

    def test_cliente_multiplas_regioes(self):
        plano = self.router.planejar_leitura(
            "Cliente",
            filtros={"regiao": {"in": ["Nordeste", "Sul"]}}
        )
        self.assertEqual(
            set(self.fragmentos(plano)), {"CLI_NE", "CLI_S"}
        )

    def test_regiao_invalida(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_leitura(
                "Cliente", filtros={"regiao": "Europa"}
            )

    def test_pedido_sudeste(self):
        plano = self.router.planejar_leitura(
            "Pedido", filtros={"regiao": "Sudeste"}
        )
        self.assertEqual(self.fragmentos(plano), ["PED_SE"])

    def test_count_horizontal(self):
        plano = self.router.planejar_leitura(
            "Cliente", operacao=Operation.COUNT
        )
        self.assertEqual(plano.total_fragmentos, 5)
        self.assertEqual(plano.reconstrucao, Reconstruction.NONE)

    # HORIZONTAL DERIVADA

    def test_item_fragmento_pai(self):
        plano = self.router.planejar_leitura(
            "Item_Pedido",
            filtros={"id_pedido": 101},
            fragmento_pai="PED_NE"
        )
        self.assertEqual(self.fragmentos(plano), ["ITEM_NE"])
        self.assertEqual(plano.rotas[0].filtros, {"id_pedido": 101})

    def test_item_sem_fragmento_pai(self):
        plano = self.router.planejar_leitura("Item_Pedido")
        self.assertEqual(plano.total_fragmentos, 5)
        self.assertEqual(plano.reconstrucao, Reconstruction.UNION)

    def test_item_pai_invalido(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_leitura(
                "Item_Pedido", fragmento_pai="PED_X"
            )

    def test_item_filtro_regiao_invalido(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_leitura(
                "Item_Pedido", filtros={"regiao": "Nordeste"}
            )

    # ESCRITA HORIZONTAL

    def test_insert_cliente(self):
        plano = self.router.planejar_escrita(
            "Cliente", Operation.INSERT,
            dados={"id_cliente": 101, "regiao": "Nordeste"}
        )
        self.assertEqual(self.fragmentos(plano), ["CLI_NE"])

    def test_update_cliente(self):
        plano = self.router.planejar_escrita(
            "Cliente", Operation.UPDATE,
            dados={"nome": "Pedro"},
            filtros={"id_cliente": 101, "regiao": "Sul"}
        )
        self.assertEqual(self.fragmentos(plano), ["CLI_S"])

    def test_delete_cliente(self):
        plano = self.router.planejar_escrita(
            "Cliente", Operation.DELETE,
            filtros={"id_cliente": 101, "regiao": "Norte"}
        )
        self.assertEqual(self.fragmentos(plano), ["CLI_N"])

    def test_insert_sem_regiao(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Cliente", Operation.INSERT,
                dados={"id_cliente": 101}
            )

    def test_delete_sem_localizacao(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Cliente", Operation.DELETE,
                filtros={"id_cliente": 101}
            )

    def test_alteracao_regiao_bloqueada(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Cliente", Operation.UPDATE,
                dados={"regiao": "Sul"},
                filtros={"regiao": "Nordeste"}
            )

    def test_insert_item(self):
        plano = self.router.planejar_escrita(
            "Item_Pedido", Operation.INSERT,
            dados={"id_item": 1, "id_pedido": 101},
            fragmento_pai="PED_SE"
        )
        self.assertEqual(self.fragmentos(plano), ["ITEM_SE"])

    def test_insert_item_sem_pai(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Item_Pedido", Operation.INSERT,
                dados={"id_pedido": 101}
            )

    # LEITURA VERTICAL

    def test_produto_comercial(self):
        plano = self.router.planejar_leitura(
            "Produto", atributos=["nome", "preco"]
        )
        self.assertEqual(self.fragmentos(plano), ["PROD_COMERCIAL"])

    def test_produto_operacional(self):
        plano = self.router.planejar_leitura(
            "Produto", atributos=["descricao", "estoque"]
        )
        self.assertEqual(self.fragmentos(plano), ["PROD_OPERACIONAL"])

    def test_produto_completo(self):
        plano = self.router.planejar_leitura("Produto")
        self.assertEqual(plano.total_fragmentos, 2)
        self.assertEqual(plano.reconstrucao, Reconstruction.JOIN)
        self.assertEqual(plano.chave_reconstrucao, "id_produto")

    def test_produto_filtro_outro_fragmento(self):
        plano = self.router.planejar_leitura(
            "Produto", atributos=["nome"],
            filtros={"estoque": {"gt": 10}}
        )
        self.assertEqual(plano.total_fragmentos, 2)
        self.assertEqual(plano.reconstrucao, Reconstruction.JOIN)
        self.assertIsNone(plano.rotas[0].filtros)
        self.assertEqual(
            plano.rotas[1].filtros, {"estoque": {"gt": 10}}
        )

    def test_produto_atributo_invalido(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_leitura(
                "Produto", atributos=["cor"]
            )

    def test_count_vertical(self):
        plano = self.router.planejar_leitura(
            "Produto", operacao=Operation.COUNT
        )
        self.assertEqual(plano.total_fragmentos, 1)

    def test_count_vertical_filtros_distribuidos(self):
        plano = self.router.planejar_leitura(
            "Produto", operacao=Operation.COUNT,
            filtros={"preco": {"gt": 100}, "estoque": {"gt": 10}}
        )
        self.assertEqual(plano.total_fragmentos, 2)
        self.assertEqual(plano.reconstrucao, Reconstruction.JOIN)

    # ESCRITA VERTICAL

    def test_insert_produto(self):
        plano = self.router.planejar_escrita(
            "Produto", Operation.INSERT,
            dados={
                "id_produto": 101,
                "nome": "Notebook",
                "categoria": "Eletronicos",
                "preco": 3500,
                "descricao": "16 GB RAM",
                "estoque": 20
            }
        )
        self.assertEqual(plano.total_fragmentos, 2)
        self.assertEqual(
            plano.rotas[0].dados,
            {
                "id_produto": 101,
                "nome": "Notebook",
                "categoria": "Eletronicos",
                "preco": 3500
            }
        )
        self.assertEqual(
            plano.rotas[1].dados,
            {
                "id_produto": 101,
                "descricao": "16 GB RAM",
                "estoque": 20
            }
        )

    def test_update_preco(self):
        plano = self.router.planejar_escrita(
            "Produto", Operation.UPDATE,
            dados={"preco": 3200},
            filtros={"id_produto": 101}
        )
        self.assertEqual(self.fragmentos(plano), ["PROD_COMERCIAL"])

    def test_update_estoque(self):
        plano = self.router.planejar_escrita(
            "Produto", Operation.UPDATE,
            dados={"estoque": 15},
            filtros={"id_produto": 101}
        )
        self.assertEqual(self.fragmentos(plano), ["PROD_OPERACIONAL"])

    def test_update_vertical_distribuido(self):
        plano = self.router.planejar_escrita(
            "Produto", Operation.UPDATE,
            dados={"preco": 3200, "estoque": 15},
            filtros={"id_produto": 101}
        )
        self.assertEqual(plano.total_fragmentos, 2)

    def test_delete_produto(self):
        plano = self.router.planejar_escrita(
            "Produto", Operation.DELETE,
            filtros={"id_produto": 101}
        )
        self.assertEqual(plano.total_fragmentos, 2)

    def test_insert_produto_incompleto(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Produto", Operation.INSERT,
                dados={"id_produto": 101}
            )

    def test_alteracao_chave_primaria(self):
        with self.assertRaises(RoutingError):
            self.router.planejar_escrita(
                "Produto", Operation.UPDATE,
                dados={"id_produto": 102},
                filtros={"id_produto": 101}
            )

    # NAO FRAGMENTADA

    def test_leitura_avaliacao(self):
        plano = self.router.planejar_leitura("Avaliacao")
        self.assertEqual(self.fragmentos(plano), ["AVALIACAO"])
        self.assertEqual(plano.sgbds, ["mongodb"])

    def test_insert_avaliacao(self):
        plano = self.router.planejar_escrita(
            "Avaliacao", Operation.INSERT,
            dados={"id_avaliacao": 101, "nota": 5}
        )
        self.assertEqual(self.fragmentos(plano), ["AVALIACAO"])

    def test_update_avaliacao(self):
        plano = self.router.planejar_escrita(
            "Avaliacao", Operation.UPDATE,
            dados={"nota": 4},
            filtros={"id_avaliacao": 101}
        )
        self.assertEqual(self.fragmentos(plano), ["AVALIACAO"])

    def test_delete_avaliacao(self):
        plano = self.router.planejar_escrita(
            "Avaliacao", Operation.DELETE,
            filtros={"id_avaliacao": 101}
        )
        self.assertEqual(self.fragmentos(plano), ["AVALIACAO"])


if __name__ == "__main__":
    unittest.main()
