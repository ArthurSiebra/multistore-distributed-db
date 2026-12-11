import unittest

from unittest.mock import Mock, patch

from mysql.connector.errors import InternalError

from gateway.repositories.retry import retry_deadlock
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


class TestRetryDeadlock(unittest.TestCase):

    @staticmethod
    def deadlock():

        return InternalError(
            msg="Deadlock simulado",
            errno=1213,
            sqlstate="40001"
        )

    @patch("gateway.repositories.retry.time.sleep")
    def test_sucesso_sem_retry(self, sleep):

        operacao = Mock(return_value="OK")

        resultado = retry_deadlock(operacao)()

        self.assertEqual(resultado, "OK")
        self.assertEqual(operacao.call_count, 1)

        sleep.assert_not_called()

    @patch("gateway.repositories.retry.time.sleep")
    def test_recuperar_um_deadlock(self, sleep):

        def operacao():
            return executar()

        executar = Mock(
            side_effect=[
                self.deadlock(),
                "OK"
            ]
        )

        resultado = retry_deadlock(operacao)()

        self.assertEqual(resultado, "OK")
        self.assertEqual(executar.call_count, 2)

        sleep.assert_called_once()

    @patch("gateway.repositories.retry.time.sleep")
    def test_recuperar_quatro_deadlocks(self, sleep):

        executar = Mock(
            side_effect=[
                self.deadlock(),
                self.deadlock(),
                self.deadlock(),
                self.deadlock(),
                "OK"
            ]
        )

        @retry_deadlock
        def operacao():
            return executar()

        self.assertEqual(operacao(), "OK")
        self.assertEqual(executar.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    @patch("gateway.repositories.retry.time.sleep")
    def test_limite_de_tentativas(self, sleep):

        executar = Mock(
            side_effect=self.deadlock()
        )

        @retry_deadlock
        def operacao():
            return executar()

        with self.assertRaises(CRUDGlobalError) as erro:

            operacao()

        self.assertEqual(
            erro.exception.codigo,
            ErrorCode.DATABASE_ERROR
        )

        self.assertEqual(executar.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    @patch("gateway.repositories.retry.time.sleep")
    def test_nao_repetir_erro_de_conexao(self, sleep):

        executar = Mock(
            side_effect=InternalError(
                msg="Conexao perdida",
                errno=2013
            )
        )

        @retry_deadlock
        def operacao():
            return executar()

        with self.assertRaises(InternalError):

            operacao()

        self.assertEqual(executar.call_count, 1)

        sleep.assert_not_called()

    @patch("gateway.repositories.retry.time.sleep")
    def test_nao_repetir_erro_de_negocio(self, sleep):

        executar = Mock(
            side_effect=CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Estoque insuficiente"
            )
        )

        @retry_deadlock
        def operacao():
            return executar()

        with self.assertRaises(CRUDGlobalError):

            operacao()

        self.assertEqual(executar.call_count, 1)

        sleep.assert_not_called()

    @patch("gateway.repositories.retry.random.uniform")
    @patch("gateway.repositories.retry.time.sleep")
    def test_backoff_exponencial(self, sleep, uniform):

        uniform.return_value = 0

        executar = Mock(
            side_effect=[
                self.deadlock(),
                self.deadlock(),
                self.deadlock(),
                self.deadlock(),
                "OK"
            ]
        )

        @retry_deadlock
        def operacao():
            return executar()

        self.assertEqual(operacao(), "OK")

        intervalos = [
            chamada.args[0]
            for chamada in sleep.call_args_list
        ]

        self.assertEqual(
            intervalos,
            [0.05, 0.1, 0.2, 0.4]
        )


if __name__ == "__main__":
    unittest.main()
