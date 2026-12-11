import sys
import unittest
from unittest.mock import patch

from scripts import experimento_desempenho as exp
from scripts import simular_falha as falha


class TestPercentil(unittest.TestCase):

    def test_p95_por_posto_mais_proximo(self):
        valores = list(range(1, 31))  # 1..30

        self.assertEqual(exp.percentil(valores, 95), 29)
        self.assertEqual(exp.percentil(valores, 50), 15)
        self.assertEqual(exp.percentil(valores, 100), 30)

    def test_p95_com_vinte_amostras(self):
        self.assertEqual(exp.percentil(list(range(1, 21)), 95), 19)


class TestComparacao(unittest.TestCase):

    def resultado(self, nome, mediana, fragmentos):
        return {
            "cenario": nome,
            "mediana_ms": mediana,
            "fragmentos_por_requisicao": fragmentos
        }

    def test_reducao_e_aceleracao(self):
        resultados = [
            self.resultado("clientes_regional", 25.0, 1),
            self.resultado("clientes_global", 100.0, 5),
            self.resultado("pedidos_regional", 50.0, 1),
            self.resultado("pedidos_global", 50.0, 5),
            self.resultado("faturamento_regional", 10.0, 1),
            self.resultado("faturamento_global", 40.0, 5),
        ]

        comparacoes = exp.comparar(resultados)

        self.assertEqual(comparacoes[0]["reducao_mediana_pct"], 75.0)
        self.assertEqual(comparacoes[0]["aceleracao"], 4.0)
        self.assertEqual(comparacoes[1]["reducao_mediana_pct"], 0.0)
        self.assertEqual(comparacoes[2]["fragmentos_global"], 5)


class TestBaseVazia(unittest.TestCase):

    def test_aborta_sem_dados_carregados(self):
        with patch.object(sys, "argv", ["experimento"]), \
             patch.object(exp, "total_registros",
                          return_value={"Cliente": 3, "Pedido": 0}), \
             patch.object(exp, "medir") as medir:

            with self.assertRaises(SystemExit) as contexto:
                exp.main()

        self.assertEqual(contexto.exception.code, 1)
        medir.assert_not_called()


class TestSimularFalha(unittest.TestCase):

    def test_religa_conteiner_quando_medicao_falha(self):
        comandos = []

        with patch.object(falha, "docker",
                          side_effect=lambda *a: comandos.append(a)), \
             patch.object(falha, "matriz",
                          side_effect=[{}, KeyboardInterrupt()]):

            with self.assertRaises(KeyboardInterrupt):
                falha.simular("http://x", "mysql", {})

        self.assertEqual(
            comandos,
            [("stop", "multistore-mysql"), ("start", "multistore-mysql")]
        )

    def test_endpoints_cobrem_os_tres_sgbds(self):
        dependencias = set().union(*falha.ENDPOINTS.values())

        self.assertEqual(dependencias, set(falha.CONTEINERES))

    def test_cada_sgbd_tem_endpoint_independente(self):
        for sgbd in falha.CONTEINERES:
            with self.subTest(sgbd=sgbd):
                self.assertTrue(any(
                    sgbd not in deps for deps in falha.ENDPOINTS.values()
                ))


if __name__ == "__main__":
    unittest.main()
