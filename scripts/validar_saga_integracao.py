from decimal import Decimal
from uuid import uuid4
from unittest.mock import patch

from gateway.services.saga import SagaService
from gateway.services.crud import CRUDGlobalError
from gateway.adapters.types import ErrorCode


service = SagaService()
crud = service.crud

ID_CLIENTE = 275001
NOTEBOOK = 275010
MOUSE = 275020

prefixo = f"teste-saga-{uuid4().hex}"

chaves = {
    "sucesso": f"{prefixo}-sucesso",
    "insuficiente": f"{prefixo}-insuficiente",
    "falha": f"{prefixo}-falha",
    "recuperacao": f"{prefixo}-recuperacao"
}

criados = []


def estoque(id_produto):

    produto = crud.buscar_por_id(
        "Produto", id_produto
    )

    return produto["estoque"]


def contar_pedido(id_pedido, regiao):

    rota = service.pedidos._resolver_fragmentos(
        regiao
    )

    sgbd = rota["sgbd"]

    tabela_pedido = service.pedidos._tabela(
        sgbd, rota["pedido"]
    )

    tabela_item = service.pedidos._tabela(
        sgbd, rota["item"]
    )

    with service.pedidos._transacao(sgbd) as cursor:

        totais = []

        for tabela in [tabela_pedido, tabela_item]:

            cursor.execute(
                f"""
                SELECT COUNT(*) AS total
                FROM {tabela}
                WHERE id_pedido = %s
                """,
                (id_pedido,)
            )

            totais.append(cursor.fetchone()["total"])

        return tuple(totais)


try:

    crud.criar("Cliente", {
        "id_cliente": ID_CLIENTE,
        "nome": "Cliente Teste Saga",
        "email": f"{prefixo}@teste.local",
        "cidade": "Aracati",
        "estado": "CE",
        "regiao": "Nordeste"
    })

    criados.append(("Cliente", ID_CLIENTE))

    for identificador, nome, preco, quantidade in [
        (NOTEBOOK, "Notebook Teste", "3000.00", 10),
        (MOUSE, "Mouse Teste", "100.00", 20)
    ]:

        crud.criar("Produto", {
            "id_produto": identificador,
            "nome": nome,
            "categoria": "Informatica",
            "preco": preco,
            "descricao": "Produto temporario",
            "estoque": quantidade
        })

        criados.append(("Produto", identificador))

    assert estoque(NOTEBOOK) == 10
    assert estoque(MOUSE) == 20

    print("[OK] Dados iniciais cadastrados.")

    # TESTE 1: Compra distribuida real.

    solicitacao = {
        "id_cliente": ID_CLIENTE,
        "itens": [
            {
                "id_produto": NOTEBOOK,
                "quantidade": 2
            },
            {
                "id_produto": MOUSE,
                "quantidade": 3
            }
        ]
    }

    sucesso = service.executar_compra(
        chaves["sucesso"], solicitacao
    )

    assert sucesso["estado"] == "CONCLUIDA"

    assert Decimal(
        sucesso["resultado"]["pedido"]["valor_total"]
    ) == Decimal("6300.00")

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    assert contar_pedido(
        sucesso["id_pedido"], "Nordeste"
    ) == (1, 2)

    print("[OK] Compra distribuida concluida.")
    print(f"     Saga: {sucesso['id_saga']}")
    print(f"     Pedido: {sucesso['id_pedido']}")
    print("     Valor: R$ 6300.00")
    print("     Estoque: Notebook=8, Mouse=17")

    # TESTE 2: Repeticao idempotente.

    repetida = service.executar_compra(
        chaves["sucesso"], solicitacao
    )

    assert repetida["id_saga"] == sucesso["id_saga"]
    assert repetida["id_pedido"] == sucesso["id_pedido"]

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    assert contar_pedido(
        sucesso["id_pedido"], "Nordeste"
    ) == (1, 2)

    print("[OK] Compra repetida sem duplicidade.")

    # TESTE 3: Mesma chave com dados diferentes.

    try:

        service.executar_compra(
            chaves["sucesso"],
            {
                "id_cliente": ID_CLIENTE,
                "itens": [
                    {
                        "id_produto": NOTEBOOK,
                        "quantidade": 1
                    }
                ]
            }
        )

    except CRUDGlobalError as erro:

        assert erro.codigo == ErrorCode.DUPLICATE_KEY

    else:

        raise AssertionError(
            "Chave reutilizada indevidamente."
        )

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    print("[OK] Chave com dados diferentes rejeitada.")

    # TESTE 4: Estoque insuficiente no segundo produto.

    insuficiente = service.executar_compra(
        chaves["insuficiente"],
        {
            "id_cliente": ID_CLIENTE,
            "itens": [
                {
                    "id_produto": NOTEBOOK,
                    "quantidade": 1
                },
                {
                    "id_produto": MOUSE,
                    "quantidade": 100
                }
            ]
        }
    )

    assert insuficiente["estado"] == "COMPENSADA"

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    assert contar_pedido(
        insuficiente["id_pedido"], "Nordeste"
    ) == (0, 0)

    print("[OK] Estoque insuficiente sem escrita parcial.")

    # TESTE 5: Falha simulada depois da reserva real.

    with patch.object(
        service.pedidos,
        "criar",
        side_effect=RuntimeError(
            "Falha controlada na criacao do pedido."
        )
    ):

        falha = service.executar_compra(
            chaves["falha"],
            {
                "id_cliente": ID_CLIENTE,
                "itens": [
                    {
                        "id_produto": NOTEBOOK,
                        "quantidade": 2
                    },
                    {
                        "id_produto": MOUSE,
                        "quantidade": 2
                    }
                ]
            }
        )

    assert falha["estado"] == "COMPENSADA"

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    assert contar_pedido(
        falha["id_pedido"], "Nordeste"
    ) == (0, 0)

    reservas = service.estoque.consultar_reservas(
        falha["id_saga"]
    )

    assert len(reservas) == 2

    assert all(
        reserva["estado"] == "COMPENSADA"
        for reserva in reservas
    )

    print("[OK] Falha no pedido e estoque restaurado.")

    # TESTE 6: Simular perda da resposta apos commit.

    criar_original = service.pedidos.criar

    def criar_e_perder_resposta(id_saga, plano):

        criar_original(id_saga, plano)

        raise ConnectionError(
            "Perda simulada da resposta apos commit."
        )

    with patch.object(
        service.pedidos,
        "criar",
        side_effect=criar_e_perder_resposta
    ):

        recuperacao = service.executar_compra(
            chaves["recuperacao"],
            {
                "id_cliente": ID_CLIENTE,
                "itens": [
                    {
                        "id_produto": NOTEBOOK,
                        "quantidade": 1
                    },
                    {
                        "id_produto": MOUSE,
                        "quantidade": 1
                    }
                ]
            }
        )

    assert recuperacao["estado"] == "COMPENSADA"

    assert contar_pedido(
        recuperacao["id_pedido"], "Nordeste"
    ) == (0, 0)

    assert estoque(NOTEBOOK) == 8
    assert estoque(MOUSE) == 17

    print("[OK] Pedido confirmado e depois compensado.")
    print("[OK] Estoque restaurado apos resposta perdida.")

    # TESTE 7: Historico persistente.

    for saga in [
        sucesso, insuficiente, falha, recuperacao
    ]:

        registro = service.sagas.buscar(
            saga["id_saga"]
        )

        etapas = service.sagas.listar_etapas(
            saga["id_saga"]
        )

        assert registro["estado"] == saga["estado"]
        assert len(etapas) > 0

        print(
            f"[OK] Historico: {registro['estado']} "
            f"| {len(etapas)} eventos"
        )

    print("\n" + "=" * 50)
    print("TOTAL: 7/7 TESTES DE INTEGRACAO APROVADOS")
    print("=" * 50)

finally:

    # Limpeza exclusiva das Sagas deste teste.
    # Nao representa cancelamento comercial.

    with service.sagas._cursor() as cursor:

        cursor.execute(
            """
            SELECT *
            FROM saga
            WHERE chave_idempotencia IN (%s, %s, %s, %s)
            """,
            tuple(chaves.values())
        )

        sagas_teste = [
            dict(registro)
            for registro in cursor.fetchall()
        ]

    for saga in sagas_teste:

        id_saga = str(saga["id_saga"])
        plano = saga["plano"]

        if plano is not None:

            service.pedidos.compensar(
                id_saga, plano
            )

            service.estoque.compensar(id_saga)

            assert contar_pedido(
                saga["id_pedido"],
                plano["pedido"]["regiao"]
            ) == (0, 0)

        with service.pedidos._transacao("mysql") as cursor:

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

            cursor.execute(
                """
                DELETE FROM saga_operacao
                WHERE id_saga = %s
                """,
                (id_saga,)
            )

        with service.sagas._cursor() as cursor:

            for tabela in [
                "saga_operacao",
                "saga_etapa",
                "saga"
            ]:

                cursor.execute(
                    f"""
                    DELETE FROM {tabela}
                    WHERE id_saga = %s
                    """,
                    (id_saga,)
                )

    for entidade, identificador in reversed(criados):

        crud.excluir(entidade, identificador)

    print("[OK] Dados temporarios removidos.")
