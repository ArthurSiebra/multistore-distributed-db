import os
import unittest
from decimal import Decimal
from uuid import uuid4

from gateway.adapters.postgresql import PostgreSQLAdapter
from gateway.adapters.types import ErrorCode


@unittest.skipUnless(
    os.getenv("RUN_POSTGRES_INTEGRATION") == "1",
    "Testes de integracao PostgreSQL desabilitados."
)
class TestPostgreSQLAdapter(unittest.TestCase):

    def setUp(self):
        self.adapter = PostgreSQLAdapter()
        self.fragmento = "PROD_COMERCIAL"

        self.id_produto = uuid4().int % (2**63 - 1)

        self.produto = {
            "id_produto": self.id_produto,
            "nome": "Produto de teste",
            "categoria": "Teste",
            "preco": Decimal("150.00")
        }

        self.filtro = {
            "id_produto": self.id_produto
        }

        resultado = self.adapter.count(
            self.fragmento, self.filtro
        )

        self.assertTrue(resultado.sucesso, resultado.erro)
        self.assertEqual(resultado.total, 0)

        self.addCleanup(self._limpar)

    def _limpar(self):
        resultado = self.adapter.delete(
            self.fragmento, self.filtro
        )
        self.assertTrue(resultado.sucesso, resultado.erro)

    def _inserir(self):
        resultado = self.adapter.insert(
            self.fragmento, self.produto
        )

        self.assertTrue(resultado.sucesso, resultado.erro)
        self.assertEqual(resultado.total, 1)

        return resultado

    def test_insert(self):
        resultado = self._inserir()

        self.assertEqual(
            resultado.dados["id_produto"],
            self.id_produto
        )

    def test_find(self):
        self._inserir()

        resultado = self.adapter.find(
            self.fragmento, self.filtro
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)
        self.assertEqual(
            resultado.dados[0]["nome"],
            self.produto["nome"]
        )

    def test_update(self):
        self._inserir()

        resultado = self.adapter.update(
            self.fragmento,
            self.filtro,
            {"preco": Decimal("250.00")}
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)

        consulta = self.adapter.find(
            self.fragmento, self.filtro
        )

        self.assertTrue(consulta.sucesso)
        self.assertEqual(
            consulta.dados[0]["preco"],
            Decimal("250.00")
        )

    def test_delete(self):
        self._inserir()

        resultado = self.adapter.delete(
            self.fragmento, self.filtro
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)

        consulta = self.adapter.count(
            self.fragmento, self.filtro
        )

        self.assertTrue(consulta.sucesso)
        self.assertEqual(consulta.total, 0)

    def test_count(self):
        self._inserir()

        resultado = self.adapter.count(
            self.fragmento, self.filtro
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)

    def test_filtros_comparacao(self):
        self._inserir()

        resultado = self.adapter.find(
            self.fragmento,
            {
                "id_produto": self.id_produto,
                "preco": {
                    "gte": 100,
                    "lte": 200
                }
            }
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)

    def test_filtro_in(self):
        self._inserir()

        resultado = self.adapter.find(
            self.fragmento,
            {
                "id_produto": {
                    "in": [self.id_produto]
                }
            }
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 1)

    def test_chave_duplicada(self):
        self._inserir()

        resultado = self.adapter.insert(
            self.fragmento, self.produto
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.DUPLICATE_KEY
        )

    def test_fragmento_invalido(self):
        resultado = self.adapter.find(
            "FRAGMENTO_INEXISTENTE"
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.FRAGMENT_NOT_FOUND
        )

    def test_coluna_invalida(self):
        resultado = self.adapter.find(
            self.fragmento,
            {"coluna_inexistente": 1}
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_update_sem_filtro(self):
        resultado = self.adapter.update(
            self.fragmento,
            {},
            {"preco": 100}
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_delete_sem_filtro(self):
        resultado = self.adapter.delete(
            self.fragmento, {}
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.VALIDATION_ERROR
        )

    def test_sql_injection(self):
        self._inserir()

        resultado = self.adapter.find(
            self.fragmento,
            {
                "id_produto": self.id_produto,
                "nome": "' OR 1=1 --"
            }
        )

        self.assertTrue(resultado.sucesso)
        self.assertEqual(resultado.total, 0)

    def test_rollback(self):
        self._inserir()

        resultado = self.adapter.update(
            self.fragmento,
            self.filtro,
            {"preco": -100}
        )

        self.assertFalse(resultado.sucesso)
        self.assertEqual(
            resultado.erro.codigo,
            ErrorCode.VALIDATION_ERROR
        )

        consulta = self.adapter.find(
            self.fragmento, self.filtro
        )

        self.assertTrue(consulta.sucesso)
        self.assertEqual(
            consulta.dados[0]["preco"],
            Decimal("150.00")
        )


if __name__ == "__main__":
    unittest.main()
