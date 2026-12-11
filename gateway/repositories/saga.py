import hashlib
import json

from contextlib import contextmanager
from uuid import uuid4

import psycopg2

from psycopg2.extras import Json

from gateway.adapters.exceptions import ConnectionException

from gateway.adapters.types import ErrorCode
from gateway.distribution.registry import AdapterRegistry
from gateway.services.crud import CRUDGlobalError


class SagaRepository:

    ESTADOS = {
        "INICIADA",
        "EM_EXECUCAO",
        "CONCLUIDA",
        "COMPENSANDO",
        "COMPENSADA",
        "FALHA_COMPENSACAO",
        "REJEITADA",
        "RECUPERACAO_PENDENTE"
    }

    def __init__(self, registry=None):

        self.registry = (
            registry if registry is not None
            else AdapterRegistry()
        )

        self.adapter = self.registry.obter_adapter(
            "postgresql"
        )

    @staticmethod
    def calcular_hash(solicitacao):

        conteudo = json.dumps(
            solicitacao,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False
        )

        return hashlib.sha256(
            conteudo.encode("utf-8")
        ).hexdigest()

    @contextmanager
    def _cursor(self):

        try:

            with self.adapter._cursor() as cursor:
                yield cursor

        except CRUDGlobalError:
            raise

        except (ConnectionException, psycopg2.OperationalError) as erro:

            raise CRUDGlobalError(
                ErrorCode.CONNECTION_ERROR,
                "PostgreSQL indisponivel para a Saga."
            ) from erro

        except Exception as erro:

            raise CRUDGlobalError(
                ErrorCode.DATABASE_ERROR,
                "Falha na persistencia da Saga."
            ) from erro

    def criar_ou_obter(self, chave, solicitacao):

        if (
            not isinstance(chave, str)
            or not chave.strip()
            or len(chave) > 128
        ):

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Chave de idempotencia invalida."
            )

        hash_requisicao = self.calcular_hash(
            solicitacao
        )

        id_saga = str(uuid4())

        with self._cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO saga (
                    id_saga,
                    chave_idempotencia,
                    hash_requisicao,
                    id_cliente,
                    solicitacao
                )
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (chave_idempotencia)
                DO NOTHING
                RETURNING *
                """,
                (
                    id_saga,
                    chave,
                    hash_requisicao,
                    solicitacao["id_cliente"],
                    Json(solicitacao)
                )
            )

            registro = cursor.fetchone()

            if registro is not None:
                return dict(registro), True

            cursor.execute(
                """
                SELECT *
                FROM saga
                WHERE chave_idempotencia = %s
                """,
                (chave,)
            )

            registro = cursor.fetchone()

            if registro is None:

                raise CRUDGlobalError(
                    ErrorCode.DATABASE_ERROR,
                    "Saga existente nao localizada."
                )

            if registro["hash_requisicao"] != hash_requisicao:

                raise CRUDGlobalError(
                    ErrorCode.DUPLICATE_KEY,
                    "Chave de idempotencia ja utilizada "
                    "com outra solicitacao."
                )

            return dict(registro), False

    def buscar(self, id_saga):

        with self._cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM saga
                WHERE id_saga = %s
                """,
                (str(id_saga),)
            )

            registro = cursor.fetchone()

            if registro is None:

                raise CRUDGlobalError(
                    ErrorCode.RECORD_NOT_FOUND,
                    "Saga nao encontrada."
                )

            return dict(registro)

    def listar(self, estado=None, limite=100):

        if type(limite) is not int or not 1 <= limite <= 1000:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Limite de consulta invalido."
            )

        if estado is not None and estado not in self.ESTADOS:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Estado da Saga invalido."
            )

        with self._cursor() as cursor:

            if estado is None:

                cursor.execute(
                    """
                    SELECT *
                    FROM saga
                    ORDER BY criado_em DESC, id_saga
                    LIMIT %s
                    """,
                    (limite,)
                )

            else:

                cursor.execute(
                    """
                    SELECT *
                    FROM saga
                    WHERE estado = %s
                    ORDER BY criado_em DESC, id_saga
                    LIMIT %s
                    """,
                    (estado, limite)
                )

            return [
                dict(registro)
                for registro in cursor.fetchall()
            ]

    def salvar_plano(
        self,
        id_saga,
        id_pedido,
        regiao,
        valor_total,
        plano
    ):

        with self._cursor() as cursor:

            cursor.execute(
                """
                UPDATE saga
                SET id_pedido = %s,
                    regiao = %s,
                    valor_total = %s,
                    plano = %s,
                    atualizado_em = NOW()
                WHERE id_saga = %s
                  AND estado = 'INICIADA'
                  AND plano IS NULL
                RETURNING *
                """,
                (
                    id_pedido,
                    regiao,
                    valor_total,
                    Json(plano),
                    str(id_saga)
                )
            )

            registro = cursor.fetchone()

            if registro is None:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Nao foi possivel salvar o plano da Saga."
                )

            return dict(registro)

    def atualizar_estado(
        self,
        id_saga,
        estado,
        estado_anterior,
        erro=None,
        resultado=None
    ):

        if (
            estado not in self.ESTADOS
            or estado_anterior not in self.ESTADOS
        ):

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Estado da Saga invalido."
            )

        with self._cursor() as cursor:

            cursor.execute(
                """
                UPDATE saga
                SET estado = %s,
                    erro = %s,
                    resultado = COALESCE(%s, resultado),
                    atualizado_em = NOW()
                WHERE id_saga = %s
                  AND estado = %s
                RETURNING *
                """,
                (
                    estado,
                    erro,
                    Json(resultado)
                    if resultado is not None
                    else None,
                    str(id_saga),
                    estado_anterior
                )
            )

            registro = cursor.fetchone()

            if registro is None:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Saga inexistente ou estado alterado."
                )

            return dict(registro)

    def registrar_etapa(
        self,
        id_saga,
        operacao,
        sgbd,
        estado,
        fragmento=None,
        dados=None,
        erro=None
    ):

        with self._cursor() as cursor:

            cursor.execute(
                """
                INSERT INTO saga_etapa (
                    id_saga,
                    operacao,
                    fragmento,
                    sgbd,
                    estado,
                    dados,
                    erro
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    str(id_saga),
                    operacao,
                    fragmento,
                    sgbd,
                    estado,
                    Json(dados)
                    if dados is not None
                    else None,
                    erro
                )
            )

            return dict(cursor.fetchone())

    def listar_etapas(self, id_saga):

        with self._cursor() as cursor:

            cursor.execute(
                """
                SELECT *
                FROM saga_etapa
                WHERE id_saga = %s
                ORDER BY id_etapa
                """,
                (str(id_saga),)
            )

            return [
                dict(registro)
                for registro in cursor.fetchall()
            ]

    @contextmanager
    def bloquear_execucao(self, id_saga):

        conexao = self.adapter._connect()

        try:

            conexao.autocommit = True

            with conexao.cursor() as cursor:

                cursor.execute(
                    """
                    SELECT pg_try_advisory_lock(
                        hashtextextended(%s, 0)
                    )
                    """,
                    (str(id_saga),)
                )

                adquirido = cursor.fetchone()[0]

                if not adquirido:

                    raise CRUDGlobalError(
                        ErrorCode.DUPLICATE_KEY,
                        "Saga ja esta em execucao."
                    )

                yield

        finally:

            conexao.close()
