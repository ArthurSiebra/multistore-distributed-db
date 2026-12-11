import unittest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from fastapi.testclient import TestClient

from gateway.adapters.types import ErrorCode
from gateway.main import app
from gateway.services.crud import CRUDGlobalError


ENTIDADES = {
    "clientes": {
        "modulo": "gateway.routers.clientes",
        "entidade": "Cliente",
        "criacao": {
            "id_cliente": 10,
            "nome": "Maria",
            "email": "maria@teste.com",
            "cidade": "Fortaleza",
            "estado": "CE",
            "regiao": "Nordeste"
        },
        "atualizacao": {"nome": "Maria Silva"}
    },
    "produtos": {
        "modulo": "gateway.routers.produtos",
        "entidade": "Produto",
        "criacao": {
            "id_produto": 20,
            "nome": "Notebook",
            "categoria": "Informatica",
            "preco": "3500.00",
            "descricao": "16GB",
            "estoque": 5
        },
        "atualizacao": {"estoque": 7}
    },
    "pedidos": {
        "modulo": "gateway.routers.pedidos",
        "entidade": "Pedido",
        "criacao": {
            "id_pedido": 30,
            "id_cliente": 10,
            "data_pedido": "2026-01-10T10:00:00",
            "valor_total": "100.00",
            "status": "pendente",
            "regiao": "Nordeste"
        },
        "atualizacao": {"status": "pago"}
    },
    "itens-pedido": {
        "modulo": "gateway.routers.itens_pedido",
        "entidade": "Item_Pedido",
        "criacao": {
            "id_item": 40,
            "id_pedido": 30,
            "id_produto": 20,
            "quantidade": 2,
            "preco_unitario": "50.00"
        },
        "atualizacao": {"quantidade": 3}
    },
    "avaliacoes": {
        "modulo": "gateway.routers.avaliacoes",
        "entidade": "Avaliacao",
        "criacao": {
            "id_avaliacao": 50,
            "id_cliente": 10,
            "id_produto": 20,
            "nota": 5,
            "comentario": "Excelente",
            "data_avaliacao": "2026-01-11T10:00:00"
        },
        "atualizacao": {"nota": 4}
    }
}


class TestRoutersCRUD(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def servico(self, recurso):
        configuracao = ENTIDADES[recurso]
        servico = MagicMock()
        servico.criar.return_value = {"id": 1}
        servico.listar.return_value = [{"id": 1}, {"id": 2}]
        servico.buscar_por_id.return_value = {"id": 1}
        servico.atualizar.return_value = {"id": 1}
        servico.excluir.return_value = {"id": 1}

        patcher = patch(
            f"{configuracao['modulo']}.GlobalCRUDService",
            return_value=servico
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        return configuracao, servico

    def test_criar_retorna_201(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                config, servico = self.servico(recurso)

                resposta = self.client.post(
                    f"/{recurso}", json=config["criacao"]
                )

                self.assertEqual(resposta.status_code, 201, resposta.text)
                self.assertTrue(resposta.json()["success"])
                entidade, dados = servico.criar.call_args.args
                self.assertEqual(entidade, config["entidade"])
                chave = next(iter(config["criacao"]))
                self.assertEqual(dados[chave], config["criacao"][chave])

    def test_listar(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                config, servico = self.servico(recurso)

                resposta = self.client.get(f"/{recurso}")

                self.assertEqual(resposta.status_code, 200)
                self.assertEqual(len(resposta.json()["data"]), 2)
                self.assertEqual(
                    servico.listar.call_args.args[0],
                    config["entidade"]
                )

    def test_buscar_por_id(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                config, servico = self.servico(recurso)

                resposta = self.client.get(f"/{recurso}/7")

                self.assertEqual(resposta.status_code, 200)
                servico.buscar_por_id.assert_called_once_with(
                    config["entidade"], 7
                )

    def test_atualizar_envia_somente_campos_informados(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                config, servico = self.servico(recurso)

                resposta = self.client.put(
                    f"/{recurso}/7", json=config["atualizacao"]
                )

                self.assertEqual(resposta.status_code, 200, resposta.text)
                entidade, identificador, dados = (
                    servico.atualizar.call_args.args
                )
                self.assertEqual(entidade, config["entidade"])
                self.assertEqual(identificador, 7)
                self.assertEqual(
                    set(dados), set(config["atualizacao"])
                )

    def test_excluir(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                config, servico = self.servico(recurso)

                resposta = self.client.delete(f"/{recurso}/7")

                self.assertEqual(resposta.status_code, 200)
                servico.excluir.assert_called_once_with(
                    config["entidade"], 7
                )

    def test_identificador_zero_retorna_422(self):
        for recurso in ENTIDADES:
            with self.subTest(recurso=recurso):
                _, servico = self.servico(recurso)

                resposta = self.client.get(f"/{recurso}/0")

                self.assertEqual(resposta.status_code, 422)
                servico.buscar_por_id.assert_not_called()

    def test_registro_inexistente_retorna_404(self):
        _, servico = self.servico("clientes")
        servico.buscar_por_id.side_effect = CRUDGlobalError(
            ErrorCode.RECORD_NOT_FOUND, "Registro nao encontrado"
        )

        resposta = self.client.get("/clientes/99")

        self.assertEqual(resposta.status_code, 404)
        self.assertEqual(
            resposta.json()["message"], "Registro nao encontrado"
        )

    def test_cliente_com_estado_de_outra_regiao_retorna_422(self):
        _, servico = self.servico("clientes")
        dados = dict(ENTIDADES["clientes"]["criacao"], estado="SP")

        resposta = self.client.post("/clientes", json=dados)

        self.assertEqual(resposta.status_code, 422)
        servico.criar.assert_not_called()

    def test_avaliacao_com_nota_fora_da_faixa_retorna_422(self):
        _, servico = self.servico("avaliacoes")
        dados = dict(ENTIDADES["avaliacoes"]["criacao"], nota=6)

        resposta = self.client.post("/avaliacoes", json=dados)

        self.assertEqual(resposta.status_code, 422)
        servico.criar.assert_not_called()

    def test_clientes_filtra_por_regiao(self):
        _, servico = self.servico("clientes")

        self.client.get("/clientes?regiao=Sul")

        self.assertEqual(
            servico.listar.call_args.kwargs["filtros"],
            {"regiao": "Sul"}
        )

    def test_pedidos_filtra_por_regiao_e_status(self):
        _, servico = self.servico("pedidos")

        self.client.get("/pedidos?regiao=Sul&status=pago")

        self.assertEqual(
            servico.listar.call_args.kwargs["filtros"],
            {"regiao": "Sul", "status": "pago"}
        )

    def test_pedidos_sem_filtro_envia_none(self):
        _, servico = self.servico("pedidos")

        self.client.get("/pedidos")

        self.assertIsNone(servico.listar.call_args.kwargs["filtros"])


class TestRoutersConsultas(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)

    def test_stats(self):
        servico = MagicMock()
        servico.gerar_estatisticas.return_value = {"resumo": {}}

        with patch(
            "gateway.routers.stats.StatsService",
            return_value=servico
        ):
            resposta = self.client.get("/stats")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["data"], {"resumo": {}})

    def test_agregacao_repassa_regiao_e_status(self):
        servico = MagicMock()
        servico.agregar_pedidos.return_value = {"total": 1}

        with patch(
            "gateway.routers.agregacao.AggregationService",
            return_value=servico
        ):
            resposta = self.client.get(
                "/agregacao/faturamento/regiao"
                "?regiao=Sul&status=pago"
            )

        self.assertEqual(resposta.status_code, 200)
        servico.agregar_pedidos.assert_called_once_with(
            agrupamento="regiao",
            filtros={"status": "pago", "regiao": "Sul"}
        )

    def test_agregacao_total_e_mensal(self):
        servico = MagicMock()
        servico.agregar_pedidos.return_value = {"total": 1}

        with patch(
            "gateway.routers.agregacao.AggregationService",
            return_value=servico
        ):
            total = self.client.get("/agregacao/faturamento/total")
            mes = self.client.get("/agregacao/faturamento/mes")

        self.assertEqual(total.status_code, 200)
        self.assertEqual(mes.status_code, 200)
        self.assertEqual(servico.agregar_pedidos.call_count, 2)

    def test_ranking_produtos(self):
        servico = MagicMock()
        servico.gerar_ranking.return_value = {"produtos": []}

        with patch(
            "gateway.routers.ranking.RankingService",
            return_value=servico
        ):
            resposta = self.client.get("/ranking/produtos")

        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(resposta.json()["data"], {"produtos": []})

    def test_reconstrucao_vertical_produto(self):
        servico = MagicMock()
        servico.catalogo.obter_tipo_fragmentacao.return_value = "vertical"
        servico.catalogo.listar_fragmentos.return_value = {
            "PROD_COMERCIAL": {"sgbd": "postgresql"},
            "PROD_OPERACIONAL": {"sgbd": "mysql"}
        }
        servico.catalogo.obter_chave_primaria.return_value = "id_produto"
        servico.listar.return_value = [{"id_produto": 1}]

        with patch(
            "gateway.routers.reconstrucao.GlobalCRUDService",
            return_value=servico
        ):
            resposta = self.client.get("/reconstrucao/Produto")

        dados = resposta.json()["data"]
        self.assertEqual(resposta.status_code, 200)
        self.assertEqual(dados["operacao"], "JOIN")
        self.assertEqual(dados["total"], 1)
        self.assertEqual(len(dados["fragmentos"]), 2)

    def test_reconstrucao_entidade_invalida_retorna_422(self):
        resposta = self.client.get("/reconstrucao/Fornecedor")

        self.assertEqual(resposta.status_code, 422)


class TestRoutersSaga(unittest.TestCase):

    COMPRA = {
        "id_cliente": 10,
        "itens": [{"id_produto": 20, "quantidade": 1}]
    }

    def setUp(self):
        self.client = TestClient(app)

    def comprar(self, estado, cabecalhos=None):
        servico = MagicMock()
        servico.executar_compra.return_value = {
            "id_saga": str(uuid4()),
            "estado": estado,
            "erro": "motivo"
        }

        with patch(
            "gateway.routers.compras.SagaService",
            return_value=servico
        ):
            resposta = self.client.post(
                "/compras",
                json=self.COMPRA,
                headers=(
                    {"Idempotency-Key": "chave-1"}
                    if cabecalhos is None else cabecalhos
                )
            )

        return resposta, servico

    def test_compra_sem_chave_de_idempotencia_retorna_422(self):
        resposta, servico = self.comprar("CONCLUIDA", cabecalhos={})

        self.assertEqual(resposta.status_code, 422)
        servico.executar_compra.assert_not_called()

    def test_estados_da_saga_mapeados_para_http(self):
        esperados = {
            "CONCLUIDA": 200,
            "REJEITADA": 422,
            "COMPENSADA": 409,
            "FALHA_COMPENSACAO": 500,
            "RECUPERACAO_PENDENTE": 500,
            "DESCONHECIDO": 500
        }

        for estado, codigo in esperados.items():
            with self.subTest(estado=estado):
                resposta, _ = self.comprar(estado)
                self.assertEqual(resposta.status_code, codigo)

    def test_erro_interno_da_saga_nao_expoe_motivo(self):
        resposta, _ = self.comprar("FALHA_COMPENSACAO")

        self.assertNotIn("erro", resposta.json()["details"])

    def test_compra_repassa_chave(self):
        _, servico = self.comprar("CONCLUIDA")

        self.assertEqual(
            servico.executar_compra.call_args.kwargs["chave"],
            "chave-1"
        )

    def test_listar_sagas_com_limite(self):
        repositorio = MagicMock()
        repositorio.listar.return_value = []

        with patch(
            "gateway.routers.sagas.SagaRepository",
            return_value=repositorio
        ):
            resposta = self.client.get("/sagas?estado=CONCLUIDA&limite=5")

        self.assertEqual(resposta.status_code, 200)
        repositorio.listar.assert_called_once_with(
            estado="CONCLUIDA", limite=5
        )

    def test_limite_fora_da_faixa_retorna_422(self):
        resposta = self.client.get("/sagas?limite=0")

        self.assertEqual(resposta.status_code, 422)

    def test_saga_inexistente_retorna_404(self):
        repositorio = MagicMock()
        repositorio.buscar.side_effect = CRUDGlobalError(
            ErrorCode.RECORD_NOT_FOUND, "Saga nao encontrada."
        )

        with patch(
            "gateway.routers.sagas.SagaRepository",
            return_value=repositorio
        ):
            resposta = self.client.get(f"/sagas/{uuid4()}/etapas")

        self.assertEqual(resposta.status_code, 404)
        repositorio.listar_etapas.assert_not_called()

    def test_saga_id_invalido_retorna_422(self):
        resposta = self.client.get("/sagas/nao-e-uuid")

        self.assertEqual(resposta.status_code, 422)


if __name__ == "__main__":
    unittest.main()
