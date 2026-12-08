from gateway.repositories.retry import retry_deadlock

import hashlib
import json

from gateway.adapters.types import ErrorCode
from gateway.distribution.registry import AdapterRegistry
from gateway.services.crud import CRUDGlobalError


class EstoqueRepository:

    def __init__(self, registry=None):

        self.registry = (
            registry if registry is not None
            else AdapterRegistry()
        )

        self.adapter = self.registry.obter_adapter(
            "mysql"
        )

    @staticmethod
    def _hash_produtos(produtos):

        dados = json.dumps(
            sorted(produtos.items()),
            separators=(",", ":")
        )

        return hashlib.sha256(
            dados.encode("utf-8")
        ).hexdigest()

    def _bloquear_controle(
        self,
        cursor,
        id_saga
    ):

        cursor.execute(
            """
            INSERT INTO saga_controle_estoque (
                id_saga,
                estado
            )
            VALUES (%s, 'INICIADA')
            ON DUPLICATE KEY UPDATE
                id_saga = id_saga
            """,
            (id_saga,)
        )

        cursor.execute(
            """
            SELECT *
            FROM saga_controle_estoque
            WHERE id_saga = %s
            FOR UPDATE
            """,
            (id_saga,)
        )

        return cursor.fetchone()

    @retry_deadlock
    def reservar(self, id_saga, itens):

        id_saga = str(id_saga)

        produtos = {}

        for item in itens:

            identificador = item["id_produto"]
            quantidade = item["quantidade"]

            if (
                type(identificador) is not int
                or identificador <= 0
                or type(quantidade) is not int
                or quantidade <= 0
            ):

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Produto ou quantidade invalida."
                )

            produtos[identificador] = (
                produtos.get(identificador, 0)
                + quantidade
            )

            if produtos[identificador] > 2147483647:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Quantidade excede o limite permitido."
                )

        if not produtos:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Nenhum produto para reservar."
            )

        hash_itens = self._hash_produtos(produtos)

        with self.adapter._transacao(
            isolamento="READ COMMITTED"
        ) as cursor:

            controle = self._bloquear_controle(
                cursor, id_saga
            )

            if controle["estado"] == "COMPENSADA":

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Saga ja compensada."
                )

            if controle["estado"] == "RESERVADA":

                if controle["hash_itens"] != hash_itens:

                    raise CRUDGlobalError(
                        ErrorCode.VALIDATION_ERROR,
                        "Conjunto de produtos incompativel."
                    )

                cursor.execute(
                    """
                    SELECT *
                    FROM saga_reserva_estoque
                    WHERE id_saga = %s
                    ORDER BY id_produto
                    """,
                    (id_saga,)
                )

                return cursor.fetchall()

            for id_produto, quantidade in sorted(
                produtos.items()
            ):

                cursor.execute(
                    """
                    UPDATE PROD_OPERACIONAL
                    SET estoque = estoque - %s
                    WHERE id_produto = %s
                      AND estoque >= %s
                    """,
                    (
                        quantidade,
                        id_produto,
                        quantidade
                    )
                )

                if cursor.rowcount != 1:

                    raise CRUDGlobalError(
                        ErrorCode.VALIDATION_ERROR,
                        f"Estoque insuficiente ou "
                        f"produto inexistente: {id_produto}"
                    )

                cursor.execute(
                    """
                    INSERT INTO saga_reserva_estoque (
                        id_saga,
                        id_produto,
                        quantidade,
                        estado
                    )
                    VALUES (%s, %s, %s, 'RESERVADA')
                    """,
                    (
                        id_saga,
                        id_produto,
                        quantidade
                    )
                )

            cursor.execute(
                """
                UPDATE saga_controle_estoque
                SET estado = 'RESERVADA',
                    hash_itens = %s
                WHERE id_saga = %s
                """,
                (hash_itens, id_saga)
            )

        return self.consultar_reservas(id_saga)

    def consultar_reservas(self, id_saga):

        with self.adapter._transacao(
            isolamento="READ COMMITTED"
        ) as cursor:

            cursor.execute(
                """
                SELECT *
                FROM saga_reserva_estoque
                WHERE id_saga = %s
                ORDER BY id_produto
                """,
                (str(id_saga),)
            )

            return cursor.fetchall()

    @retry_deadlock
    def compensar(self, id_saga):

        id_saga = str(id_saga)

        with self.adapter._transacao(
            isolamento="READ COMMITTED"
        ) as cursor:

            self._bloquear_controle(
                cursor, id_saga
            )

            cursor.execute(
                """
                SELECT *
                FROM saga_reserva_estoque
                WHERE id_saga = %s
                ORDER BY id_produto
                FOR UPDATE
                """,
                (id_saga,)
            )

            reservas = cursor.fetchall()

            for reserva in reservas:

                if reserva["estado"] == "COMPENSADA":
                    continue

                cursor.execute(
                    """
                    UPDATE PROD_OPERACIONAL
                    SET estoque = estoque + %s
                    WHERE id_produto = %s
                    """,
                    (
                        reserva["quantidade"],
                        reserva["id_produto"]
                    )
                )

                if cursor.rowcount != 1:

                    raise CRUDGlobalError(
                        ErrorCode.PARTIAL_FAILURE,
                        "Nao foi possivel restaurar "
                        "o estoque do produto."
                    )

                cursor.execute(
                    """
                    UPDATE saga_reserva_estoque
                    SET estado = 'COMPENSADA',
                        compensado_em = CURRENT_TIMESTAMP(6)
                    WHERE id_saga = %s
                      AND id_produto = %s
                      AND estado = 'RESERVADA'
                    """,
                    (
                        id_saga,
                        reserva["id_produto"]
                    )
                )

                if cursor.rowcount != 1:

                    raise CRUDGlobalError(
                        ErrorCode.PARTIAL_FAILURE,
                        "Falha ao registrar compensacao."
                    )

            cursor.execute(
                """
                UPDATE saga_controle_estoque
                SET estado = 'COMPENSADA'
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

        return self.consultar_reservas(id_saga)
