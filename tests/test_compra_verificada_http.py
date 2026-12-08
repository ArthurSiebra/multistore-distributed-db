import os
import json
import unittest

from urllib.request import Request, urlopen
from urllib.error import HTTPError


@unittest.skipUnless(
    os.getenv("RUN_COMPRA_INTEGRATION") == "1",
    "Teste de integracao desabilitado"
)
class TestCompraVerificadaHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"

    REGIOES = [
        ("Norte", "PA", "Belem", "Pago"),
        ("Nordeste", "CE", "Fortaleza", "Confirmado"),
        ("Centro-Oeste", "GO", "Goiania", "Entregue"),
        ("Sudeste", "SP", "Sao Paulo", "Enviado"),
        ("Sul", "PR", "Curitiba", "Pago")
    ]

    def requisicao(
        self, metodo, rota, esperado, dados=None
    ):

        corpo = (
            json.dumps(dados).encode()
            if dados is not None else None
        )

        req = Request(
            self.BASE_URL + rota,
            data=corpo,
            headers={
                "Content-Type": "application/json"
            },
            method=metodo
        )

        try:

            with urlopen(req, timeout=30) as resposta:
                codigo = resposta.status
                resultado = json.load(resposta)

        except HTTPError as erro:

            codigo = erro.code
            resultado = json.load(erro)

        self.assertEqual(
            codigo,
            esperado,
            f"{metodo} {rota}: {resultado}"
        )

        self.assertEqual(
            resultado["success"],
            esperado < 400
        )

        print(f"[OK] {metodo} {rota} -> {codigo}")

        return resultado

    def cadastrar(self, rota, identificador, dados):

        self.requisicao(
            "GET", f"{rota}/{identificador}", 404
        )

        resposta = self.requisicao(
            "POST", rota, 201, dados
        )

        self.addCleanup(
            self.remover,
            rota,
            identificador
        )

        return resposta

    def remover(self, rota, identificador):

        self.requisicao(
            "DELETE",
            f"{rota}/{identificador}",
            200
        )

        self.requisicao(
            "GET",
            f"{rota}/{identificador}",
            404
        )

    def _validar_regiao(self, indice):

        regiao, estado, cidade, status = (
            self.REGIOES[indice]
        )

        identificador = 925000 + indice * 100

        print(f"\n=== REGIAO: {regiao} ===")

        self.cadastrar(
            "/clientes",
            identificador,
            {
                "id_cliente": identificador,
                "nome": "Cliente Compra Verificada",
                "email": f"compra{identificador}@example.com",
                "cidade": cidade,
                "estado": estado,
                "regiao": regiao
            }
        )

        for produto in (
            identificador,
            identificador + 1
        ):

            self.cadastrar(
                "/produtos",
                produto,
                {
                    "id_produto": produto,
                    "nome": f"Produto Teste {produto}",
                    "categoria": "Informatica",
                    "preco": "100.00",
                    "estoque": 10
                }
            )

        avaliacao = {
            "id_avaliacao": identificador,
            "id_cliente": identificador,
            "id_produto": identificador,
            "nota": 5,
            "comentario": "Compra verificada",
            "data_avaliacao": "2026-12-08T12:00:00"
        }

        self.requisicao(
            "GET",
            f"/avaliacoes/{identificador}",
            404
        )

        # Cliente sem pedidos.
        self.requisicao(
            "POST", "/avaliacoes", 422, avaliacao
        )

        print("[OK] Cliente sem pedidos bloqueado")

        self.cadastrar(
            "/pedidos",
            identificador,
            {
                "id_pedido": identificador,
                "id_cliente": identificador,
                "data_pedido": "2026-12-07T12:00:00",
                "valor_total": "100.00",
                "status": "Pendente",
                "regiao": regiao
            }
        )

        self.cadastrar(
            "/itens-pedido",
            identificador,
            {
                "id_item": identificador,
                "id_pedido": identificador,
                "id_produto": identificador,
                "quantidade": 1,
                "preco_unitario": "100.00"
            }
        )

        # Pedido pendente.
        self.requisicao(
            "POST", "/avaliacoes", 422, avaliacao
        )

        print("[OK] Pedido pendente bloqueado")

        # Pedido cancelado.
        self.requisicao(
            "PUT",
            f"/pedidos/{identificador}",
            200,
            {"status": "Cancelado"}
        )

        self.requisicao(
            "POST", "/avaliacoes", 422, avaliacao
        )

        print("[OK] Pedido cancelado bloqueado")

        # Alterar para um status valido.
        self.requisicao(
            "PUT",
            f"/pedidos/{identificador}",
            200,
            {"status": status}
        )

        # Produto existente, mas nao comprado.
        avaliacao_invalida = {
            **avaliacao,
            "id_produto": identificador + 1
        }

        self.requisicao(
            "POST",
            "/avaliacoes",
            422,
            avaliacao_invalida
        )

        print("[OK] Produto nao comprado bloqueado")

        # Confirmar que nenhuma avaliacao invalida
        # foi persistida no MongoDB.
        self.requisicao(
            "GET",
            f"/avaliacoes/{identificador}",
            404
        )

        # Compra valida.
        self.cadastrar(
            "/avaliacoes",
            identificador,
            avaliacao
        )

        resposta = self.requisicao(
            "GET",
            f"/avaliacoes/{identificador}",
            200
        )

        self.assertEqual(
            resposta["data"]["id_cliente"],
            identificador
        )

        self.assertEqual(
            resposta["data"]["id_produto"],
            identificador
        )

        print(f"[OK] Compra verificada: {regiao}")

    def test_norte(self):
        self._validar_regiao(0)

    def test_nordeste(self):
        self._validar_regiao(1)

    def test_centro_oeste(self):
        self._validar_regiao(2)

    def test_sudeste(self):
        self._validar_regiao(3)

    def test_sul(self):
        self._validar_regiao(4)


if __name__ == "__main__":
    unittest.main(verbosity=2)
