import json
import os
import unittest

from urllib.request import urlopen


@unittest.skipUnless(
    os.getenv("RUN_STATS_INTEGRATION") == "1",
    "Teste de integracao desabilitado"
)
class TestStatsHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"

    def test_consultar_estatisticas(self):

        with urlopen(
            f"{self.BASE_URL}/stats",
            timeout=60
        ) as resposta:
            codigo = resposta.status
            resultado = json.load(resposta)

        self.assertEqual(codigo, 200)
        self.assertTrue(resultado["success"])
        self.assertIn("data", resultado)

        dados = resultado["data"]

        self.assertIn("resumo", dados)
        self.assertIn("bancos", dados)
        self.assertIn("entidades", dados)

        self.assertEqual(
            dados["resumo"]["total_fragmentos"],
            18
        )

        self.assertEqual(
            set(dados["entidades"].keys()),
            {
                "Cliente",
                "Pedido",
                "Item_Pedido",
                "Produto",
                "Avaliacao"
            }
        )

        print("\n[OK] GET /stats -> 200")
        print(
            "Fragmentos consultados:",
            dados["resumo"]["total_fragmentos"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)