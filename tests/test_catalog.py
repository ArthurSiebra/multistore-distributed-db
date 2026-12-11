import json
import tempfile
import unittest

from pathlib import Path

from gateway.distribution.catalog import (
    Catalog,
    CatalogError,
    CATALOG_PATH
)


class TestCatalog(unittest.TestCase):

    def setUp(self):
        self.catalogo = Catalog()

    def test_carregar_catalogo(self):
        self.assertIsInstance(self.catalogo, Catalog)

    def test_sgbds_cadastrados(self):
        self.assertEqual(
            set(self.catalogo.listar_sgbds()),
            {"postgresql", "mysql", "mongodb"}
        )

    def test_total_regioes(self):
        self.assertEqual(
            len(self.catalogo.listar_regioes()), 5
        )

    def test_entidades_cadastradas(self):
        self.assertEqual(
            set(self.catalogo.listar_entidades()),
            {
                "Cliente",
                "Pedido",
                "Item_Pedido",
                "Produto",
                "Avaliacao"
            }
        )

    def test_total_fragmentos(self):
        total = sum(
            len(self.catalogo.listar_fragmentos(entidade))
            for entidade in self.catalogo.listar_entidades()
        )

        self.assertEqual(total, 18)

    def test_fragmento_horizontal(self):
        fragmento = self.catalogo.obter_fragmento(
            "Cliente", "CLI_NE"
        )

        self.assertEqual(fragmento["sgbd"], "postgresql")
        self.assertEqual(
            fragmento["predicado"]["regiao"],
            "Nordeste"
        )

    def test_fragmento_derivado(self):
        fragmento = self.catalogo.obter_fragmento(
            "Item_Pedido", "ITEM_NE"
        )

        self.assertEqual(
            fragmento["fragmento_pai"], "PED_NE"
        )

    def test_fragmentacao_vertical(self):
        fragmentos = self.catalogo.listar_fragmentos(
            "Produto"
        )

        self.assertEqual(len(fragmentos), 2)

        for fragmento in fragmentos.values():
            self.assertIn(
                "id_produto", fragmento["atributos"]
            )

    def test_entidade_nao_fragmentada(self):
        fragmentos = self.catalogo.listar_fragmentos(
            "Avaliacao"
        )

        self.assertEqual(len(fragmentos), 1)
        self.assertEqual(
            fragmentos["AVALIACAO"]["sgbd"],
            "mongodb"
        )

    def test_entidade_inexistente(self):
        with self.assertRaises(CatalogError):
            self.catalogo.obter_entidade("Inexistente")

    def test_fragmento_inexistente(self):
        with self.assertRaises(CatalogError):
            self.catalogo.obter_fragmento(
                "Cliente", "CLI_X"
            )

    def test_sgbd_inexistente(self):
        with self.assertRaises(CatalogError):
            self.catalogo.obter_sgbd("oracle")

    def test_protecao_dados_catalogo(self):
        entidade = self.catalogo.obter_entidade(
            "Cliente"
        )

        entidade["chave_primaria"] = "alterada"

        self.assertEqual(
            self.catalogo.obter_chave_primaria("Cliente"),
            "id_cliente"
        )

    def validar_catalogo_invalido(self, alterar):
        dados = json.loads(
            CATALOG_PATH.read_text(encoding="utf-8")
        )

        alterar(dados)

        with tempfile.TemporaryDirectory() as pasta:
            caminho = Path(pasta) / "catalogo.json"

            caminho.write_text(
                json.dumps(dados),
                encoding="utf-8"
            )

            with self.assertRaises(CatalogError):
                Catalog(caminho)

    def test_rejeitar_sgbd_invalido(self):
        def alterar(dados):
            dados["entidades"]["Cliente"]["fragmentos"][
                "CLI_NE"
            ]["sgbd"] = "oracle"

        self.validar_catalogo_invalido(alterar)

    def test_rejeitar_horizontal_incompleta(self):
        def alterar(dados):
            del dados["entidades"]["Cliente"][
                "fragmentos"
            ]["CLI_S"]

        self.validar_catalogo_invalido(alterar)

    def test_rejeitar_fragmento_pai_invalido(self):
        def alterar(dados):
            dados["entidades"]["Item_Pedido"][
                "fragmentos"
            ]["ITEM_NE"]["fragmento_pai"] = "PED_X"

        self.validar_catalogo_invalido(alterar)

    def test_rejeitar_vertical_sem_chave(self):
        def alterar(dados):
            dados["entidades"]["Produto"]["fragmentos"][
                "PROD_COMERCIAL"
            ]["atributos"].remove("id_produto")

        self.validar_catalogo_invalido(alterar)

    def test_rejeitar_regiao_duplicada(self):
        def alterar(dados):
            dados["entidades"]["Cliente"]["fragmentos"][
                "CLI_N"
            ]["predicado"]["regiao"] = "Nordeste"

        self.validar_catalogo_invalido(alterar)


if __name__ == "__main__":
    unittest.main()
