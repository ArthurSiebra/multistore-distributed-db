from contextlib import contextmanager

import psycopg2

from psycopg2 import sql
from psycopg2.extras import RealDictCursor

from gateway.core.config import settings

from .base import DatabaseAdapter
from .types import AdapterResult, Record, Filters
from .filters import validate_filters
from .exceptions import (
    AdapterException,
    ConnectionException,
    FragmentNotFoundException,
    ValidationException,
    DuplicateKeyException,
    DatabaseException
)


CLIENTE_COLUMNS = {
    "id_cliente", "nome", "email", "telefone",
    "cidade", "estado", "regiao"
}

PEDIDO_COLUMNS = {
    "id_pedido", "data_pedido", "valor_total",
    "status", "regiao", "id_cliente"
}

ITEM_COLUMNS = {
    "id_item", "quantidade", "preco_unitario",
    "id_pedido", "id_produto"
}

PRODUTO_COLUMNS = {
    "id_produto", "nome", "categoria", "preco"
}


FRAGMENT_COLUMNS = {
    "CLI_N": CLIENTE_COLUMNS,
    "CLI_NE": CLIENTE_COLUMNS,
    "CLI_CO": CLIENTE_COLUMNS,
    "PED_N": PEDIDO_COLUMNS,
    "PED_NE": PEDIDO_COLUMNS,
    "PED_CO": PEDIDO_COLUMNS,
    "ITEM_N": ITEM_COLUMNS,
    "ITEM_NE": ITEM_COLUMNS,
    "ITEM_CO": ITEM_COLUMNS,
    "PROD_COMERCIAL": PRODUTO_COLUMNS
}


class PostgreSQLAdapter(DatabaseAdapter):

    def _connect(self):
        try:
            return psycopg2.connect(
                host=settings.POSTGRES_HOST,
                port=settings.POSTGRES_PORT,
                database=settings.POSTGRES_DB,
                user=settings.POSTGRES_USER,
                password=settings.POSTGRES_PASSWORD,
                connect_timeout=5,
                options="-c statement_timeout=10000"
            )

        except psycopg2.OperationalError as erro:
            raise ConnectionException(
                "Nao foi possivel conectar ao PostgreSQL."
            ) from erro

    @contextmanager
    def _cursor(self):
        connection = self._connect()

        try:
            with connection:
                with connection.cursor(
                    cursor_factory=RealDictCursor
                ) as cursor:
                    yield cursor
        finally:
            connection.close()

    def _validate_fragment(self, fragmento):
        if fragmento not in FRAGMENT_COLUMNS:
            raise FragmentNotFoundException(
                f"Fragmento PostgreSQL invalido: {fragmento}"
            )

        return fragmento.lower()

    def _validate_columns(self, fragmento, campos):
        self._validate_fragment(fragmento)

        permitidos = FRAGMENT_COLUMNS[fragmento]

        for campo in campos:
            if campo not in permitidos:
                raise ValidationException(
                    f"Campo invalido: {campo}"
                )

    def _build_where(self, fragmento, filtros=None, required=False):
        self._validate_fragment(fragmento)
        validate_filters(filtros, required=required)

        if not filtros:
            return sql.SQL(""), []

        self._validate_columns(fragmento, filtros.keys())

        operadores = {
            "eq": "=",
            "ne": "<>",
            "gt": ">",
            "gte": ">=",
            "lt": "<",
            "lte": "<="
        }

        condicoes = []
        parametros = []

        for campo, valor in filtros.items():
            coluna = sql.Identifier(campo)

            if not isinstance(valor, dict):
                valor = {"eq": valor}

            for operador, argumento in valor.items():

                if operador == "in":
                    if not argumento:
                        raise ValidationException(
                            "A lista do operador in nao pode ser vazia."
                        )

                    if None in argumento:
                        raise ValidationException(
                            "O operador in nao aceita valores nulos."
                        )

                    placeholders = sql.SQL(", ").join(
                        sql.Placeholder() for _ in argumento
                    )

                    condicoes.append(
                        sql.SQL("{} IN ({})").format(
                            coluna, placeholders
                        )
                    )

                    parametros.extend(argumento)

                elif argumento is None:
                    if operador == "eq":
                        condicoes.append(
                            sql.SQL("{} IS NULL").format(coluna)
                        )

                    elif operador == "ne":
                        condicoes.append(
                            sql.SQL("{} IS NOT NULL").format(coluna)
                        )

                    else:
                        raise ValidationException(
                            "Operador invalido para valor nulo."
                        )

                else:
                    condicoes.append(
                        sql.SQL("{} {} %s").format(
                            coluna,
                            sql.SQL(operadores[operador])
                        )
                    )

                    parametros.append(argumento)

        where = sql.SQL(" WHERE ") + sql.SQL(" AND ").join(
            condicoes
        )

        return where, parametros

    def _resultado(self, operacao, *args, **kwargs):
        try:
            return operacao(*args, **kwargs)

        except AdapterException as erro:
            return erro.to_result()

        except psycopg2.errors.UniqueViolation:
            return DuplicateKeyException(
                "Ja existe um registro com essa chave."
            ).to_result()

        except (psycopg2.IntegrityError, psycopg2.DataError):
            return ValidationException(
                "Dados invalidos ou violacao de integridade."
            ).to_result()

        except psycopg2.errors.QueryCanceled:
            return DatabaseException(
                "Tempo limite da consulta excedido."
            ).to_result()

        except psycopg2.OperationalError:
            return ConnectionException(
                "Falha na comunicacao com PostgreSQL."
            ).to_result()

        except psycopg2.Error:
            return DatabaseException(
                "Erro durante a operacao no PostgreSQL."
            ).to_result()

        except Exception:
            return DatabaseException(
                "Erro inesperado no adapter PostgreSQL."
            ).to_result()

    def find(
        self,
        fragmento: str,
        filtros: Filters | None = None
    ) -> AdapterResult[list[Record]]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            where, parametros = self._build_where(
                fragmento, filtros
            )

            consulta = sql.SQL(
                "SELECT * FROM {}"
            ).format(
                sql.Identifier("public", tabela)
            ) + where

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)
                dados = [dict(registro) for registro in cursor.fetchall()]

            return AdapterResult.success(
                dados=dados,
                total=len(dados)
            )

        return self._resultado(operacao)

    def insert(
        self,
        fragmento: str,
        dados: Record
    ) -> AdapterResult[Record]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            if not isinstance(dados, dict) or not dados:
                raise ValidationException(
                    "Os dados para insercao sao invalidos."
                )

            self._validate_columns(fragmento, dados.keys())

            colunas = list(dados.keys())

            nomes = sql.SQL(", ").join(
                sql.Identifier(campo) for campo in colunas
            )

            placeholders = sql.SQL(", ").join(
                sql.Placeholder() for _ in colunas
            )

            consulta = sql.SQL(
                "INSERT INTO {} ({}) VALUES ({}) RETURNING *"
            ).format(
                sql.Identifier("public", tabela),
                nomes,
                placeholders
            )

            parametros = [dados[campo] for campo in colunas]

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)
                registro = dict(cursor.fetchone())

            return AdapterResult.success(
                dados=registro,
                total=1
            )

        return self._resultado(operacao)

    def update(
        self,
        fragmento: str,
        filtros: Filters,
        dados: Record
    ) -> AdapterResult[None]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            if not isinstance(dados, dict) or not dados:
                raise ValidationException(
                    "Os dados para atualizacao sao invalidos."
                )

            self._validate_columns(fragmento, dados.keys())

            where, parametros_filtro = self._build_where(
                fragmento,
                filtros,
                required=True
            )

            atribuicoes = sql.SQL(", ").join(
                sql.SQL("{} = %s").format(
                    sql.Identifier(campo)
                )
                for campo in dados
            )

            consulta = sql.SQL(
                "UPDATE {} SET {}"
            ).format(
                sql.Identifier("public", tabela),
                atribuicoes
            ) + where

            parametros = list(dados.values()) + parametros_filtro

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)
                total = cursor.rowcount

            return AdapterResult.success(total=total)

        return self._resultado(operacao)

    def delete(
        self,
        fragmento: str,
        filtros: Filters
    ) -> AdapterResult[None]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            where, parametros = self._build_where(
                fragmento,
                filtros,
                required=True
            )

            consulta = sql.SQL(
                "DELETE FROM {}"
            ).format(
                sql.Identifier("public", tabela)
            ) + where

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)
                total = cursor.rowcount

            return AdapterResult.success(total=total)

        return self._resultado(operacao)

    def count(
        self,
        fragmento: str,
        filtros: Filters | None = None
    ) -> AdapterResult[None]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            where, parametros = self._build_where(
                fragmento, filtros
            )

            consulta = sql.SQL(
                "SELECT COUNT(*) AS total FROM {}"
            ).format(
                sql.Identifier("public", tabela)
            ) + where

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)
                total = cursor.fetchone()["total"]

            return AdapterResult.success(
                dados=None,
                total=total
            )

        return self._resultado(operacao)

    def aggregate_orders(
        self,
        fragmento: str,
        agrupamento: str = "regiao",
        filtros: Filters | None = None
    ) -> AdapterResult[list[Record]]:

        def operacao():
            tabela = self._validate_fragment(fragmento)

            self._validate_columns(
                fragmento,
                ["valor_total", "data_pedido", "regiao"]
            )

            where, parametros = self._build_where(
                fragmento, filtros
            )

            agrupamentos = {
                "regiao": sql.SQL("regiao"),
                "mes": sql.SQL(
                    "TO_CHAR(data_pedido, 'YYYY-MM')"
                )
            }

            if agrupamento == "total":

                consulta = sql.SQL(
                    """
                    SELECT
                        COALESCE(SUM(valor_total), 0) AS faturamento,
                        COUNT(*) AS quantidade_pedidos
                    FROM {}
                    """
                ).format(
                    sql.Identifier("public", tabela)
                ) + where

            elif agrupamento in agrupamentos:

                campo = agrupamentos[agrupamento]

                consulta = sql.SQL(
                    """
                    SELECT
                        {} AS grupo,
                        COALESCE(SUM(valor_total), 0) AS faturamento,
                        COUNT(*) AS quantidade_pedidos
                    FROM {}
                    """
                ).format(
                    campo,
                    sql.Identifier("public", tabela)
                ) + where + sql.SQL(
                    " GROUP BY 1 ORDER BY 1"
                )

            else:
                raise ValidationException(
                    "Agrupamento invalido."
                )

            with self._cursor() as cursor:
                cursor.execute(consulta, parametros)

                dados = [
                    dict(registro)
                    for registro in cursor.fetchall()
                ]

            return AdapterResult.success(
                dados=dados,
                total=len(dados)
            )

        return self._resultado(operacao)

    def aggregate_sales(
        self,
        fragmento: str,
        filtros: Filters | None = None
    ) -> AdapterResult[list[Record]]:

        def operacao():

            tabela = self._validate_fragment(fragmento)

            self._validate_columns(
                fragmento,
                [
                    "id_produto",
                    "quantidade",
                    "preco_unitario"
                ]
            )

            where, parametros = self._build_where(
                fragmento,
                filtros
            )

            consulta = sql.SQL(
                """
                SELECT
                    id_produto,
                    SUM(quantidade) AS unidades_vendidas,
                    COUNT(*) AS quantidade_itens,
                    SUM(
                        quantidade * preco_unitario
                    ) AS faturamento
                FROM {}
                """
            ).format(
                sql.Identifier("public", tabela)
            ) + where + sql.SQL(
                " GROUP BY id_produto ORDER BY id_produto"
            )

            with self._cursor() as cursor:

                cursor.execute(
                    consulta,
                    parametros
                )

                dados = [
                    dict(registro)
                    for registro in cursor.fetchall()
                ]

            return AdapterResult.success(
                dados=dados,
                total=len(dados)
            )

        return self._resultado(operacao)
