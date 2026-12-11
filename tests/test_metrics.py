import unittest
from unittest.mock import MagicMock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY

from gateway.distribution.logging import registrar_acesso
from gateway.distribution.types import FragmentRoute
from gateway.main import app
from gateway.monitoring.metrics import (
    MetricsMiddleware,
    registrar_saga,
    registrar_saude
)


def amostra(nome, **rotulos):
    return REGISTRY.get_sample_value(nome, rotulos) or 0.0


class TestMetricasHTTP(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

        servico = MagicMock()
        servico.listar.return_value = []
        servico.buscar_por_id.return_value = {"id_cliente": 7}

        patcher = patch(
            "gateway.routers.clientes.GlobalCRUDService",
            return_value=servico
        )
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_requisicao_conta_por_rota_e_status(self):
        rotulos = {"metodo": "GET", "rota": "/clientes", "status": "200"}
        antes = amostra("multistore_http_requests_total", **rotulos)

        self.client.get("/clientes")

        self.assertEqual(
            amostra("multistore_http_requests_total", **rotulos),
            antes + 1
        )

    def test_rota_com_parametro_usa_template(self):
        rotulos = {
            "metodo": "GET",
            "rota": "/clientes/{identificador}",
            "status": "200"
        }
        antes = amostra("multistore_http_requests_total", **rotulos)

        self.client.get("/clientes/7")

        self.assertEqual(
            amostra("multistore_http_requests_total", **rotulos),
            antes + 1
        )

    def test_latencia_observada_no_histograma(self):
        rotulos = {"metodo": "GET", "rota": "/clientes"}
        antes = amostra(
            "multistore_http_request_duration_seconds_count", **rotulos
        )

        self.client.get("/clientes")

        self.assertEqual(
            amostra(
                "multistore_http_request_duration_seconds_count",
                **rotulos
            ),
            antes + 1
        )

    def test_rota_inexistente_nao_cria_serie_por_url(self):
        rotulos = {"metodo": "GET", "rota": "nao_mapeada", "status": "404"}
        antes = amostra("multistore_http_requests_total", **rotulos)

        self.client.get("/nao-existe-123")

        self.assertEqual(
            amostra("multistore_http_requests_total", **rotulos),
            antes + 1
        )
        self.assertEqual(
            amostra(
                "multistore_http_requests_total",
                metodo="GET", rota="/nao-existe-123", status="404"
            ),
            0.0
        )

    def test_metrics_exposto_fora_do_openapi(self):
        self.client.get("/clientes")

        resposta = self.client.get("/metrics")

        self.assertEqual(resposta.status_code, 200)
        self.assertIn("multistore_http_requests_total", resposta.text)
        self.assertNotIn(
            "/metrics", self.client.get("/openapi.json").json()["paths"]
        )


class TestMetricasExcecao(unittest.TestCase):

    def test_excecao_no_handler_conta_status_500(self):
        aplicacao = FastAPI()
        aplicacao.add_middleware(MetricsMiddleware)

        @aplicacao.get("/explode")
        def explode():
            raise RuntimeError("falha")

        client = TestClient(aplicacao, raise_server_exceptions=False)
        rotulos = {"metodo": "GET", "rota": "/explode", "status": "500"}
        antes = amostra("multistore_http_requests_total", **rotulos)

        client.get("/explode")

        self.assertEqual(
            amostra("multistore_http_requests_total", **rotulos),
            antes + 1
        )


class TestMetricasFragmentos(unittest.TestCase):

    def setUp(self):
        self.rota = FragmentRoute(
            entidade="Cliente",
            fragmento="CLI_S",
            sgbd="mysql",
            consulta_id="abc"
        )
        self.rotulos = {
            "entidade": "Cliente",
            "fragmento": "CLI_S",
            "sgbd": "mysql",
            "operacao": "find",
            "status": "sucesso"
        }

    def test_acesso_concluido_incrementa_e_observa_duracao(self):
        antes = amostra("multistore_fragment_access_total", **self.rotulos)
        soma_antes = amostra(
            "multistore_fragment_access_duration_seconds_sum",
            sgbd="mysql"
        )

        registrar_acesso(self.rota, "find", "sucesso", 12.5)

        self.assertEqual(
            amostra("multistore_fragment_access_total", **self.rotulos),
            antes + 1
        )
        self.assertAlmostEqual(
            amostra(
                "multistore_fragment_access_duration_seconds_sum",
                sgbd="mysql"
            ) - soma_antes,
            0.0125
        )

    def test_acesso_iniciado_nao_conta(self):
        rotulos = dict(self.rotulos, status="iniciado")

        registrar_acesso(self.rota, "find", "iniciado")

        self.assertEqual(
            amostra("multistore_fragment_access_total", **rotulos), 0.0
        )


class TestMetricasSaudeESaga(unittest.TestCase):

    def test_registrar_saude(self):
        registrar_saude(
            {"postgresql": "up", "mysql": "up", "mongodb": "down"}
        )

        self.assertEqual(amostra("multistore_sgbd_up", sgbd="mongodb"), 0)
        self.assertEqual(amostra("multistore_sgbd_up", sgbd="mysql"), 1)

    def test_health_atualiza_gauge(self):
        modulo = "gateway.routers.health"

        with patch(f"{modulo}.check_postgres", return_value=False), \
             patch(f"{modulo}.check_mysql", return_value=True), \
             patch(f"{modulo}.check_mongodb", return_value=True):
            TestClient(app).get("/health")

        self.assertEqual(
            amostra("multistore_sgbd_up", sgbd="postgresql"), 0
        )

    def test_estados_da_saga_iniciam_em_zero(self):
        for estado in (
            "CONCLUIDA", "REJEITADA", "COMPENSADA",
            "FALHA_COMPENSACAO", "RECUPERACAO_PENDENTE"
        ):
            self.assertIsNotNone(
                REGISTRY.get_sample_value(
                    "multistore_saga_total", {"estado": estado}
                ),
                estado
            )

    def test_registrar_saga(self):
        antes = amostra("multistore_saga_total", estado="CONCLUIDA")

        registrar_saga("CONCLUIDA")

        self.assertEqual(
            amostra("multistore_saga_total", estado="CONCLUIDA"),
            antes + 1
        )

    def test_compra_registra_estado_da_saga(self):
        servico = MagicMock()
        servico.executar_compra.return_value = {
            "id_saga": "1", "estado": "COMPENSADA", "erro": "x"
        }
        antes = amostra("multistore_saga_total", estado="COMPENSADA")

        with patch(
            "gateway.routers.compras.SagaService",
            return_value=servico
        ):
            TestClient(app).post(
                "/compras",
                json={
                    "id_cliente": 1,
                    "itens": [{"id_produto": 1, "quantidade": 1}]
                },
                headers={"Idempotency-Key": "k"}
            )

        self.assertEqual(
            amostra("multistore_saga_total", estado="COMPENSADA"),
            antes + 1
        )


if __name__ == "__main__":
    unittest.main()
