
import json
import unittest
import tempfile

from pathlib import Path
from io import BytesIO
from types import SimpleNamespace
from unittest.mock import patch
from urllib.error import HTTPError

from scripts.carregar_dados_gateway import (
    carregar_dataset,
    validar_dataset,
    enviar_registro,
    processar_entidade,
    salvar_relatorio,
    executar_carga,
    ENTIDADES,
    ENTIDADES_AVALIACAO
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
                    "id_cliente": 1,
                    "status": "Entregue"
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

        self.dados_avaliacoes = {
            **self.dados,
            "Avaliacao": [
                {
                    "id_avaliacao": 1,
                    "id_cliente": 1,
                    "id_produto": 1,
                    "nota": 5,
                    "comentario": "Ótimo produto",
                    "data_avaliacao": "2025-11-22T05:29:42"
                }
            ]
        }

    # Testes originais da carga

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

    # Novos testes da Issue 22: avaliações

    def test_validar_avaliacoes(self):
        self.assertTrue(
            validar_dataset(
                self.dados_avaliacoes,
                ENTIDADES_AVALIACAO
            )
        )

    def test_id_avaliacao_duplicado(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0]
                },
                {
                    **self.dados_avaliacoes["Avaliacao"][0]
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_id_avaliacao_invalido(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0],
                    "id_avaliacao": 0
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_sem_cliente(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0],
                    "id_cliente": 999
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_sem_produto(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0],
                    "id_produto": 999
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_com_cliente_booleano(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0],
                    "id_cliente": True
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_com_produto_booleano(self):
        dados = {
            **self.dados_avaliacoes,
            "Avaliacao": [
                {
                    **self.dados_avaliacoes["Avaliacao"][0],
                    "id_produto": True
                }
            ]
        }

        with self.assertRaises(ValueError):
            validar_dataset(
                dados,
                ENTIDADES_AVALIACAO
            )

    def test_carregar_dataset_apenas_avaliacoes(self):

        with tempfile.TemporaryDirectory() as pasta:

            caminho = Path(pasta) / "dataset.json"

            with caminho.open("w", encoding="utf-8") as arquivo:
                json.dump(self.dados_avaliacoes, arquivo)

            recuperado = carregar_dataset(
                caminho,
                ENTIDADES_AVALIACAO
            )

            self.assertEqual(
                recuperado["Avaliacao"],
                self.dados_avaliacoes["Avaliacao"]
            )

    @patch("scripts.carregar_dados_gateway.urlopen")
    def test_processar_avaliacoes_na_rota_correta(
        self,
        mock_urlopen
    ):

        resposta = unittest.mock.MagicMock()

        resposta.__enter__.return_value.read.return_value = (
            b'{"success": true}'
        )

        mock_urlopen.return_value = resposta

        entidade = ENTIDADES_AVALIACAO[0]

        resultado = processar_entidade(
            entidade,
            self.dados_avaliacoes["Avaliacao"],
            "http://localhost:8000",
            100,
            30
        )

        requisicao = mock_urlopen.call_args[0][0]

        self.assertEqual(
            requisicao.full_url,
            "http://localhost:8000/avaliacoes"
        )

        self.assertEqual(resultado["sucessos"], 1)
        self.assertEqual(resultado["falhas"], 0)

    @patch("scripts.carregar_dados_gateway.carregar_dataset")
    @patch("scripts.carregar_dados_gateway.validar_dataset")
    def test_modo_avaliacoes_seleciona_apenas_avaliacoes(
        self,
        mock_validar,
        mock_carregar
    ):

        mock_carregar.return_value = self.dados_avaliacoes

        args = SimpleNamespace(
            arquivo=Path("dataset.json"),
            validar=True,
            somente_avaliacoes=True,
            base_url="http://localhost:8000",
            lote=100,
            timeout=30,
            relatorio=None
        )

        executar_carga(args)

        mock_carregar.assert_called_once_with(
            args.arquivo,
            ENTIDADES_AVALIACAO
        )

        mock_validar.assert_called_once_with(
            self.dados_avaliacoes,
            ENTIDADES_AVALIACAO
        )

    @patch("scripts.carregar_dados_gateway.carregar_dataset")
    @patch("scripts.carregar_dados_gateway.validar_dataset")
    def test_modo_original_preserva_quatro_entidades(
        self,
        mock_validar,
        mock_carregar
    ):

        mock_carregar.return_value = self.dados

        args = SimpleNamespace(
            arquivo=Path("dataset.json"),
            validar=True,
            somente_avaliacoes=False,
            base_url="http://localhost:8000",
            lote=100,
            timeout=30,
            relatorio=None
        )

        executar_carga(args)

        mock_carregar.assert_called_once_with(
            args.arquivo,
            ENTIDADES
        )

        mock_validar.assert_called_once_with(
            self.dados,
            ENTIDADES
        )

        self.assertEqual(
            [entidade["nome"] for entidade in ENTIDADES],
            [
                "Cliente",
                "Produto",
                "Pedido",
                "Item_Pedido"
            ]
        )



    def test_compra_status_validos(self):

        for status in (
            "pago", "Confirmado", "Enviado",
            "Entregue", " PAGO "
        ):
            with self.subTest(status=status):

                self.dados["Pedido"][0]["status"] = status

                self.assertTrue(
                    validar_dataset(
                        self.dados_avaliacoes,
                        ENTIDADES_AVALIACAO
                    )
                )

    def test_compra_status_invalidos(self):

        for status in (
            "Pendente", "Cancelado",
            "Desconhecido", "", None
        ):
            with self.subTest(status=status):

                self.dados["Pedido"][0]["status"] = status

                with self.assertRaisesRegex(
                    ValueError, "compra verificada"
                ):
                    validar_dataset(
                        self.dados_avaliacoes,
                        ENTIDADES_AVALIACAO
                    )

    def test_compra_sem_status(self):

        self.dados["Pedido"][0].pop("status")

        with self.assertRaisesRegex(
            ValueError, "compra verificada"
        ):
            validar_dataset(
                self.dados_avaliacoes,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_produto_nao_comprado(self):

        self.dados["Produto"].append({
            "id_produto": 2
        })

        self.dados_avaliacoes["Avaliacao"][0][
            "id_produto"
        ] = 2

        with self.assertRaisesRegex(
            ValueError, "compra verificada"
        ):
            validar_dataset(
                self.dados_avaliacoes,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_compra_de_outro_cliente(self):

        self.dados["Cliente"].append({
            "id_cliente": 2
        })

        self.dados_avaliacoes["Avaliacao"][0][
            "id_cliente"
        ] = 2

        with self.assertRaisesRegex(
            ValueError, "compra verificada"
        ):
            validar_dataset(
                self.dados_avaliacoes,
                ENTIDADES_AVALIACAO
            )

    def test_avaliacao_sem_entidade_pedido(self):

        del self.dados_avaliacoes["Pedido"]

        with self.assertRaises(ValueError):
            validar_dataset(
                self.dados_avaliacoes,
                ENTIDADES_AVALIACAO
            )

if __name__ == "__main__":
    unittest.main(verbosity=2)
