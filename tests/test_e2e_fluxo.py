"""Testes end-to-end do gateway contra os tres SGBDs reais.

Executar dentro do conteiner do gateway (os SGBDs nao expoem
portas ao host):

    docker exec -e RUN_E2E_INTEGRATION=1 multistore-gateway \
        python -m unittest tests.test_e2e_fluxo -v

Cada teste remove os registros que criou, mesmo quando falha.
"""

import json
import os
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry


BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8000")

# Faixa reservada aos testes e2e: acima do dataset sintetico
# e abaixo da faixa reservada a Saga.
ID_BASE = 880_000_000


def requisicao(metodo, rota, dados=None):
    corpo = json.dumps(dados).encode() if dados is not None else None

    req = Request(
        BASE_URL + rota,
        data=corpo,
        method=metodo,
        headers={"Content-Type": "application/json"}
    )

    try:
        with urlopen(req, timeout=60) as resposta:
            return resposta.status, json.load(resposta)
    except HTTPError as erro:
        return erro.code, json.loads(erro.read() or b"{}")


@unittest.skipUnless(
    os.getenv("RUN_E2E_INTEGRATION") == "1",
    "Teste end-to-end desabilitado"
)
class TestFluxoEndToEnd(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.catalogo = Catalog()
        cls.registry = AdapterRegistry(cls.catalogo)

    # ---------- utilitarios ----------

    def fisico(self, entidade, fragmento, chave, valor):
        """Le o registro diretamente no SGBD do fragmento."""

        sgbd = self.catalogo.obter_fragmento(
            entidade, fragmento
        )["sgbd"]

        resultado = self.registry.obter_adapter(sgbd).find(
            fragmento, {chave: valor}
        )

        self.assertTrue(resultado.sucesso, resultado.erro)

        return resultado.dados

    def fragmentos_com(self, entidade, chave, valor):
        return [
            nome
            for nome in self.catalogo.listar_fragmentos(entidade)
            if self.fisico(entidade, nome, chave, valor)
        ]

    def criar(self, recurso, dados, chave):
        status, corpo = requisicao("POST", f"/{recurso}", dados)
        self.assertEqual(status, 201, corpo)
        self.addCleanup(
            requisicao, "DELETE", f"/{recurso}/{dados[chave]}"
        )
        return corpo["data"]

    def cliente(self, deslocamento, regiao, estado, cidade):
        identificador = ID_BASE + deslocamento
        return {
            "id_cliente": identificador,
            "nome": f"Cliente E2E {identificador}",
            "email": f"e2e{identificador}@multistore.test",
            "telefone": "11999990000",
            "cidade": cidade,
            "estado": estado,
            "regiao": regiao
        }

    def produto(self, deslocamento):
        identificador = ID_BASE + deslocamento
        return {
            "id_produto": identificador,
            "nome": f"Produto E2E {identificador}",
            "categoria": "Teste",
            "preco": "49.90",
            "descricao": "Produto criado pelo teste end-to-end",
            "estoque": 10
        }

    def total_stats(self, entidade, fragmento):
        status, corpo = requisicao("GET", "/stats")
        self.assertEqual(status, 200)
        return corpo["data"]["entidades"][entidade][
            "fragmentos"
        ][fragmento]["total"]

    # ---------- testes ----------

    def test_health_com_tres_sgbds(self):
        status, corpo = requisicao("GET", "/health")

        self.assertEqual(status, 200)
        self.assertEqual(
            corpo["data"],
            {"postgresql": "up", "mysql": "up", "mongodb": "up"}
        )

    def test_cliente_nordeste_ciclo_crud_no_postgresql(self):
        dados = self.cliente(1, "Nordeste", "BA", "Salvador")
        chave = dados["id_cliente"]

        self.criar("clientes", dados, "id_cliente")

        self.assertEqual(
            self.fragmentos_com("Cliente", "id_cliente", chave),
            ["CLI_NE"]
        )

        status, corpo = requisicao("GET", f"/clientes/{chave}")
        self.assertEqual(status, 200)
        self.assertEqual(corpo["data"]["email"], dados["email"])

        status, _ = requisicao(
            "PUT", f"/clientes/{chave}", {"nome": "Nome Atualizado"}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            self.fisico("Cliente", "CLI_NE", "id_cliente", chave)[0]
            ["nome"],
            "Nome Atualizado"
        )

        status, _ = requisicao("DELETE", f"/clientes/{chave}")
        self.assertEqual(status, 200)
        self.assertEqual(
            self.fisico("Cliente", "CLI_NE", "id_cliente", chave), []
        )

        status, _ = requisicao("GET", f"/clientes/{chave}")
        self.assertEqual(status, 404)

    def test_cliente_sul_somente_no_mysql(self):
        dados = self.cliente(2, "Sul", "RS", "Porto Alegre")

        self.criar("clientes", dados, "id_cliente")

        self.assertEqual(
            self.fragmentos_com(
                "Cliente", "id_cliente", dados["id_cliente"]
            ),
            ["CLI_S"]
        )

    def test_email_duplicado_entre_regioes_rejeitado(self):
        primeiro = self.cliente(3, "Norte", "AM", "Manaus")
        self.criar("clientes", primeiro, "id_cliente")

        segundo = self.cliente(4, "Sul", "SC", "Florianopolis")
        segundo["email"] = primeiro["email"]

        status, _ = requisicao("POST", "/clientes", segundo)
        self.addCleanup(
            requisicao, "DELETE", f"/clientes/{segundo['id_cliente']}"
        )

        self.assertIn(status, {409, 422})

    def test_consulta_regional_retorna_somente_a_regiao(self):
        self.criar(
            "clientes",
            self.cliente(5, "Centro-Oeste", "GO", "Goiania"),
            "id_cliente"
        )

        status, corpo = requisicao("GET", "/clientes?regiao=Centro-Oeste")

        self.assertEqual(status, 200)
        self.assertTrue(corpo["data"])
        self.assertEqual(
            {c["regiao"] for c in corpo["data"]}, {"Centro-Oeste"}
        )

    def test_produto_fragmentado_verticalmente(self):
        dados = self.produto(10)
        chave = dados["id_produto"]

        self.criar("produtos", dados, "id_produto")

        comercial = self.fisico(
            "Produto", "PROD_COMERCIAL", "id_produto", chave
        )[0]
        operacional = self.fisico(
            "Produto", "PROD_OPERACIONAL", "id_produto", chave
        )[0]

        self.assertEqual(comercial["nome"], dados["nome"])
        self.assertNotIn("estoque", comercial)
        self.assertEqual(operacional["estoque"], 10)
        self.assertNotIn("preco", operacional)

        status, corpo = requisicao("GET", f"/produtos/{chave}")
        self.assertEqual(status, 200)
        self.assertEqual(
            set(corpo["data"]),
            {"id_produto", "nome", "categoria", "preco",
             "descricao", "estoque"}
        )

        status, _ = requisicao(
            "PUT", f"/produtos/{chave}", {"estoque": 4}
        )
        self.assertEqual(status, 200)
        self.assertEqual(
            self.fisico(
                "Produto", "PROD_OPERACIONAL", "id_produto", chave
            )[0]["estoque"],
            4
        )

    def test_pedido_item_e_avaliacao_com_integridade(self):
        cliente = self.cliente(20, "Sudeste", "MG", "Belo Horizonte")
        produto = self.produto(20)
        id_pedido = ID_BASE + 20
        id_item = ID_BASE + 20
        id_avaliacao = ID_BASE + 20

        self.criar("clientes", cliente, "id_cliente")
        self.criar("produtos", produto, "id_produto")

        status, corpo = requisicao("POST", "/avaliacoes", {
            "id_avaliacao": id_avaliacao,
            "id_cliente": cliente["id_cliente"],
            "id_produto": produto["id_produto"],
            "nota": 5,
            "comentario": "Sem compra",
            "data_avaliacao": "2026-12-01T10:00:00"
        })
        self.assertEqual(status, 422, "avaliacao sem compra aceita")

        self.criar("pedidos", {
            "id_pedido": id_pedido,
            "id_cliente": cliente["id_cliente"],
            "data_pedido": "2026-12-01T09:00:00",
            "valor_total": "99.80",
            "status": "pago",
            "regiao": "Sudeste"
        }, "id_pedido")

        self.assertEqual(
            self.fragmentos_com("Pedido", "id_pedido", id_pedido),
            ["PED_SE"]
        )

        self.criar("itens-pedido", {
            "id_item": id_item,
            "id_pedido": id_pedido,
            "id_produto": produto["id_produto"],
            "quantidade": 2,
            "preco_unitario": "49.90"
        }, "id_item")

        self.assertEqual(
            self.fragmentos_com("Item_Pedido", "id_item", id_item),
            ["ITEM_SE"]
        )

        self.criar("avaliacoes", {
            "id_avaliacao": id_avaliacao,
            "id_cliente": cliente["id_cliente"],
            "id_produto": produto["id_produto"],
            "nota": 5,
            "comentario": "Compra verificada",
            "data_avaliacao": "2026-12-02T10:00:00"
        }, "id_avaliacao")

        self.assertEqual(
            self.fragmentos_com(
                "Avaliacao", "id_avaliacao", id_avaliacao
            ),
            ["AVALIACAO"]
        )

        status, _ = requisicao(
            "DELETE", f"/clientes/{cliente['id_cliente']}"
        )
        self.assertEqual(status, 422, "cliente com pedido excluido")

        status, _ = requisicao(
            "DELETE", f"/produtos/{produto['id_produto']}"
        )
        self.assertEqual(status, 422, "produto com item excluido")

        status, _ = requisicao("POST", "/pedidos", {
            "id_pedido": id_pedido + 1,
            "id_cliente": cliente["id_cliente"],
            "data_pedido": "2026-12-01T09:00:00",
            "valor_total": "10.00",
            "status": "pendente",
            "regiao": "Norte"
        })
        self.addCleanup(
            requisicao, "DELETE", f"/pedidos/{id_pedido + 1}"
        )
        self.assertEqual(status, 422, "pedido em regiao divergente")

    def test_stats_acompanha_insercao_e_exclusao(self):
        antes = self.total_stats("Cliente", "CLI_CO")
        dados = self.cliente(30, "Centro-Oeste", "MT", "Cuiaba")

        status, _ = requisicao("POST", "/clientes", dados)
        self.addCleanup(
            requisicao, "DELETE", f"/clientes/{dados['id_cliente']}"
        )
        self.assertEqual(status, 201)

        self.assertEqual(self.total_stats("Cliente", "CLI_CO"), antes + 1)

        requisicao("DELETE", f"/clientes/{dados['id_cliente']}")

        self.assertEqual(self.total_stats("Cliente", "CLI_CO"), antes)

    def test_stats_completo_e_consistente(self):
        status, corpo = requisicao("GET", "/stats")

        self.assertEqual(status, 200)
        resumo = corpo["data"]["resumo"]
        self.assertEqual(resumo["total_fragmentos"], 18)
        self.assertEqual(resumo["total_falhas"], 0)
        self.assertTrue(resumo["completo"])
        for nome, entidade in corpo["data"]["entidades"].items():
            with self.subTest(entidade=nome):
                self.assertTrue(entidade["consistente"])


if __name__ == "__main__":
    unittest.main()
