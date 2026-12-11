import unittest

from copy import deepcopy
from contextlib import nullcontext
from unittest.mock import Mock

from gateway.services.saga import SagaService
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


class TestSagaExecucao(unittest.TestCase):

    def setUp(self):

        self.service = SagaService()

        self.service.sagas = Mock()
        self.service.estoque = Mock()
        self.service.pedidos = Mock()

        self.service._preparar_plano = Mock()

        self.id_saga = (
            "00000000-0000-4000-8000-000000000001"
        )

        self.solicitacao = {
            "id_cliente": 1,
            "itens": [
                {
                    "id_produto": 10,
                    "quantidade": 2
                }
            ]
        }

        self.plano = {
            "pedido": {
                "id_pedido": 1000000000100,
                "id_cliente": 1,
                "data_pedido": "2026-12-08T20:00:00",
                "valor_total": "200.00",
                "status": "Confirmado",
                "regiao": "Nordeste"
            },
            "itens": [
                {
                    "id_item": 1000000000200,
                    "id_pedido": 1000000000100,
                    "id_produto": 10,
                    "quantidade": 2,
                    "preco_unitario": "100.00"
                }
            ]
        }

        self.saga = {
            "id_saga": self.id_saga,
            "estado": "INICIADA",
            "solicitacao": self.solicitacao,
            "plano": None,
            "erro": None,
            "resultado": None
        }

        self.service.sagas.criar_ou_obter.return_value = (
            deepcopy(self.saga), True
        )

        self.service.sagas.buscar.side_effect = (
            lambda _: deepcopy(self.saga)
        )

        self.service.sagas.bloquear_execucao.return_value = (
            nullcontext()
        )

        self.service._preparar_plano.return_value = (
            self.plano
        )

        def salvar_plano(
            id_saga,
            id_pedido,
            regiao,
            valor_total,
            plano
        ):

            self.saga["plano"] = deepcopy(plano)

            return deepcopy(self.saga)

        self.service.sagas.salvar_plano.side_effect = (
            salvar_plano
        )

        def atualizar_estado(
            id_saga,
            estado,
            estado_anterior,
            erro=None,
            resultado=None
        ):

            self.assertEqual(
                self.saga["estado"],
                estado_anterior
            )

            self.saga["estado"] = estado
            self.saga["erro"] = erro

            if resultado is not None:
                self.saga["resultado"] = resultado

            return deepcopy(self.saga)

        self.service.sagas.atualizar_estado.side_effect = (
            atualizar_estado
        )

        self.service.pedidos._resolver_fragmentos.return_value = {
            "sgbd": "postgresql",
            "pedido": "PED_NE"
        }

        self.service.estoque.reservar.return_value = [
            {
                "id_produto": 10,
                "quantidade": 2,
                "estado": "RESERVADA"
            }
        ]

        self.service.pedidos.criar.return_value = {
            "estado": "EXECUTADA"
        }

        self.service.pedidos.compensar.return_value = {
            "estado": "COMPENSADA"
        }

        self.service.estoque.compensar.return_value = [
            {
                "id_produto": 10,
                "quantidade": 2,
                "estado": "COMPENSADA"
            }
        ]

        self.ordem = Mock()

        self.ordem.attach_mock(
            self.service.estoque.reservar,
            "reservar"
        )

        self.ordem.attach_mock(
            self.service.pedidos.criar,
            "criar"
        )

        self.ordem.attach_mock(
            self.service.pedidos.compensar,
            "compensar_pedido"
        )

        self.ordem.attach_mock(
            self.service.estoque.compensar,
            "compensar_estoque"
        )

    def executar(self):

        return self.service.executar_compra(
            "teste-idempotencia",
            self.solicitacao
        )

    def test_compra_concluida(self):

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "CONCLUIDA"
        )

        self.assertEqual(
            resultado["resultado"]["pedido"]["valor_total"],
            "200.00"
        )

        self.service.estoque.reservar.assert_called_once()
        self.service.pedidos.criar.assert_called_once()
        self.service.pedidos.compensar.assert_not_called()
        self.service.estoque.compensar.assert_not_called()

        self.assertEqual(
            [chamada[0] for chamada in self.ordem.mock_calls],
            ["reservar", "criar"]
        )

    def test_estoque_insuficiente(self):

        self.service.estoque.reservar.side_effect = (
            CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Estoque insuficiente."
            )
        )

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "COMPENSADA"
        )

        self.service.pedidos.criar.assert_not_called()

        self.service.pedidos.compensar.assert_called_once()
        self.service.estoque.compensar.assert_called_once()

    def test_falha_criacao_pedido(self):

        self.service.pedidos.criar.side_effect = (
            RuntimeError("Falha na criacao.")
        )

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "COMPENSADA"
        )

        self.assertEqual(
            [chamada[0] for chamada in self.ordem.mock_calls],
            [
                "reservar",
                "criar",
                "compensar_pedido",
                "compensar_estoque"
            ]
        )

    def test_falha_compensacao_pedido(self):

        self.service.pedidos.criar.side_effect = (
            RuntimeError("Falha na criacao.")
        )

        self.service.pedidos.compensar.side_effect = (
            RuntimeError("Banco indisponivel.")
        )

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"],
            "FALHA_COMPENSACAO"
        )

        self.service.estoque.compensar.assert_not_called()

    def test_falha_compensacao_estoque(self):

        self.service.pedidos.criar.side_effect = (
            RuntimeError("Falha na criacao.")
        )

        self.service.estoque.compensar.side_effect = (
            RuntimeError("MySQL indisponivel.")
        )

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"],
            "FALHA_COMPENSACAO"
        )

        self.service.pedidos.compensar.assert_called_once()

    def test_reservas_divergentes(self):

        self.service.estoque.reservar.return_value = []

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "COMPENSADA"
        )

        self.service.pedidos.criar.assert_not_called()
        self.service.estoque.compensar.assert_called_once()

    def test_repetir_compra_concluida(self):

        self.saga["estado"] = "CONCLUIDA"

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "CONCLUIDA"
        )

        self.service.estoque.reservar.assert_not_called()
        self.service.pedidos.criar.assert_not_called()
        self.service._preparar_plano.assert_not_called()

    def test_repetir_compra_compensada(self):

        self.saga["estado"] = "COMPENSADA"

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "COMPENSADA"
        )

        self.service.estoque.reservar.assert_not_called()
        self.service.pedidos.criar.assert_not_called()
        self.service.estoque.compensar.assert_not_called()

    def test_retomar_compensacao(self):

        self.saga["estado"] = "FALHA_COMPENSACAO"
        self.saga["plano"] = deepcopy(self.plano)
        self.saga["erro"] = "Falha anterior."

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "COMPENSADA"
        )

        self.service.estoque.reservar.assert_not_called()
        self.service.pedidos.criar.assert_not_called()
        self.service.pedidos.compensar.assert_called_once()
        self.service.estoque.compensar.assert_called_once()

    def test_cliente_inexistente(self):

        self.service._preparar_plano.side_effect = (
            CRUDGlobalError(
                ErrorCode.RECORD_NOT_FOUND,
                "Cliente inexistente."
            )
        )

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "REJEITADA"
        )

        self.service.estoque.reservar.assert_not_called()
        self.service.pedidos.criar.assert_not_called()

    def test_retomar_execucao(self):

        self.saga["estado"] = "EM_EXECUCAO"
        self.saga["plano"] = deepcopy(self.plano)

        resultado = self.executar()

        self.assertEqual(
            resultado["estado"], "CONCLUIDA"
        )

        self.service._preparar_plano.assert_not_called()
        self.service.sagas.salvar_plano.assert_not_called()
        self.service.estoque.reservar.assert_called_once()
        self.service.pedidos.criar.assert_called_once()

    def test_falha_registro_conclusao(self):

        atualizar = (
            self.service.sagas.atualizar_estado.side_effect
        )

        def falhar(
            id_saga,
            estado,
            estado_anterior,
            **kwargs
        ):

            if estado == "CONCLUIDA":

                raise CRUDGlobalError(
                    ErrorCode.DATABASE_ERROR,
                    "Falha ao persistir conclusao."
                )

            return atualizar(
                id_saga,
                estado,
                estado_anterior,
                **kwargs
            )

        self.service.sagas.atualizar_estado.side_effect = (
            falhar
        )

        with self.assertRaises(CRUDGlobalError):

            self.executar()

        self.assertEqual(
            self.saga["estado"], "EM_EXECUCAO"
        )

        self.service.pedidos.criar.assert_called_once()
        self.service.pedidos.compensar.assert_not_called()
        self.service.estoque.compensar.assert_not_called()


if __name__ == "__main__":

    unittest.main()
