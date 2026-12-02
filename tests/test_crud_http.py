import os
import json
import unittest

from urllib.request import Request, urlopen
from urllib.error import HTTPError


@unittest.skipUnless(
    os.getenv("RUN_CRUD_INTEGRATION") == "1",
    "Teste de integracao HTTP desabilitado"
)
class TestCRUDGlobalHTTP(unittest.TestCase):

    BASE_URL = "http://127.0.0.1:8000"
    ID = 900002

    def requisicao(self, metodo, rota, status, dados=None):

        corpo = (
            json.dumps(dados).encode()
            if dados is not None else None
        )

        req = Request(
            self.BASE_URL + rota,
            data=corpo,
            headers={"Content-Type": "application/json"},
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
            codigo, status,
            f"{metodo} {rota}: {resultado}"
        )

        self.assertEqual(
            resultado["success"], status < 400
        )

        print(f"[OK] {metodo} {rota} -> {codigo}")

        return resultado

    def test_crud_global(self):

        identificador = self.ID

        entidades = [
            (
                "/clientes", "id_cliente",
                {
                    "id_cliente": identificador,
                    "nome": "Cliente Integracao",
                    "email": "integracao900002@multistore.com",
                    "telefone": "11999999999",
                    "cidade": "Sao Paulo",
                    "estado": "SP",
                    "regiao": "Sudeste"
                },
                {"nome": "Cliente Atualizado"}
            ),
            (
                "/produtos", "id_produto",
                {
                    "id_produto": identificador,
                    "nome": "Notebook",
                    "categoria": "Eletronicos",
                    "preco": "3500.00",
                    "descricao": "16 GB RAM",
                    "estoque": 20
                },
                {"nome": "Notebook Atualizado", "estoque": 15}
            ),
            (
                "/pedidos", "id_pedido",
                {
                    "id_pedido": identificador,
                    "id_cliente": identificador,
                    "data_pedido": "2026-12-02T12:00:00",
                    "valor_total": "3500.00",
                    "status": "Pendente",
                    "regiao": "Sudeste"
                },
                {"status": "Confirmado"}
            ),
            (
                "/itens-pedido", "id_item",
                {
                    "id_item": identificador,
                    "id_pedido": identificador,
                    "id_produto": identificador,
                    "quantidade": 1,
                    "preco_unitario": "3500.00"
                },
                {"quantidade": 2}
            ),
            (
                "/avaliacoes", "id_avaliacao",
                {
                    "id_avaliacao": identificador,
                    "id_cliente": identificador,
                    "id_produto": identificador,
                    "nota": 5,
                    "comentario": "Excelente",
                    "data_avaliacao": "2026-12-02T12:00:00"
                },
                {"nota": 4}
            )
        ]

        criados = []

        # Verificar se os IDs de teste estao livres.
        for rota, chave, dados, alteracoes in entidades:
            self.requisicao(
                "GET", f"{rota}/{identificador}", 404
            )

        try:

            print("\n=== CREATE ===")

            for rota, chave, dados, alteracoes in entidades:
                resposta = self.requisicao(
                    "POST", rota, 201, dados
                )

                criados.append(rota)

                self.assertEqual(
                    resposta["data"][chave], identificador
                )

            print("\n=== READ ===")

            for rota, chave, dados, alteracoes in entidades:

                resposta = self.requisicao("GET", rota, 200)

                self.assertTrue(any(
                    registro[chave] == identificador
                    for registro in resposta["data"]
                ))

                resposta = self.requisicao(
                    "GET", f"{rota}/{identificador}", 200
                )

                self.assertEqual(
                    resposta["data"][chave], identificador
                )

            print("\n=== UPDATE ===")

            for rota, chave, dados, alteracoes in entidades:

                resposta = self.requisicao(
                    "PUT",
                    f"{rota}/{identificador}",
                    200,
                    alteracoes
                )

                for campo, valor in alteracoes.items():
                    self.assertEqual(
                        resposta["data"][campo], valor
                    )

            print("\n=== UPDATE SEM ALTERACOES ===")

            for rota, chave, dados, alteracoes in entidades:

                resposta = self.requisicao(
                    "PUT",
                    f"{rota}/{identificador}",
                    200,
                    alteracoes
                )

                for campo, valor in alteracoes.items():
                    self.assertEqual(
                        resposta["data"][campo], valor
                    )

            print("\n=== VALIDACAO ===")

            self.requisicao(
                "POST", "/clientes", 409, entidades[0][2]
            )

            self.requisicao(
                "PUT", f"/avaliacoes/{identificador}",
                422, {"nota": 6}
            )

            self.requisicao(
                "PUT", f"/itens-pedido/{identificador}",
                422, {"quantidade": 0}
            )

            print("\n=== INTEGRIDADE REFERENCIAL ===")

            for rota in ["/clientes", "/produtos", "/pedidos"]:
                self.requisicao(
                    "DELETE", f"{rota}/{identificador}", 422
                )

            print("\n=== DELETE ===")

            for rota in reversed(criados.copy()):

                self.requisicao(
                    "DELETE", f"{rota}/{identificador}", 200
                )

                criados.remove(rota)

                self.requisicao(
                    "GET", f"{rota}/{identificador}", 404
                )

            print("\nTODOS OS TESTES APROVADOS!")

        finally:

            for rota in reversed(criados):
                try:
                    self.requisicao(
                        "DELETE",
                        f"{rota}/{identificador}",
                        200
                    )
                except Exception as erro:
                    print(f"Falha na limpeza: {rota}: {erro}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
