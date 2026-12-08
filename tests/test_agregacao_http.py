import json
import os
import unittest

from decimal import Decimal
from urllib.request import urlopen
from collections import defaultdict

from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import FragmentRoute, Operation


@unittest.skipUnless(
    os.getenv("RUN_AGREGACAO_INTEGRATION") == "1",
    "Teste de integracao desabilitado"
)
class TestAgregacaoHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"

    def setUp(self):
        self.catalogo = Catalog()
        self.registry = AdapterRegistry(self.catalogo)

    def consultar(self, rota):

        with urlopen(
            self.BASE_URL + rota,
            timeout=60
        ) as resposta:

            self.assertEqual(resposta.status, 200)
            resultado = json.load(resposta)

        self.assertTrue(resultado["success"])

        return resultado["data"]

    def obter_pedidos(self):

        registros = []

        fragmentos = self.catalogo.listar_fragmentos(
            "Pedido"
        )

        for nome, config in fragmentos.items():

            rota = FragmentRoute(
                entidade="Pedido",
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

            registros.extend(resultado.dados or [])

        return registros

    def comparar(self, agrupamento, status=None):

        pedidos = self.obter_pedidos()

        if status is not None:
            pedidos = [
                p for p in pedidos
                if p["status"] == status
            ]

        esperado = defaultdict(
            lambda: [Decimal("0.00"), 0]
        )

        for pedido in pedidos:

            if agrupamento == "regiao":
                grupo = pedido["regiao"]

            elif agrupamento == "mes":
                grupo = pedido["data_pedido"].strftime(
                    "%Y-%m"
                )

            else:
                grupo = "total"

            esperado[grupo][0] += Decimal(
                str(pedido["valor_total"])
            )

            esperado[grupo][1] += 1

        if agrupamento == "total" and not pedidos:
            esperado["total"] = [Decimal("0.00"), 0]

        rota = "/agregacao/faturamento/" + agrupamento

        if status is not None:
            rota += "?status=" + status

        obtido = self.consultar(rota)

        grupos = {
            r["grupo"]: [
                Decimal(r["faturamento"]),
                r["quantidade_pedidos"]
            ]
            for r in obtido["grupos"]
        }

        total_esperado = sum(
            (
                Decimal(str(p["valor_total"]))
                for p in pedidos
            ),
            Decimal("0.00")
        )

        self.assertEqual(grupos, dict(esperado))

        self.assertEqual(
            Decimal(obtido["faturamento_total"]),
            total_esperado
        )

        self.assertEqual(
            obtido["quantidade_pedidos"],
            len(pedidos)
        )

        self.assertEqual(obtido["total_fragmentos"], 5)

        print(
            f"\n[OK] {agrupamento}: "
            f"{len(pedidos)} pedidos, "
            f"R$ {total_esperado}, "
            "zero divergencias"
        )

    def test_faturamento_total(self):
        self.comparar("total")

    def test_faturamento_regiao(self):
        self.comparar("regiao")

    def test_faturamento_mes(self):
        self.comparar("mes")

    def test_filtro_pago(self):
        self.comparar("total", "pago")

    def test_filtro_pendente(self):
        self.comparar("total", "pendente")

    def test_filtro_sem_resultados(self):
        self.comparar("total", "inexistente")


if __name__ == "__main__":
    unittest.main()
