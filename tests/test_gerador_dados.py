import json
import unittest
import tempfile

from pathlib import Path
from decimal import Decimal
from collections import Counter, defaultdict
from datetime import datetime

from scripts.gerar_dados import gerar_dados, exportar_dados

from gateway.schemas.cliente import ClienteCreate
from gateway.schemas.produto import ProdutoCreate
from gateway.schemas.pedido import PedidoCreate
from gateway.schemas.item_pedido import ItemPedidoCreate
from gateway.schemas.avaliacao import AvaliacaoCreate


class TestGeradorDados(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.dados = gerar_dados(seed=42)

    def test_quantidades(self):

        esperado = {
            "Cliente": 2000,
            "Produto": 1000,
            "Pedido": 3000,
            "Item_Pedido": 5000,
            "Avaliacao": 1000
        }

        for entidade, quantidade in esperado.items():
            self.assertEqual(
                len(self.dados[entidade]), quantidade
            )

    def test_total_registros(self):

        total = sum(
            len(registros)
            for registros in self.dados.values()
        )

        self.assertEqual(total, 12000)

    def test_mesma_seed(self):

        self.assertEqual(
            self.dados,
            gerar_dados(seed=42)
        )

    def test_seeds_diferentes(self):

        self.assertNotEqual(
            self.dados,
            gerar_dados(seed=43)
        )

    def test_ids_unicos(self):

        chaves = {
            "Cliente": "id_cliente",
            "Produto": "id_produto",
            "Pedido": "id_pedido",
            "Item_Pedido": "id_item",
            "Avaliacao": "id_avaliacao"
        }

        for entidade, chave in chaves.items():

            ids = [
                registro[chave]
                for registro in self.dados[entidade]
            ]

            self.assertEqual(len(ids), len(set(ids)))
            self.assertTrue(all(i > 0 for i in ids))

    def test_emails_unicos(self):

        emails = [
            cliente["email"]
            for cliente in self.dados["Cliente"]
        ]

        self.assertEqual(
            len(emails), len(set(emails))
        )

    def test_distribuicao_regional(self):

        pesos = {
            "Norte": 0.09,
            "Nordeste": 0.27,
            "Centro-Oeste": 0.08,
            "Sudeste": 0.42,
            "Sul": 0.14
        }

        for entidade in ["Cliente", "Pedido"]:

            registros = self.dados[entidade]

            distribuicao = Counter(
                r["regiao"] for r in registros
            )

            self.assertEqual(
                set(distribuicao), set(pesos)
            )

            for regiao, peso in pesos.items():

                proporcao = (
                    distribuicao[regiao] / len(registros)
                )

                self.assertLessEqual(
                    abs(proporcao - peso), 0.05
                )

    def test_integridade_pedidos(self):

        clientes = {
            c["id_cliente"]: c
            for c in self.dados["Cliente"]
        }

        for pedido in self.dados["Pedido"]:

            self.assertIn(
                pedido["id_cliente"], clientes
            )

            cliente = clientes[pedido["id_cliente"]]

            self.assertEqual(
                pedido["regiao"], cliente["regiao"]
            )

    def test_integridade_itens(self):

        pedidos = {
            p["id_pedido"]
            for p in self.dados["Pedido"]
        }

        produtos = {
            p["id_produto"]: p
            for p in self.dados["Produto"]
        }

        for item in self.dados["Item_Pedido"]:

            self.assertIn(item["id_pedido"], pedidos)
            self.assertIn(item["id_produto"], produtos)
            self.assertGreater(item["quantidade"], 0)

            produto = produtos[item["id_produto"]]

            self.assertEqual(
                Decimal(item["preco_unitario"]),
                Decimal(produto["preco"])
            )

    def test_integridade_avaliacoes(self):

        pedidos = {
            p["id_pedido"]: p
            for p in self.dados["Pedido"]
        }

        compras = {
            (
                pedidos[i["id_pedido"]]["id_cliente"],
                i["id_produto"]
            )
            for i in self.dados["Item_Pedido"]
        }

        for avaliacao in self.dados["Avaliacao"]:

            self.assertIn(
                (
                    avaliacao["id_cliente"],
                    avaliacao["id_produto"]
                ),
                compras
            )

            self.assertIn(
                avaliacao["nota"], range(1, 6)
            )

    def test_totais_pedidos(self):

        totais = defaultdict(Decimal)

        for item in self.dados["Item_Pedido"]:

            totais[item["id_pedido"]] += (
                Decimal(item["preco_unitario"])
                * item["quantidade"]
            )

        for pedido in self.dados["Pedido"]:

            self.assertIn(
                pedido["id_pedido"], totais
            )

            self.assertEqual(
                Decimal(pedido["valor_total"]),
                totais[pedido["id_pedido"]]
            )

    def test_datas_avaliacoes(self):

        pedidos = {
            p["id_pedido"]: p
            for p in self.dados["Pedido"]
        }

        compras = defaultdict(list)

        for item in self.dados["Item_Pedido"]:

            pedido = pedidos[item["id_pedido"]]

            chave = (
                pedido["id_cliente"],
                item["id_produto"]
            )

            compras[chave].append(
                datetime.fromisoformat(
                    pedido["data_pedido"]
                )
            )

        for avaliacao in self.dados["Avaliacao"]:

            chave = (
                avaliacao["id_cliente"],
                avaliacao["id_produto"]
            )

            data = datetime.fromisoformat(
                avaliacao["data_avaliacao"]
            )

            self.assertTrue(
                any(data > d for d in compras[chave])
            )

    def test_compatibilidade_schemas(self):

        schemas = {
            "Cliente": ClienteCreate,
            "Produto": ProdutoCreate,
            "Pedido": PedidoCreate,
            "Item_Pedido": ItemPedidoCreate,
            "Avaliacao": AvaliacaoCreate
        }

        for entidade, schema in schemas.items():

            for registro in self.dados[entidade]:
                schema.model_validate(registro)

    def test_exportacao_json(self):

        with tempfile.TemporaryDirectory() as pasta:

            destino = Path(pasta) / "dataset.json"

            exportar_dados(self.dados, destino)

            with destino.open(encoding="utf-8") as arquivo:
                recuperado = json.load(arquivo)

            self.assertEqual(self.dados, recuperado)

    def test_quantidades_personalizadas(self):

        dados = gerar_dados(
            seed=10,
            clientes=10,
            produtos=5,
            pedidos=20,
            itens=30,
            avaliacoes=15
        )

        self.assertEqual(
            [len(r) for r in dados.values()],
            [10, 5, 20, 30, 15]
        )

    def test_parametros_invalidos(self):

        casos = [
            {"clientes": 0},
            {"produtos": 0},
            {"pedidos": 0},
            {"itens": 10},
            {"avaliacoes": -1}
        ]

        for parametros in casos:

            with self.subTest(parametros=parametros):

                with self.assertRaises(ValueError):
                    gerar_dados(**parametros)


if __name__ == "__main__":
    unittest.main(verbosity=2)
