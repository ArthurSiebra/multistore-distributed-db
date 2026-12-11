from uuid import uuid4

from gateway.repositories.estoque import EstoqueRepository
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


repo = EstoqueRepository()

PRODUTO_A = 270001
PRODUTO_B = 270002

sagas = [str(uuid4()) for _ in range(4)]
produtos_criados = []


def consultar_estoque(id_produto):

    with repo.adapter._transacao() as cursor:

        cursor.execute(
            """
            SELECT estoque
            FROM PROD_OPERACIONAL
            WHERE id_produto = %s
            """,
            (id_produto,)
        )

        return cursor.fetchone()["estoque"]


def verificar_estoque(id_produto, esperado):

    atual = consultar_estoque(id_produto)

    assert atual == esperado, (
        f"Produto {id_produto}: "
        f"esperado={esperado}, atual={atual}"
    )


def esperar_rejeicao(operacao):

    try:

        operacao()

    except CRUDGlobalError as erro:

        assert erro.codigo == ErrorCode.VALIDATION_ERROR

        return

    raise AssertionError(
        "A operacao deveria ser rejeitada."
    )


try:

    # Criar produtos operacionais temporarios

    with repo.adapter._transacao() as cursor:

        for id_produto, estoque in [
            (PRODUTO_A, 10),
            (PRODUTO_B, 5)
        ]:

            cursor.execute(
                """
                INSERT INTO PROD_OPERACIONAL (
                    id_produto,
                    descricao,
                    estoque
                )
                VALUES (%s, %s, %s)
                """,
                (
                    id_produto,
                    "Produto temporario - teste Saga",
                    estoque
                )
            )

    produtos_criados = [PRODUTO_A, PRODUTO_B]

    print("[OK] Produtos temporarios criados.")

    # TESTE 1 - Reserva simples

    itens = [
        {"id_produto": PRODUTO_A, "quantidade": 3}
    ]

    repo.reservar(sagas[0], itens)

    verificar_estoque(PRODUTO_A, 7)

    print("[OK] Teste 1: reserva simples (10 -> 7).")

    # TESTE 2 - Idempotencia da reserva

    repo.reservar(sagas[0], itens)

    verificar_estoque(PRODUTO_A, 7)

    assert len(
        repo.consultar_reservas(sagas[0])
    ) == 1

    print("[OK] Teste 2: reserva repetida (7 -> 7).")

    # TESTE 3 - Estoque insuficiente

    esperar_rejeicao(
        lambda: repo.reservar(
            sagas[1],
            [
                {
                    "id_produto": PRODUTO_A,
                    "quantidade": 8
                }
            ]
        )
    )

    verificar_estoque(PRODUTO_A, 7)

    assert repo.consultar_reservas(sagas[1]) == []

    print("[OK] Teste 3: estoque insuficiente rejeitado.")

    # TESTE 4 - Multiplos produtos

    repo.reservar(
        sagas[2],
        [
            {"id_produto": PRODUTO_A, "quantidade": 2},
            {"id_produto": PRODUTO_B, "quantidade": 2}
        ]
    )

    verificar_estoque(PRODUTO_A, 5)
    verificar_estoque(PRODUTO_B, 3)

    assert len(
        repo.consultar_reservas(sagas[2])
    ) == 2

    print("[OK] Teste 4: reserva de multiplos produtos.")

    # TESTE 5 - Rollback de reserva parcial

    esperar_rejeicao(
        lambda: repo.reservar(
            sagas[3],
            [
                {
                    "id_produto": PRODUTO_A,
                    "quantidade": 2
                },
                {
                    "id_produto": PRODUTO_B,
                    "quantidade": 4
                }
            ]
        )
    )

    verificar_estoque(PRODUTO_A, 5)
    verificar_estoque(PRODUTO_B, 3)

    assert repo.consultar_reservas(sagas[3]) == []

    print("[OK] Teste 5: rollback integral confirmado.")

    # TESTE 6 - Compensacao

    repo.compensar(sagas[2])

    verificar_estoque(PRODUTO_A, 7)
    verificar_estoque(PRODUTO_B, 5)

    repo.compensar(sagas[0])

    verificar_estoque(PRODUTO_A, 10)
    verificar_estoque(PRODUTO_B, 5)

    reservas = repo.consultar_reservas(sagas[2])

    assert all(
        reserva["estado"] == "COMPENSADA"
        for reserva in reservas
    )

    print("[OK] Teste 6: estoque original restaurado.")

    # TESTE 7 - Idempotencia da compensacao

    repo.compensar(sagas[0])
    repo.compensar(sagas[2])

    verificar_estoque(PRODUTO_A, 10)
    verificar_estoque(PRODUTO_B, 5)

    print("[OK] Teste 7: compensacao repetida.")

    print("\nEstoque final:")
    print("Produto A:", consultar_estoque(PRODUTO_A))
    print("Produto B:", consultar_estoque(PRODUTO_B))

    print("\n7/7 testes aprovados.")

finally:

    with repo.adapter._transacao() as cursor:

        for id_saga in sagas:

            cursor.execute(
                """
                DELETE FROM saga_reserva_estoque
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

        for id_saga in sagas:

            cursor.execute(
                """
                DELETE FROM saga_controle_estoque
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

        for id_produto in produtos_criados:

            cursor.execute(
                """
                DELETE FROM PROD_OPERACIONAL
                WHERE id_produto = %s
                """,
                (id_produto,)
            )

    print("[OK] Registros temporarios removidos.")
