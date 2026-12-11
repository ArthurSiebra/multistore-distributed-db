import unittest
from unittest.mock import MagicMock, patch

import psycopg2
import psycopg2.errors

from gateway.adapters.postgresql import PostgreSQLAdapter
from gateway.adapters.types import ErrorCode


class TestPostgreSQLAdapterSimulado(unittest.TestCase):
    """Adapter PostgreSQL com conexao simulada (sem banco)."""

    def setUp(self):
        self.cursor = MagicMock()
        self.conexao = MagicMock()
        self.conexao.cursor.return_value.__enter__.return_value = (
            self.cursor
        )

        patcher = patch.object(
            PostgreSQLAdapter,
            "_connect",
            return_value=self.conexao
        )
        patcher.start()
        self.addCleanup(patcher.stop)

        self.adapter = PostgreSQLAdapter()

    def sql_executado(self):
        consulta, parametros = self.cursor.execute.call_args.args
        texto = consulta.as_string(None) if hasattr(
            consulta, "as_string"
        ) else consulta
        return texto, parametros

    def test_find_sem_filtros(self):
        self.cursor.fetchall.return_value = [
            {"id_cliente": 1, "nome": "Rita"}
        ]

        resultado = self.adapter.find("CLI_N")

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)
        self.assertEqual(resultado.dados[0]["nome"], "Rita")
        self.conexao.close.assert_called_once()

    def test_find_fragmento_de_outro_sgbd(self):
        resultado = self.adapter.find("CLI_SE")

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo, ErrorCode.FRAGMENT_NOT_FOUND
        )
        self.cursor.execute.assert_not_called()

    def test_find_com_coluna_invalida(self):
        resultado = self.adapter.find(
            "CLI_N", {"senha": "x"}
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_insert_retorna_registro(self):
        self.cursor.fetchone.return_value = {
            "id_produto": 3, "nome": "Teclado",
            "categoria": "Perifericos", "preco": 99
        }

        resultado = self.adapter.insert(
            "PROD_COMERCIAL",
            {"id_produto": 3, "nome": "Teclado",
             "categoria": "Perifericos", "preco": 99}
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.dados["nome"], "Teclado")
        _, parametros = self.cursor.execute.call_args.args
        self.assertEqual(parametros, [3, "Teclado", "Perifericos", 99])

    def test_insert_dados_vazios(self):
        resultado = self.adapter.insert("CLI_N", {})

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_insert_coluna_de_fragmento_vertical_errado(self):
        resultado = self.adapter.insert(
            "PROD_COMERCIAL", {"id_produto": 1, "estoque": 3}
        )

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_update_exige_filtros(self):
        resultado = self.adapter.update(
            "CLI_N", None, {"nome": "Novo"}
        )

        self.assertFalse(resultado.sucesso)
        self.cursor.execute.assert_not_called()

    def test_update_retorna_linhas_afetadas(self):
        self.cursor.rowcount = 1

        resultado = self.adapter.update(
            "CLI_N", {"id_cliente": 1}, {"nome": "Novo"}
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)
        _, parametros = self.cursor.execute.call_args.args
        self.assertEqual(parametros, ["Novo", 1])

    def test_delete_retorna_linhas_afetadas(self):
        self.cursor.rowcount = 2

        resultado = self.adapter.delete(
            "PED_NE", {"status": "cancelado"}
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 2)

    def test_delete_sem_filtros_bloqueado(self):
        resultado = self.adapter.delete("PED_NE", {})

        self.assertFalse(resultado.sucesso)
        self.cursor.execute.assert_not_called()

    def test_count(self):
        self.cursor.fetchone.return_value = {"total": 42}

        resultado = self.adapter.count("ITEM_CO")

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 42)

    def test_chave_duplicada(self):
        self.cursor.execute.side_effect = (
            psycopg2.errors.UniqueViolation()
        )

        resultado = self.adapter.insert(
            "CLI_N", {"id_cliente": 1, "nome": "A"}
        )

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.DUPLICATE_KEY
        )

    def test_violacao_de_dados(self):
        self.cursor.execute.side_effect = psycopg2.DataError()

        resultado = self.adapter.find("CLI_N")

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_queda_de_conexao_durante_consulta(self):
        self.cursor.execute.side_effect = psycopg2.OperationalError()

        resultado = self.adapter.find("CLI_N")

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.CONNECTION_ERROR
        )

    def test_tempo_limite(self):
        self.cursor.execute.side_effect = (
            psycopg2.errors.QueryCanceled()
        )

        resultado = self.adapter.find("CLI_N")

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.DATABASE_ERROR
        )

    def test_erro_inesperado(self):
        self.cursor.execute.side_effect = RuntimeError("x")

        resultado = self.adapter.find("CLI_N")

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.DATABASE_ERROR
        )


class TestPostgreSQLConexao(unittest.TestCase):

    def test_conexao_recusada_vira_connection_error(self):
        with patch(
            "gateway.adapters.postgresql.psycopg2.connect",
            side_effect=psycopg2.OperationalError("recusada")
        ):
            resultado = PostgreSQLAdapter().find("CLI_N")

        self.assertEqual(
            resultado.erro.codigo, ErrorCode.CONNECTION_ERROR
        )


if __name__ == "__main__":
    unittest.main()
