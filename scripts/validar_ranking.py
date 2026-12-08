import json

from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError


BASE = "http://localhost:8000"
ID_BASE = 250000

REGIOES = [
    ("Norte", "PA", "Belem"),
    ("Nordeste", "CE", "Fortaleza"),
    ("Centro-Oeste", "GO", "Goiania"),
    ("Sudeste", "SP", "Sao Paulo"),
    ("Sul", "PR", "Curitiba")
]

PRODUTOS = [
    (1, "Notebook", 3000),
    (2, "Mouse", 100),
    (3, "Teclado", 200),
    (4, "Monitor", 800),
    (5, "Headset", 150),
    (6, "Webcam", 250)
]

VENDAS = {
    1: [(1, 1), (2, 4), (5, 1)],
    2: [(1, 2), (3, 4), (5, 2)],
    3: [(2, 6), (4, 2)],
    4: [(1, 2), (2, 5)],
    5: [(3, 6), (4, 3)]
}

AVALIACOES = {
    1: [5, 5, 4],
    2: [5, 4, 4],
    3: [4, 3],
    4: [],
    5: [5, 4]
}

ENTIDADES = [
    "Cliente",
    "Produto",
    "Pedido",
    "Item_Pedido",
    "Avaliacao"
]

criados = []
evidencias = {}


def requisicao(rota, metodo="GET", dados=None):

    corpo = (
        json.dumps(dados).encode()
        if dados is not None
        else None
    )

    req = Request(
        BASE + rota,
        data=corpo,
        method=metodo,
        headers={
            "Content-Type": "application/json"
        }
    )

    try:
        with urlopen(req, timeout=30) as resposta:

            resultado = json.load(resposta)

            assert resultado["success"], resultado

            return resultado["data"]

    except HTTPError as erro:

        print(
            f"[ERRO] {metodo} {rota}: {erro.code}"
        )

        print(erro.read().decode())

        raise


def cadastrar(rota, identificador, dados):

    resultado = requisicao(
        rota,
        "POST",
        dados
    )

    criados.append(
        (rota, identificador)
    )

    print(f"[OK] POST {rota}: {identificador}")

    return resultado


def verificar_base_vazia():

    estado = {}

    for entidade in ENTIDADES:

        resultado = requisicao(
            f"/reconstrucao/{entidade}"
        )

        assert resultado["total"] == 0, (
            f"Base nao vazia: {entidade}"
        )

        estado[entidade] = resultado["total"]

    return estado


def cadastrar_clientes():

    for i, (regiao, estado, cidade) in enumerate(
        REGIOES, 1
    ):

        identificador = ID_BASE + i

        cadastrar(
            "/clientes",
            identificador,
            {
                "id_cliente": identificador,
                "nome": f"Cliente Ranking {i}",
                "email": f"ranking{identificador}@teste.com",
                "cidade": cidade,
                "estado": estado,
                "regiao": regiao
            }
        )


def cadastrar_produtos():

    for i, nome, preco in PRODUTOS:

        identificador = ID_BASE + i

        cadastrar(
            "/produtos",
            identificador,
            {
                "id_produto": identificador,
                "nome": nome,
                "categoria": "Eletronicos",
                "preco": str(preco),
                "descricao": f"Produto teste: {nome}",
                "estoque": 100
            }
        )


def cadastrar_vendas():

    precos = {
        i: preco
        for i, _, preco in PRODUTOS
    }

    contador_item = 0

    for i, itens in VENDAS.items():

        id_pedido = ID_BASE + i

        regiao = REGIOES[i - 1][0]

        total = sum(
            quantidade * precos[produto]
            for produto, quantidade in itens
        )

        cadastrar(
            "/pedidos",
            id_pedido,
            {
                "id_pedido": id_pedido,
                "id_cliente": ID_BASE + i,
                "data_pedido": "2026-12-08T10:00:00",
                "valor_total": str(total),
                "status": "pago",
                "regiao": regiao
            }
        )

        for produto, quantidade in itens:

            contador_item += 1

            id_item = ID_BASE + contador_item

            cadastrar(
                "/itens-pedido",
                id_item,
                {
                    "id_item": id_item,
                    "id_pedido": id_pedido,
                    "id_produto": ID_BASE + produto,
                    "quantidade": quantidade,
                    "preco_unitario": str(
                        precos[produto]
                    )
                }
            )


def cadastrar_avaliacoes():

    contador = 0

    for produto, notas in AVALIACOES.items():

        compradores = [
            cliente
            for cliente, itens in VENDAS.items()
            if any(
                p == produto
                for p, quantidade in itens
            )
        ]

        assert len(compradores) >= len(notas)

        for cliente, nota in zip(compradores, notas):

            contador += 1

            identificador = ID_BASE + contador

            cadastrar(
                "/avaliacoes",
                identificador,
                {
                    "id_avaliacao": identificador,
                    "id_cliente": ID_BASE + cliente,
                    "id_produto": ID_BASE + produto,
                    "nota": nota,
                    "comentario": "Teste Issue 25",
                    "data_avaliacao": "2026-12-08T12:00:00"
                }
            )


def validar_ranking():

    resultado = requisicao(
        "/ranking/produtos"
    )

    assert resultado["total_produtos"] == 6
    assert resultado["produtos_avaliados"] == 4
    assert resultado["total_unidades_vendidas"] == 38

    assert Decimal(
        resultado["faturamento_total"]
    ) == Decimal("22950.00")

    esperados = [
        (1, "Notebook", "4.67", 3, 5, 3, 15000),
        (5, "Headset", "4.50", 2, 3, 2, 450),
        (2, "Mouse", "4.33", 3, 15, 3, 1500),
        (3, "Teclado", "3.50", 2, 10, 2, 2000),
        (4, "Monitor", None, 0, 5, 2, 4000),
        (6, "Webcam", None, 0, 0, 0, 0)
    ]

    ranking = resultado["ranking"]

    assert len(ranking) == len(esperados)

    for posicao, (registro, esperado) in enumerate(
        zip(ranking, esperados), 1
    ):

        (
            produto,
            nome,
            nota,
            avaliacoes,
            unidades,
            itens,
            faturamento
        ) = esperado

        assert registro["posicao"] == posicao
        assert registro["id_produto"] == ID_BASE + produto
        assert registro["nome"] == nome

        assert (
            registro["quantidade_avaliacoes"]
            == avaliacoes
        )

        assert (
            registro["unidades_vendidas"]
            == unidades
        )

        assert registro["quantidade_itens"] == itens

        assert Decimal(
            registro["faturamento"]
        ) == Decimal(str(faturamento))

        if nota is None:

            assert registro["nota_media"] is None

        else:

            assert Decimal(
                str(registro["nota_media"])
            ) == Decimal(nota)

        print(
            f"[OK] {posicao} - {nome} | "
            f"Nota: {registro['nota_media']} | "
            f"Unidades: {unidades} | "
            f"Faturamento: R$ {faturamento}"
        )

    evidencias["ranking"] = resultado

    print("[OK] Ordem do ranking validada")
    print("[OK] Medias das avaliacoes validadas")
    print("[OK] Consolidacao das vendas validada")
    print("[OK] Produtos sem vendas e avaliacoes validados")
    print("[OK] Faturamento total: R$ 22950.00")


def executar():

    evidencias["estado_inicial"] = (
        verificar_base_vazia()
    )

    print("[OK] Base inicial vazia")

    cadastrar_clientes()
    cadastrar_produtos()
    cadastrar_vendas()
    cadastrar_avaliacoes()

    evidencias["registros_criados"] = len(criados)

    validar_ranking()


def limpar():

    falhas = []

    for rota, identificador in reversed(criados):

        try:

            requisicao(
                f"{rota}/{identificador}",
                "DELETE"
            )

            print(
                f"[OK] DELETE {rota}/{identificador}"
            )

        except Exception as erro:

            falhas.append(
                f"{rota}/{identificador}: {erro}"
            )

    if falhas:

        raise RuntimeError(
            f"Falhas na limpeza: {falhas}"
        )


if __name__ == "__main__":

    try:
        executar()

    finally:
        limpar()

    evidencias["estado_final"] = (
        verificar_base_vazia()
    )

    final = requisicao("/ranking/produtos")

    assert final["total_produtos"] == 0
    assert final["produtos_avaliados"] == 0
    assert final["total_unidades_vendidas"] == 0
    assert Decimal(final["faturamento_total"]) == 0
    assert final["ranking"] == []

    evidencias["ranking_final"] = final
    evidencias["resultado"] = "sucesso"

    arquivo = Path(
        "docs/evidencias/"
        "issue-25-consulta-relacional-mongodb.json"
    )

    arquivo.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    arquivo.write_text(
        json.dumps(
            evidencias,
            indent=4,
            ensure_ascii=False
        ),
        encoding="utf-8"
    )

    print(f"\n[OK] Evidencias salvas em {arquivo}")
    print("[OK] Base restaurada ao estado inicial")
    print("[OK] Todos os testes passaram")
