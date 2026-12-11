import psycopg2

from gateway.adapters.exceptions import ConnectionException
from gateway.adapters.types import ErrorCode
from gateway.distribution.registry import AdapterRegistry
from gateway.services.crud import CRUDGlobalError


ID_MINIMO_SAGA = 1000000000000


class IdentificadorService:

    SEQUENCIAS = {
        "Pedido": "saga_pedido_id_seq",
        "Item_Pedido": "saga_item_id_seq"
    }

    def __init__(self, registry=None):

        self.registry = (
            registry if registry is not None
            else AdapterRegistry()
        )

    def gerar(self, entidade):

        sequencia = self.SEQUENCIAS.get(entidade)

        if sequencia is None:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Entidade nao suporta geracao "
                "de identificador comercial."
            )

        adapter = self.registry.obter_adapter(
            "postgresql"
        )

        try:

            with adapter._cursor() as cursor:

                cursor.execute(
                    "SELECT nextval(%s::regclass) AS identificador",
                    (sequencia,)
                )

                registro = cursor.fetchone()

            return registro["identificador"]

        except (ConnectionException, psycopg2.OperationalError) as erro:

            raise CRUDGlobalError(
                ErrorCode.CONNECTION_ERROR,
                "PostgreSQL indisponivel para gerar identificador."
            ) from erro

        except Exception as erro:

            raise CRUDGlobalError(
                ErrorCode.DATABASE_ERROR,
                "Falha ao gerar identificador global."
            ) from erro
