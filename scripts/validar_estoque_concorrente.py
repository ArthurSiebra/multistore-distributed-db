from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from gateway.repositories.estoque import EstoqueRepository
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


repo = EstoqueRepository()

PRODUTO = 270003

sagas = [str(uuid4()) for _ in range(10)]
saga_extra = str(uuid4())
saga_compensada = str(uuid4())

todas_sagas = sagas + [
    saga_extra,
    saga_compensada
]

barreira = Barrier(10, timeout=30)
produto_criado = False

itens = [
    {"id_produto": PRODUTO, "quantidade": 3}
]


def estoque():

    with repo.adapter._transacao() as cursor:

        cursor.execute(
            """
            SELECT estoque
            FROM PROD_OPERACIONAL
            WHERE id_produto = %s
            """,
            (PRODUTO,)
        )

        return cursor.fetchone()["estoque"]


def tentar_reserva(id_saga):

    repositorio = EstoqueRepository()

    barreira.wait()

    try:

        repositorio.reservar(id_saga, itens)

        return id_saga, True

    except CRUDGlobalError as erro:

        if erro.codigo != ErrorCode.VALIDATION_ERROR:
            raise

        return id_saga, False


def esperar_rejeicao(operacao):

    try:
        operacao()

    except CRUDGlobalError as erro:

        assert erro.codigo == ErrorCode.VALIDATION_ERROR
        return

    raise AssertionError(
        "Operacao deveria ser rejeitada."
    )


try:

    with repo.adapter._transacao() as cursor:

        cursor.execute(
            """
            INSERT INTO PROD_OPERACIONAL (
                id_produto,
                descricao,
                estoque
            )
            VALUES (%s, %s, 10)
            """,
            (PRODUTO, "Teste concorrente Saga")
        )

    produto_criado = True

    with ThreadPoolExecutor(max_workers=10) as executor:

        resultados = list(
            executor.map(tentar_reserva, sagas)
        )

    aprovadas = [
        id_saga
        for id_saga, sucesso in resultados
        if sucesso
    ]

    rejeitadas = [
        id_saga
        for id_saga, sucesso in resultados
        if not sucesso
    ]

    assert len(aprovadas) == 3
    assert len(rejeitadas) == 7
    assert estoque() == 1

    print("[OK] Reservas aprovadas:", len(aprovadas))
    print("[OK] Reservas rejeitadas:", len(rejeitadas))
    print("[OK] Estoque restante:", estoque())

    for id_saga in aprovadas:

        repo.compensar(id_saga)

    assert estoque() == 10

    print("[OK] Estoque restaurado: 10")

    # Mesma Saga executada simultaneamente

    def repetir(_):

        return EstoqueRepository().reservar(
            saga_extra,
            itens
        )

    with ThreadPoolExecutor(max_workers=10) as executor:

        resultados = list(
            executor.map(repetir, range(10))
        )

    assert len(resultados) == 10
    assert estoque() == 7
    assert len(repo.consultar_reservas(saga_extra)) == 1

    print("[OK] 10 repeticoes: apenas um desconto.")

    # Alteracao do conjunto de produtos

    esperar_rejeicao(
        lambda: repo.reservar(
            saga_extra,
            [
                {
                    "id_produto": PRODUTO,
                    "quantidade": 2
                }
            ]
        )
    )

    assert estoque() == 7

    print("[OK] Alteracao da reserva bloqueada.")

    # Compensacoes simultaneas

    def compensar(_):

        return EstoqueRepository().compensar(
            saga_extra
        )

    with ThreadPoolExecutor(max_workers=10) as executor:

        list(executor.map(compensar, range(10)))

    assert estoque() == 10

    print("[OK] 10 compensacoes: apenas uma devolucao.")

    # Reserva atrasada apos compensacao

    esperar_rejeicao(
        lambda: repo.reservar(
            saga_extra,
            itens
        )
    )

    assert estoque() == 10

    print("[OK] Reserva apos compensacao bloqueada.")

    # Compensacao antes de qualquer reserva

    repo.compensar(saga_compensada)

    esperar_rejeicao(
        lambda: repo.reservar(
            saga_compensada,
            itens
        )
    )

    assert estoque() == 10

    print("[OK] Reserva tardia bloqueada.")
    print("\nTodos os testes concorrentes passaram.")

finally:

    with repo.adapter._transacao() as cursor:

        for id_saga in todas_sagas:

            cursor.execute(
                """
                DELETE FROM saga_reserva_estoque
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

            cursor.execute(
                """
                DELETE FROM saga_controle_estoque
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

        if produto_criado:

            cursor.execute(
                """
                DELETE FROM PROD_OPERACIONAL
                WHERE id_produto = %s
                """,
                (PRODUTO,)
            )

    print("[OK] Registros temporarios removidos.")
