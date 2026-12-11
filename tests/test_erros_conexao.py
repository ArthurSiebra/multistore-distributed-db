import unittest
from contextlib import contextmanager

import psycopg2

from gateway.adapters.exceptions import ConnectionException
from gateway.adapters.types import ErrorCode
from gateway.repositories.saga import SagaRepository
from gateway.services.crud import CRUDGlobalError
from gateway.services.identificadores import IdentificadorService


class AdapterSemConexao:

    def __init__(self, erro):
        self.erro = erro

    @contextmanager
    def _cursor(self):
        raise self.erro
        yield


class RegistryFalso:

    def __init__(self, adapter):
        self.adapter = adapter

    def obter_adapter(self, _sgbd):
        return self.adapter


class TestSagaRepositorySemConexao(unittest.TestCase):

    def _repositorio(self, erro):
        return SagaRepository(RegistryFalso(AdapterSemConexao(erro)))

    def test_conexao_recusada_vira_connection_error(self):
        repositorio = self._repositorio(ConnectionException("recusada"))

        with self.assertRaises(CRUDGlobalError) as contexto:
            with repositorio._cursor():
                pass

        self.assertEqual(contexto.exception.codigo, ErrorCode.CONNECTION_ERROR)

    def test_queda_durante_consulta_vira_connection_error(self):
        repositorio = self._repositorio(psycopg2.OperationalError("caiu"))

        with self.assertRaises(CRUDGlobalError) as contexto:
            with repositorio._cursor():
                pass

        self.assertEqual(contexto.exception.codigo, ErrorCode.CONNECTION_ERROR)

    def test_outro_erro_continua_database_error(self):
        repositorio = self._repositorio(RuntimeError("bug"))

        with self.assertRaises(CRUDGlobalError) as contexto:
            with repositorio._cursor():
                pass

        self.assertEqual(contexto.exception.codigo, ErrorCode.DATABASE_ERROR)


class TestIdentificadorSemConexao(unittest.TestCase):

    def test_conexao_recusada_vira_connection_error(self):
        servico = IdentificadorService(
            RegistryFalso(AdapterSemConexao(ConnectionException("recusada")))
        )

        with self.assertRaises(CRUDGlobalError) as contexto:
            servico.gerar("Pedido")

        self.assertEqual(contexto.exception.codigo, ErrorCode.CONNECTION_ERROR)


if __name__ == "__main__":
    unittest.main()
