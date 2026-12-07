import json
import os
import unittest

from urllib.request import urlopen
from urllib.error import HTTPError

from gateway.schemas.response import SuccessResponse
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import FragmentRoute, Operation


@unittest.skipUnless(
    os.getenv("RUN_RECONSTRUCAO_INTEGRATION") == "1",
    "Teste de integracao desabilitado"
)
class TestReconstrucaoHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"

    def setUp(self):
        self.catalogo = Catalog()
        self.registry = AdapterRegistry(self.catalogo)

    def consultar(self, entidade):

        url = (
            self.BASE_URL
            + "/reconstrucao/"
            + entidade
        )

        with urlopen(url, timeout=60) as resposta:
            self.assertEqual(resposta.status, 200)

            resultado = json.load(resposta)

        self.assertTrue(resultado["success"])

        return resultado["data"]

    def comparar_fragmentos(self, entidade, operacao):

        chave = self.catalogo.obter_chave_primaria(
            entidade
        )

        fragmentos = self.catalogo.listar_fragmentos(
            entidade
        )

        conjuntos = []

        for nome, config in fragmentos.items():

            rota = FragmentRoute(
                entidade=entidade,
                fragmento=nome,
                sgbd=config["sgbd"]
            )

            resultado = self.registry.executar_rota(
                rota,
                Operation.FIND
            )

            self.assertTrue(
                resultado.sucesso,
                str(resultado.erro)
            )

            registros = resultado.dados or []

            self.assertGreater(
                len(registros), 0,
                f"Fragmento vazio: {nome}"
            )

            conjuntos.append(registros)

        if operacao == "JOIN":

            esquerda, direita = conjuntos

            ids_esquerda = [r[chave] for r in esquerda]
            ids_direita = [r[chave] for r in direita]

            self.assertCountEqual(
                ids_esquerda, ids_direita
            )

            self.assertEqual(
                len(ids_esquerda),
                len(set(ids_esquerda))
            )

            esperado = [
                {**a, **b}
                for a in esquerda
                for b in direita
                if a[chave] == b[chave]
            ]

        else:

            esperado = [
                registro
                for conjunto in conjuntos
                for registro in conjunto
            ]

        esperado.sort(key=lambda r: r[chave])

        ids = [r[chave] for r in esperado]

        self.assertEqual(
            len(ids), len(set(ids))
        )

        esperado = SuccessResponse[dict](
            message="Teste",
            data={"registros": esperado}
        ).model_dump(mode="json")["data"]["registros"]

        obtido = self.consultar(entidade)

        self.assertEqual(
            obtido["operacao"], operacao
        )

        self.assertEqual(
            obtido["total"], len(esperado)
        )

        self.assertEqual(
            len(obtido["fragmentos"]),
            len(fragmentos)
        )

        self.assertEqual(
            obtido["registros"], esperado
        )

        print(
            f"\n[OK] {entidade}: "
            f"{len(fragmentos)} fragmentos, "
            f"{len(esperado)} registros, "
            "zero divergencias"
        )

    def test_cliente_union(self):
        self.comparar_fragmentos("Cliente", "UNION")

    def test_pedido_union(self):
        self.comparar_fragmentos("Pedido", "UNION")

    def test_item_pedido_union(self):
        self.comparar_fragmentos("Item_Pedido", "UNION")

    def test_produto_join(self):
        self.comparar_fragmentos("Produto", "JOIN")

    def test_avaliacao_mongodb(self):
        self.comparar_fragmentos("Avaliacao", "NONE")

    def test_entidade_invalida(self):

        with self.assertRaises(HTTPError) as erro:
            self.consultar("Inexistente")

        self.assertEqual(
            erro.exception.code, 422
        )


if __name__ == "__main__":
    unittest.main()
