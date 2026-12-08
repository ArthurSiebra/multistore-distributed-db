from copy import deepcopy
from datetime import datetime
from uuid import uuid4

from gateway.repositories.pedido import PedidoRepository
from gateway.services.identificadores import IdentificadorService
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode

repo = PedidoRepository()
ids = IdentificadorService()

REGIOES = [
    ("Norte", "PA"),
    ("Nordeste", "CE"),
    ("Centro-Oeste", "GO"),
    ("Sudeste", "SP"),
    ("Sul", "PR")
]


def rejeitar(funcao, codigo=None):

    try:
        funcao()

    except CRUDGlobalError as erro:

        if codigo is not None:
            assert erro.codigo == codigo, erro

    else:
        raise AssertionError(
            "Operacao deveria ser rejeitada."
        )


def testar_regiao(regiao, estado, indice):

    rota = repo._resolver_fragmentos(regiao)
    sgbd = rota["sgbd"]

    cliente = repo._tabela(
        sgbd, rota["cliente"]
    )

    pedido = repo._tabela(
        sgbd, rota["pedido"]
    )

    item = repo._tabela(
        sgbd, rota["item"]
    )

    id_cliente = 271000 + indice
    id_produto = 272000 + indice

    id_pedido = ids.gerar("Pedido")
    id_item = ids.gerar("Item_Pedido")

    saga = str(uuid4())
    saga_bloqueada = str(uuid4())
    saga_sem_cliente = str(uuid4())

    sagas = [
        saga,
        saga_bloqueada,
        saga_sem_cliente
    ]

    cliente_criado = False
    produto_criado = False

    plano = {
        "pedido": {
            "id_pedido": id_pedido,
            "id_cliente": id_cliente,
            "data_pedido": datetime.now().isoformat(
                timespec="seconds"
            ),
            "valor_total": "150.00",
            "status": "Confirmado",
            "regiao": regiao
        },
        "itens": [
            {
                "id_item": id_item,
                "id_pedido": id_pedido,
                "id_produto": id_produto,
                "quantidade": 2,
                "preco_unitario": "75.00"
            }
        ]
    }

    def contar(tabela):

        with repo._transacao(sgbd) as cursor:

            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM {tabela}
                WHERE id_pedido = %s
                """,
                (id_pedido,)
            )

            return cursor.fetchone()["total"]

    print(f"\n=== {regiao} | {sgbd} ===")

    try:

        # Criar cliente temporario.

        with repo._transacao(sgbd) as cursor:

            cursor.execute(
                f"""
                INSERT INTO {cliente} (
                    id_cliente, nome, email,
                    cidade, estado, regiao
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    id_cliente,
                    "Cliente Teste Saga",
                    f"saga-{uuid4().hex}@teste.local",
                    "Cidade Teste",
                    estado,
                    regiao
                )
            )

        cliente_criado = True

        # Produto operacional temporario.
        # Necessario para a FK dos itens MySQL.

        with repo._transacao("mysql") as cursor:

            cursor.execute(
                """
                INSERT INTO PROD_OPERACIONAL (
                    id_produto, descricao, estoque
                )
                VALUES (%s, %s, %s)
                """,
                (
                    id_produto,
                    "Produto Teste Saga",
                    10
                )
            )

        produto_criado = True

        # TESTE 1: Criacao atomica.

        resultado = repo.criar(saga, plano)

        assert resultado["estado"] == "EXECUTADA"
        assert contar(pedido) == 1
        assert contar(item) == 1

        print("[OK] Criacao atomica.")

        # TESTE 2: Repeticao idempotente.

        resultado = repo.criar(saga, plano)

        assert resultado["estado"] == "EXECUTADA"
        assert contar(pedido) == 1
        assert contar(item) == 1

        print("[OK] Repeticao sem duplicidade.")

        # TESTE 3: Plano incompatível.

        alterado = deepcopy(plano)
        alterado["itens"][0]["quantidade"] = 3
        alterado["pedido"]["valor_total"] = "225.00"

        rejeitar(
            lambda: repo.criar(saga, alterado),
            ErrorCode.VALIDATION_ERROR
        )

        assert contar(pedido) == 1
        assert contar(item) == 1

        print("[OK] Plano incompativel rejeitado.")

        # TESTE 4: Consulta ao diario.

        registro = repo.consultar_operacao(
            saga, regiao
        )

        assert registro["estado"] == "EXECUTADA"
        assert registro["id_pedido"] == id_pedido

        print("[OK] Diario regional persistido.")

        # TESTE 5: Compensacao integral.

        resultado = repo.compensar(saga, plano)

        assert resultado["estado"] == "COMPENSADA"
        assert contar(pedido) == 0
        assert contar(item) == 0

        print("[OK] Compensacao integral.")

        # TESTE 6: Compensacao repetida.

        resultado = repo.compensar(saga, plano)

        assert resultado["estado"] == "COMPENSADA"
        assert contar(pedido) == 0
        assert contar(item) == 0

        print("[OK] Compensacao idempotente.")

        # TESTE 7: Bloquear recriacao.

        rejeitar(
            lambda: repo.criar(saga, plano),
            ErrorCode.VALIDATION_ERROR
        )

        assert contar(pedido) == 0

        print("[OK] Recriacao bloqueada.")

        # TESTE 8: Compensar antes de criar.

        resultado = repo.compensar(
            saga_bloqueada, plano
        )

        assert resultado["estado"] == "COMPENSADA"

        rejeitar(
            lambda: repo.criar(
                saga_bloqueada, plano
            ),
            ErrorCode.VALIDATION_ERROR
        )

        assert contar(pedido) == 0
        assert contar(item) == 0

        print("[OK] Criacao tardia bloqueada.")

        # TESTE 9: Cliente inexistente.

        sem_cliente = deepcopy(plano)

        with repo._transacao(sgbd) as cursor:

            cursor.execute(
                f"""
                SELECT id_cliente
                FROM {cliente}
                WHERE id_cliente = %s
                """,
                (9223372036854775807,)
            )

            assert cursor.fetchone() is None

        sem_cliente["pedido"]["id_cliente"] = (
            9223372036854775807
        )

        rejeitar(
            lambda: repo.criar(
                saga_sem_cliente, sem_cliente
            ),
            ErrorCode.RECORD_NOT_FOUND
        )

        assert repo.consultar_operacao(
            saga_sem_cliente, regiao
        ) is None

        assert contar(pedido) == 0
        assert contar(item) == 0

        print("[OK] Cliente inexistente e rollback.")

        print(f"[SUCESSO] {regiao}: 9/9 testes.")

    finally:

        # Remover exclusivamente os dados do teste.

        with repo._transacao(sgbd) as cursor:

            cursor.execute(
                f"""
                DELETE FROM {item}
                WHERE id_item = %s
                  AND id_pedido = %s
                """,
                (id_item, id_pedido)
            )

            cursor.execute(
                f"""
                DELETE FROM {pedido}
                WHERE id_pedido = %s
                  AND id_cliente = %s
                """,
                (id_pedido, id_cliente)
            )

            for identificador in sagas:

                cursor.execute(
                    """
                    DELETE FROM saga_operacao
                    WHERE id_saga = %s
                      AND operacao = %s
                    """,
                    (
                        identificador,
                        repo.OPERACAO
                    )
                )

            if cliente_criado:

                cursor.execute(
                    f"""
                    DELETE FROM {cliente}
                    WHERE id_cliente = %s
                    """,
                    (id_cliente,)
                )

        if produto_criado:

            with repo._transacao("mysql") as cursor:

                cursor.execute(
                    """
                    DELETE FROM PROD_OPERACIONAL
                    WHERE id_produto = %s
                    """,
                    (id_produto,)
                )

        print("[OK] Limpeza dos dados temporarios.")


if __name__ == "__main__":

    for indice, (regiao, estado) in enumerate(
        REGIOES, start=1
    ):

        testar_regiao(
            regiao, estado, indice
        )

    print("\n" + "=" * 50)
    print("TOTAL: 45/45 TESTES APROVADOS")
    print("=" * 50)
