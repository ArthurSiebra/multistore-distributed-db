import unittest
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from gateway.main import app
from gateway.routers import health


MODULO = "gateway.routers.health"


class TestHealth(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def consultar(self, postgres=True, mysql=True, mongodb=True):
        with patch(f"{MODULO}.check_postgres", return_value=postgres), \
             patch(f"{MODULO}.check_mysql", return_value=mysql), \
             patch(f"{MODULO}.check_mongodb", return_value=mongodb):
            return self.client.get("/health")

    def test_todos_os_bancos_disponiveis(self):
        resposta = self.consultar()

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(
            resposta.json()["data"],
            {"postgresql": "up", "mysql": "up", "mongodb": "up"}
        )
        self.assertEqual(
            resposta.json()["message"], "Gateway operacional"
        )

    def test_mysql_indisponivel_retorna_503(self):
        resposta = self.consultar(mysql=False)

        self.assertEqual(resposta.status_code, 503)
        corpo = resposta.json()
        self.assertFalse(corpo["success"])
        self.assertEqual(corpo["details"]["mysql"], "down")
        self.assertEqual(corpo["details"]["postgresql"], "up")

    def test_todos_indisponiveis(self):
        resposta = self.consultar(False, False, False)

        self.assertEqual(resposta.status_code, 503)
        self.assertEqual(
            set(resposta.json()["details"].values()), {"down"}
        )


class TestChecksIndividuais(unittest.TestCase):

    def conexao_sql(self, valor):
        cursor = MagicMock()
        cursor.fetchone.return_value = (valor,)
        conexao = MagicMock()
        conexao.cursor.return_value.__enter__.return_value = cursor
        return conexao

    def test_check_postgres_ok(self):
        conexao = self.conexao_sql(1)

        with patch(f"{MODULO}.psycopg2.connect", return_value=conexao):
            self.assertTrue(health.check_postgres())

        conexao.close.assert_called_once()

    def test_check_postgres_falha_de_conexao(self):
        with patch(
            f"{MODULO}.psycopg2.connect",
            side_effect=Exception("recusada")
        ):
            self.assertFalse(health.check_postgres())

    def test_check_mysql_ok(self):
        conexao = self.conexao_sql(1)

        with patch(
            f"{MODULO}.mysql.connector.connect",
            return_value=conexao
        ):
            self.assertTrue(health.check_mysql())

    def test_check_mysql_falha_de_conexao(self):
        with patch(
            f"{MODULO}.mysql.connector.connect",
            side_effect=Exception("recusada")
        ):
            self.assertFalse(health.check_mysql())

    def test_check_mongodb_ok(self):
        cliente = MagicMock()
        cliente.__enter__.return_value = cliente
        cliente.__getitem__.return_value.command.return_value = {"ok": 1}

        with patch(f"{MODULO}.MongoClient", return_value=cliente):
            self.assertTrue(health.check_mongodb())

    def test_check_mongodb_falha(self):
        with patch(
            f"{MODULO}.MongoClient",
            side_effect=Exception("timeout")
        ):
            self.assertFalse(health.check_mongodb())


if __name__ == "__main__":
    unittest.main()
