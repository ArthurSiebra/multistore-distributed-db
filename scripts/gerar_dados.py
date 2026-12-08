import argparse
import json
import random

from pathlib import Path
from datetime import datetime, timedelta
from collections import Counter


REGIOES = {
    "Norte": [
        ("Manaus", "AM"),
        ("Belem", "PA"),
        ("Palmas", "TO")
    ],
    "Nordeste": [
        ("Fortaleza", "CE"),
        ("Aracati", "CE"),
        ("Recife", "PE"),
        ("Salvador", "BA")
    ],
    "Centro-Oeste": [
        ("Brasilia", "DF"),
        ("Goiania", "GO"),
        ("Cuiaba", "MT")
    ],
    "Sudeste": [
        ("Sao Paulo", "SP"),
        ("Rio de Janeiro", "RJ"),
        ("Belo Horizonte", "MG"),
        ("Vitoria", "ES")
    ],
    "Sul": [
        ("Curitiba", "PR"),
        ("Florianopolis", "SC"),
        ("Porto Alegre", "RS")
    ]
}

PESOS = [9, 27, 8, 42, 14]

NOMES = [
    "Arthur", "Joao", "Pedro", "Lucas",
    "Maria", "Ana", "Beatriz", "Julia",
    "Gabriel", "Mariana", "Carlos", "Paulo"
]

SOBRENOMES = [
    "Silva", "Santos", "Oliveira",
    "Souza", "Costa", "Almeida",
    "Ferreira", "Rodrigues"
]

CATALOGO = {
    "Eletronicos": ["Notebook", "Monitor", "Celular"],
    "Informatica": ["Teclado", "Mouse", "SSD"],
    "Vestuario": ["Camisa", "Calca", "Tenis"],
    "Casa": ["Mesa", "Cadeira", "Luminaria"],
    "Esportes": ["Bola", "Raquete", "Mochila"]
}

DATA_BASE = datetime(2025, 1, 1)


def dinheiro(centavos):
    return f"{centavos // 100}.{centavos % 100:02d}"


def gerar_dados(
    seed=42,
    clientes=2000,
    produtos=1000,
    pedidos=3000,
    itens=5000,
    avaliacoes=1000
):

    if clientes < 1 or produtos < 1 or pedidos < 1:
        raise ValueError(
            "Clientes, produtos e pedidos devem ser positivos"
        )

    if itens < pedidos:
        raise ValueError(
            "Cada pedido deve possuir pelo menos um item"
        )

    if avaliacoes < 0:
        raise ValueError("Quantidade de avaliacoes invalida")

    rng = random.Random(seed)

    dados = {
        "Cliente": [],
        "Produto": [],
        "Pedido": [],
        "Item_Pedido": [],
        "Avaliacao": []
    }

    # CLIENTES
    for i in range(1, clientes + 1):

        regiao = rng.choices(
            list(REGIOES),
            weights=PESOS,
            k=1
        )[0]

        cidade, estado = rng.choice(REGIOES[regiao])

        nome = (
            f"{rng.choice(NOMES)} "
            f"{rng.choice(SOBRENOMES)}"
        )

        dados["Cliente"].append({
            "id_cliente": i,
            "nome": nome,
            "email": f"cliente{i}@example.com",
            "telefone": None,
            "cidade": cidade,
            "estado": estado,
            "regiao": regiao
        })

    # PRODUTOS
    precos = {}

    for i in range(1, produtos + 1):

        categoria = rng.choice(list(CATALOGO))
        nome = rng.choice(CATALOGO[categoria])
        preco = rng.randint(1000, 500000)

        precos[i] = preco

        dados["Produto"].append({
            "id_produto": i,
            "nome": f"{nome} Modelo {i}",
            "categoria": categoria,
            "preco": dinheiro(preco),
            "descricao": f"Produto sintetico {i}",
            "estoque": rng.randint(0, 500)
        })

    # PEDIDOS
    for i in range(1, pedidos + 1):

        cliente = rng.choice(dados["Cliente"])

        data = DATA_BASE + timedelta(
            days=rng.randint(0, 364),
            seconds=rng.randint(0, 86399)
        )

        dados["Pedido"].append({
            "id_pedido": i,
            "id_cliente": cliente["id_cliente"],
            "data_pedido": data.isoformat(),
            "valor_total": "0.00",
            "status": rng.choice([
                "Pendente",
                "Confirmado",
                "Enviado",
                "Entregue",
                "Cancelado"
            ]),
            "regiao": cliente["regiao"]
        })

    # ITENS DE PEDIDO
    totais = {i: 0 for i in range(1, pedidos + 1)}

    for i in range(1, itens + 1):

        id_pedido = (
            i if i <= pedidos
            else rng.randint(1, pedidos)
        )

        id_produto = rng.randint(1, produtos)
        quantidade = rng.randint(1, 5)
        preco = precos[id_produto]

        dados["Item_Pedido"].append({
            "id_item": i,
            "id_pedido": id_pedido,
            "id_produto": id_produto,
            "quantidade": quantidade,
            "preco_unitario": dinheiro(preco)
        })

        totais[id_pedido] += quantidade * preco

    # ATUALIZAR TOTAIS DOS PEDIDOS
    for pedido in dados["Pedido"]:

        pedido["valor_total"] = dinheiro(
            totais[pedido["id_pedido"]]
        )

    # AVALIACOES COM COMPRA VERIFICADA
    status_validos = {
        "pago",
        "confirmado",
        "enviado",
        "entregue"
    }

    pedidos_validos = {
        pedido["id_pedido"]
        for pedido in dados["Pedido"]
        if pedido["status"].strip().casefold()
        in status_validos
    }

    itens_validos = [
        item
        for item in dados["Item_Pedido"]
        if item["id_pedido"] in pedidos_validos
    ]

    if avaliacoes > 0 and not itens_validos:
        raise ValueError(
            "Nao existem compras verificadas "
            "para gerar avaliacoes"
        )

    for i in range(1, avaliacoes + 1):

        item = rng.choice(itens_validos)
        pedido = dados["Pedido"][item["id_pedido"] - 1]

        nota = rng.choices(
            [1, 2, 3, 4, 5],
            weights=[5, 5, 15, 30, 45],
            k=1
        )[0]

        comentarios = {
            1: "Produto insatisfatorio",
            2: "Abaixo das expectativas",
            3: "Produto razoavel",
            4: "Bom produto",
            5: "Excelente produto"
        }

        data = datetime.fromisoformat(
            pedido["data_pedido"]
        ) + timedelta(days=rng.randint(1, 30))

        dados["Avaliacao"].append({
            "id_avaliacao": i,
            "id_cliente": pedido["id_cliente"],
            "id_produto": item["id_produto"],
            "nota": nota,
            "comentario": comentarios[nota],
            "data_avaliacao": data.isoformat()
        })

    return dados


def exportar_dados(dados, destino):

    caminho = Path(destino)
    caminho.parent.mkdir(parents=True, exist_ok=True)

    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(
            dados,
            arquivo,
            ensure_ascii=False,
            indent=2
        )

    return caminho


def exibir_resumo(dados):

    print("\n=== REGISTROS GERADOS ===")

    for entidade, registros in dados.items():
        print(f"{entidade}: {len(registros)}")

    print(
        f"\nTotal: "
        f"{sum(len(r) for r in dados.values())}"
    )

    for entidade in ["Cliente", "Pedido"]:

        print(f"\n=== REGIOES: {entidade} ===")

        distribuicao = Counter(
            r["regiao"] for r in dados[entidade]
        )

        for regiao in REGIOES:
            print(f"{regiao}: {distribuicao[regiao]}")


def main():

    parser = argparse.ArgumentParser(
        description="Gerador de dados sinteticos MultiStore"
    )

    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--clientes", type=int, default=2000)
    parser.add_argument("--produtos", type=int, default=1000)
    parser.add_argument("--pedidos", type=int, default=3000)
    parser.add_argument("--itens", type=int, default=5000)
    parser.add_argument("--avaliacoes", type=int, default=1000)

    parser.add_argument(
        "--saida",
        default="data/gerados/dataset.json"
    )

    args = parser.parse_args()

    try:
        dados = gerar_dados(
            seed=args.seed,
            clientes=args.clientes,
            produtos=args.produtos,
            pedidos=args.pedidos,
            itens=args.itens,
            avaliacoes=args.avaliacoes
        )
    except ValueError as erro:
        parser.error(str(erro))

    caminho = exportar_dados(dados, args.saida)

    print(f"Seed: {args.seed}")

    exibir_resumo(dados)

    print(f"\nArquivo gerado: {caminho}")


if __name__ == "__main__":
    main()
