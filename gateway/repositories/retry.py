import logging
import random
import time

from functools import wraps

from mysql.connector import Error

from gateway.adapters.types import ErrorCode
from gateway.services.crud import CRUDGlobalError


logger = logging.getLogger(
    "multistore.saga"
)


def retry_deadlock(funcao):

    @wraps(funcao)
    def executar(*args, **kwargs):

        max_tentativas = 5

        for tentativa in range(1, max_tentativas + 1):

            try:

                return funcao(*args, **kwargs)

            except Error as erro:

                # 1213: transacao abortada por deadlock

                if erro.errno != 1213:
                    raise

                if tentativa == max_tentativas:

                    raise CRUDGlobalError(
                        ErrorCode.DATABASE_ERROR,
                        "Limite de tentativas por "
                        "deadlock excedido."
                    ) from erro

                atraso = 0.05 * (
                    2 ** (tentativa - 1)
                )

                atraso += random.uniform(
                    0,
                    atraso * 0.5
                )

                logger.warning(
                    "DEADLOCK | operacao=%s | "
                    "tentativa=%s | espera_ms=%.2f",
                    funcao.__name__,
                    tentativa,
                    atraso * 1000
                )

                time.sleep(atraso)

    return executar
