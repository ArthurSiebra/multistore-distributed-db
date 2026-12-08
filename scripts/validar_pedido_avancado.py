from copy import deepcopy
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from psycopg2.errors import UniqueViolation
from mysql.connector.errors import IntegrityError

from gateway.repositories.pedido import PedidoRepository
from gateway.services.identificadores import IdentificadorService
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


def testar(regiao, estado, indice):

    repo = PedidoRepository()
    ids = IdentificadorService()

    rota = repo._resolver_fragmentos(regiao)
    sgbd = rota["sgbd"]

    cliente = repo._tabela(sgbd, rota["cliente"])
    pedido = repo._tabela(sgbd, rota["pedido"])
    item = repo._tabela(sgbd, rota["item"])

    id_cliente = 273000 + indice

    produto_a = 274000 + indice * 10
    produto_b = produto_a + 1

    pedido_a = ids.gerar("Pedido")
    pedido_b = ids.gerar("Pedido")

    item_a = ids.gerar("Item_Pedido")
    item_b = ids.gerar("Item_Pedido")
    item_c = ids.gerar("Item_Pedido")

    saga_a = str(uuid4())
    saga_b = str(uuid4())
    saga_c = str(uuid4())

    cliente_criado = False
    produtos_criados = False

    def montar_plano(id_pedido, itens):

        return {
            "pedido": {
                "id_pedido": id_pedido,
                "id_cliente": id_cliente,
                "data_pedido": datetime.now().isoformat(
                    timespec="seconds"
                ),
                "valor_total": str(len(itens) * 50),
                "status": "Confirmado",
                "regiao": regiao
            },
            "itens": [
                {
                    "id_item": identificador,
                    "id_pedido": id_pedido,
                    "id_produto": produto,
                    "quantidade": 1,
                    "preco_unitario": "50.00"
                }
                for identificador, produto in itens
            ]
        }

    plano_a = montar_plano(
        pedido_a,
        [(item_a, produto_b)]
    )

    plano_b = montar_plano(
        pedido_b,
        [
            (item_b, produto_a),
            (item_a, produto_b)
        ]
    )

    plano_c = montar_plano(
        pedido_b,
        [
            (item_b, produto_a),
            (item_c, produto_b)
        ]
    )

    def contar(tabela, identificador):

        with repo._transacao(sgbd) as cursor:

            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM {tabela}
                WHERE id_pedido = %s
                """,
                (identificador,)
            )

            return cursor.fetchone()["total"]

    print(f"\n=== {regiao} | {sgbd} ===")

    try:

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
                    "Cliente Teste Avancado",
                    f"{uuid4().hex}@teste.local",
                    "Cidade Teste",
                    estado,
                    regiao
                )
            )

        cliente_criado = True

        with repo._transacao("mysql") as cursor:

            for produto in [produto_a, produto_b]:

                cursor.execute(
                    """
                    INSERT INTO PROD_OPERACIONAL (
                        id_produto, descricao, estoque
                    )
                    VALUES (%s, %s, %s)
                    """,
                    (produto, "Produto Teste", 10)
                )

        produtos_criados = True

        # Criar pedido que possui o ID de item
        # utilizado para provocar a colisao.

        repo.criar(saga_a, plano_a)

        assert contar(pedido, pedido_a) == 1
        assert contar(item, pedido_a) == 1

        # TESTE 1: rollback apos escrita parcial.

        try:

            repo.criar(saga_b, plano_b)

        except UniqueViolation:

            assert sgbd == "postgresql"

        except IntegrityError as erro:

            assert sgbd == "mysql"
            assert erro.errno == 1062

        else:

            raise AssertionError(
                "Colisao de item deveria falhar."
            )

        assert contar(pedido, pedido_b) == 0
        assert contar(item, pedido_b) == 0

        assert repo.consultar_operacao(
            saga_b, regiao
        ) is None

        assert contar(pedido, pedido_a) == 1
        assert contar(item, pedido_a) == 1

        print("[OK] Rollback integral apos falha no segundo item.")

        # TESTE 2: dez criacoes concorrentes.

        barreira = Barrier(10, timeout=30)

        def criar_concorrente(_):

            repository = PedidoRepository()

            barreira.wait()

            return repository.criar(
                saga_c, deepcopy(plano_c)
            )

        with ThreadPoolExecutor(max_workers=10) as pool:

            resultados = list(
                pool.map(criar_concorrente, range(10))
            )

        assert all(
            resultado["estado"] == "EXECUTADA"
            for resultado in resultados
        )

        assert contar(pedido, pedido_b) == 1
        assert contar(item, pedido_b) == 2

        print("[OK] 10 criacoes simultaneas: apenas um pedido.")

        # TESTE 3: dez compensacoes concorrentes.

        barreira = Barrier(10, timeout=30)

        def compensar_concorrente(_):

            repository = PedidoRepository()

            barreira.wait()

            return repository.compensar(
                saga_c, deepcopy(plano_c)
            )

        with ThreadPoolExecutor(max_workers=10) as pool:

            resultados = list(
                pool.map(
                    compensar_concorrente,
                    range(10)
                )
            )

        assert all(
            resultado["estado"] == "COMPENSADA"
            for resultado in resultados
        )

        assert contar(pedido, pedido_b) == 0
        assert contar(item, pedido_b) == 0

        print("[OK] 10 compensacoes simultaneas sem duplicidade.")

        # TESTE 4: impedir recriacao.

        try:

            repo.criar(saga_c, plano_c)

        except CRUDGlobalError as erro:

            assert erro.codigo == ErrorCode.VALIDATION_ERROR

        else:

            raise AssertionError(
                "Recriacao deveria ser bloqueada."
            )

        assert contar(pedido, pedido_b) == 0

        print("[OK] Recriacao apos compensacao bloqueada.")

        repo.compensar(saga_a, plano_a)

        assert contar(pedido, pedido_a) == 0
        assert contar(item, pedido_a) == 0

        print(f"[SUCESSO] {regiao}: 4/4 testes.")

    finally:

        with repo._transacao(sgbd) as cursor:

            if cliente_criado:

                for identificador in [pedido_a, pedido_b]:

                    cursor.execute(
                        f"""
                        DELETE FROM {item}
                        WHERE id_pedido = %s
                          AND id_item IN (%s, %s, %s)
                        """,
                        (
                            identificador,
                            item_a,
                            item_b,
                            item_c
                        )
                    )

                    cursor.execute(
                        f"""
                        DELETE FROM {pedido}
                        WHERE id_pedido = %s
                          AND id_cliente = %s
                        """,
                        (identificador, id_cliente)
                    )

            for saga in [saga_a, saga_b, saga_c]:

                cursor.execute(
                    """
                    DELETE FROM saga_operacao
                    WHERE id_saga = %s
                      AND operacao = %s
                    """,
                    (saga, repo.OPERACAO)
                )

            if cliente_criado:

                cursor.execute(
                    f"""
                    DELETE FROM {cliente}
                    WHERE id_cliente = %s
                    """,
                    (id_cliente,)
                )

        if produtos_criados:

            with repo._transacao("mysql") as cursor:

                cursor.execute(
                    """
                    DELETE FROM PROD_OPERACIONAL
                    WHERE id_produto IN (%s, %s)
                    """,
                    (produto_a, produto_b)
                )

        print("[OK] Dados temporarios removidos.")


if __name__ == "__main__":

    testar("Nordeste", "CE", 1)
    testar("Sudeste", "SP", 2)

    print("\n" + "=" * 50)
    print("TOTAL: 8/8 TESTES AVANCADOS APROVADOS")
    print("=" * 50)
