
import json
import unittest
import tempfile

from pathlib import Path
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.carregar_dados_gateway import (
    carregar_dataset,
    validar_dataset,
    enviar_registro,
    processar_entidade,
    salvar_relatorio
)


class TestCarregadorGateway(unittest.TestCase):

    def setUp(self):
        self.dados = {
            "Cliente": [
                {
                    "id_cliente": 1,
                    "nome": "Cliente Teste"
                }
            ],
            "Produto": [
                {
                    "id_produto": 1,
                    "nome": "Produto Teste"
                }
            ],
            "Pedido": [
                {
                    "id_pedido": 1,
                    "id_cliente": 1
                }
            ],
            "Item_Pedido": [
                {
                    "id_item": 1,
                    "id_pedido": 1,
                    "id_produto": 1
                }
            ]
        }

    def test_validar_dataset(self):
        self.assertTrue(
            validar_dataset(self.dados)
        )

    def test_ids_duplicados(self):
        dados = {
            **self.dados,
            "Cliente": [
                {"id_cliente": 1},
                {"id_cliente": 1}
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_id_invalido(self):
        dados = {
            **self.dados,
            "Cliente": [
                {"id_cliente": 0}
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_pedido_sem_cliente(self):
        dados = {
            **self.dados,
            "Pedido": [
                {
                    "id_pedido": 1,
                    "id_cliente": 999
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_item_sem_pedido(self):
        dados = {
            **self.dados,
            "Item_Pedido": [
                {
                    "id_item": 1,
                    "id_pedido": 999,
                    "id_produto": 1
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_item_sem_produto(self):
        dados = {
            **self.dados,
            "Item_Pedido": [
                {
                    "id_item": 1,
                    "id_pedido": 1,
                    "id_produto": 999
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_entidade_ausente(self):
        dados = {
            "Cliente": self.dados["Cliente"]
        }

        with self.assertRaises(ValueError):
            validar_dataset(dados)

    def test_carregar_dataset(self):

        with tempfile.TemporaryDirectory() as pasta:

            caminho = Path(pasta) / "dataset.json"

            with caminho.open("w", encoding="utf-8") as arquivo:
                json.dump(self.dados, arquivo)

            recuperado = carregar_dataset(caminho)

            self.assertEqual(
                recuperado,
                self.dados
            )

    def test_arquivo_inexistente(self):

        with self.assertRaises(FileNotFoundError):
            carregar_dataset(
                "arquivo_que_nao_existe.json"
            )

    @patch("scripts.carregar_dados_gateway.urlopen")
    def test_enviar_registro_sucesso(self, mock_urlopen):

        resposta = unittest.mock.MagicMock()

        resposta.__enter__.return_value.status = 201
        resposta.__enter__.return_value.read.return_value = (
            b'{"success": true, "data": {"id_cliente": 1}}'
        )

        mock_urlopen.return_value = resposta

        sucesso, erro = enviar_registro(
            "http://localhost:8000",
            "/clientes",
            {"id_cliente": 1},
            30
        )

        self.assertTrue(sucesso)
        self.assertIsNone(erro)
        mock_urlopen.assert_called_once()

    @patch("scripts.carregar_dados_gateway.urlopen")
    def test_enviar_registro_http_error(self, mock_urlopen):

        mock_urlopen.side_effect = HTTPError(
            url="http://localhost:8000/clientes",
            code=409,
            msg="Conflict",
            hdrs=None,
            fp=BytesIO(b'{"detail": "ID duplicado"}')
        )

        sucesso, erro = enviar_registro(
            "http://localhost:8000",
            "/clientes",
            {"id_cliente": 1},
            30
        )

        self.assertFalse(sucesso)
        self.assertEqual(erro["status"], 409)

    @patch("scripts.carregar_dados_gateway.urlopen")
    def test_processar_entidade(self, mock_urlopen):

        resposta = unittest.mock.MagicMock()

        resposta.__enter__.return_value.read.return_value = (
            b'{"success": true}'
        )

        mock_urlopen.return_value = resposta

        entidade = {
            "nome": "Cliente",
            "rota": "/clientes",
            "chave": "id_cliente"
        }

        registros = [
            {"id_cliente": 1},
            {"id_cliente": 2},
            {"id_cliente": 3}
        ]

        resultado = processar_entidade(
            entidade,
            registros,
            "http://localhost:8000",
            2,
            30
        )

        self.assertEqual(resultado["total"], 3)
        self.assertEqual(resultado["sucessos"], 3)
        self.assertEqual(resultado["falhas"], 0)
        self.assertEqual(mock_urlopen.call_count, 3)

    def test_salvar_relatorio(self):

        relatorio = {
            "issue": 21,
            "total_sucessos": 10,
            "total_falhas": 0
        }

        with tempfile.TemporaryDirectory() as pasta:

            caminho = Path(pasta) / "relatorio.json"

            salvar_relatorio(relatorio, caminho)

            with caminho.open(encoding="utf-8") as arquivo:
                recuperado = json.load(arquivo)

            self.assertEqual(
                recuperado,
                relatorio
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
