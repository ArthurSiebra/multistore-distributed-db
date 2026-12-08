import json
from decimal import Decimal
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from urllib.parse import urlencode


BASE = "http://localhost:8000"

REGIOES = [
    ("Norte", "PA", "Belem"),
    ("Nordeste", "CE", "Fortaleza"),
    ("Centro-Oeste", "GO", "Goiania"),
    ("Sudeste", "SP", "Sao Paulo"),
    ("Sul", "PR", "Curitiba")
]

clientes_criados = []
pedidos_criados = []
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
        headers={"Content-Type": "application/json"}
    )

    try:
        with urlopen(req, timeout=30) as resposta:
            resultado = json.load(resposta)
            assert resultado["success"], resultado
            return resultado["data"]

    except HTTPError as erro:
        print(f"[ERRO] {metodo} {rota}: {erro.code}")
        print(erro.read().decode())
        raise


def validar_total(
    resultado, valor, quantidade, fragmentos=5
):
    assert Decimal(
        resultado["faturamento_total"]
    ) == Decimal(str(valor)), resultado

    assert resultado["quantidade_pedidos"] == quantidade
    assert resultado["total_fragmentos"] == fragmentos


def validar_grupos(resultado, esperados):
    encontrados = {
        registro["grupo"]: (
            Decimal(registro["faturamento"]),
            registro["quantidade_pedidos"]
        )
        for registro in resultado["grupos"]
    }

    assert encontrados == esperados, encontrados


def executar():
    inicial = requisicao("/agregacao/faturamento/total")
    validar_total(inicial, 0, 0)

    evidencias["estado_inicial"] = inicial

    print("[OK] Base inicial sem pedidos")

    for i, (regiao, estado, cidade) in enumerate(REGIOES, 1):
        id_cliente = 240000 + i

        requisicao(
            "/clientes",
            "POST",
            {
                "id_cliente": id_cliente,
                "nome": f"Cliente Agregacao {i}",
                "email": f"agregacao24000{i}@teste.com",
                "cidade": cidade,
                "estado": estado,
                "regiao": regiao
            }
        )

        clientes_criados.append(id_cliente)

        print(f"[OK] Cliente {id_cliente}: {regiao}")

        for mes, multiplicador, status in [
            (11, 40, "pago"),
            (12, 60, "pendente")
        ]:
            id_pedido = 240000 + i * 10 + mes

            requisicao(
                "/pedidos",
                "POST",
                {
                    "id_pedido": id_pedido,
                    "id_cliente": id_cliente,
                    "data_pedido": f"2026-{mes}-15T10:00:00",
                    "valor_total": str(i * multiplicador),
                    "status": status,
                    "regiao": regiao
                }
            )

            pedidos_criados.append(id_pedido)

            print(
                f"[OK] Pedido {id_pedido}: "
                f"{regiao} - R$ {i * multiplicador}"
            )

    total = requisicao("/agregacao/faturamento/total")

    validar_total(total, 1500, 10)

    evidencias["faturamento_total"] = total

    print("[OK] Total: R$ 1500,00 - 10 pedidos")

    regiao = requisicao("/agregacao/faturamento/regiao")

    validar_total(regiao, 1500, 10)

    validar_grupos(
        regiao,
        {
            nome: (Decimal(i * 100), 2)
            for i, (nome, _, _) in enumerate(REGIOES, 1)
        }
    )

    evidencias["faturamento_regiao"] = regiao

    print("[OK] Agregacao por regiao")

    mes = requisicao("/agregacao/faturamento/mes")

    validar_total(mes, 1500, 10)

    validar_grupos(
        mes,
        {
            "2026-11": (Decimal("600.00"), 5),
            "2026-12": (Decimal("900.00"), 5)
        }
    )

    evidencias["faturamento_mes"] = mes

    print("[OK] Agregacao por mes")

    pagos = requisicao(
        "/agregacao/faturamento/total?status=pago"
    )

    validar_total(pagos, 600, 5)

    evidencias["filtro_pago"] = pagos

    print("[OK] Filtro pago: R$ 600,00 - 5 pedidos")

    pendentes = requisicao(
        "/agregacao/faturamento/total?status=pendente"
    )

    validar_total(pendentes, 900, 5)

    evidencias["filtro_pendente"] = pendentes

    print("[OK] Filtro pendente: R$ 900,00 - 5 pedidos")

    vazio = requisicao(
        "/agregacao/faturamento/total?status=inexistente"
    )

    validar_total(vazio, 0, 0)

    evidencias["filtro_sem_resultados"] = vazio

    print("[OK] Filtro sem resultados")

    esperados = {
        "PED_N": ("postgresql", 100),
        "PED_NE": ("postgresql", 200),
        "PED_CO": ("postgresql", 300),
        "PED_SE": ("mysql", 400),
        "PED_S": ("mysql", 500)
    }

    assert len(total["fragmentos"]) == 5

    encontrados = {}

    for fragmento in total["fragmentos"]:
        nome = fragmento["fragmento"]

        assert nome not in encontrados
        assert fragmento["quantidade_pedidos"] == 2

        encontrados[nome] = (
            fragmento["sgbd"],
            Decimal(fragmento["faturamento"])
        )

    assert encontrados == esperados

    print("[OK] Valores dos cinco fragmentos conferidos")

    validar_pruning_regional()



def validar_pruning_regional():

    sufixos = ["N", "NE", "CO", "SE", "S"]

    evidencias["pruning_regional"] = {}

    clientes_globais = requisicao("/clientes")
    pedidos_globais = requisicao("/pedidos")

    for i, (regiao, _, _) in enumerate(REGIOES, 1):

        print(f"\\n=== PRUNING: {regiao} ===")

        fragmento = f"PED_{sufixos[i - 1]}"

        query = urlencode({"regiao": regiao})

        query_pago = urlencode({
            "regiao": regiao,
            "status": "pago"
        })

        clientes = requisicao(
            f"/clientes?{query}"
        )

        assert len(clientes) == 1
        assert clientes[0]["id_cliente"] == 240000 + i
        assert clientes[0]["regiao"] == regiao

        assert clientes == [
            cliente for cliente in clientes_globais
            if cliente["regiao"] == regiao
        ]

        print("[OK] Clientes regionais corretos")

        pedidos = requisicao(
            f"/pedidos?{query}"
        )

        assert len(pedidos) == 2

        assert {
            pedido["id_pedido"]
            for pedido in pedidos
        } == {
            240000 + i * 10 + 11,
            240000 + i * 10 + 12
        }

        assert pedidos == [
            pedido for pedido in pedidos_globais
            if pedido["regiao"] == regiao
        ]

        print("[OK] Pedidos regionais corretos")

        pedidos_pagos = requisicao(
            f"/pedidos?{query_pago}"
        )

        assert len(pedidos_pagos) == 1
        assert pedidos_pagos[0]["status"] == "pago"

        print("[OK] Filtro combinado de regiao e status")

        total = requisicao(
            f"/agregacao/faturamento/total?{query}"
        )

        validar_total(total, i * 100, 2, 1)

        por_regiao = requisicao(
            f"/agregacao/faturamento/regiao?{query}"
        )

        validar_total(por_regiao, i * 100, 2, 1)

        validar_grupos(
            por_regiao,
            {regiao: (Decimal(i * 100), 2)}
        )

        mensal = requisicao(
            f"/agregacao/faturamento/mes?{query}"
        )

        validar_total(mensal, i * 100, 2, 1)

        validar_grupos(
            mensal,
            {
                "2026-11": (Decimal(i * 40), 1),
                "2026-12": (Decimal(i * 60), 1)
            }
        )

        pagos = requisicao(
            f"/agregacao/faturamento/total?{query_pago}"
        )

        validar_total(pagos, i * 40, 1, 1)

        for resultado in [
            total, por_regiao, mensal, pagos
        ]:

            assert len(resultado["fragmentos"]) == 1

            assert (
                resultado["fragmentos"][0]["fragmento"]
                == fragmento
            )

            sgbd = "postgresql" if i <= 3 else "mysql"

            assert (
                resultado["fragmentos"][0]["sgbd"]
                == sgbd
            )

        evidencias["pruning_regional"][regiao] = {
            "clientes": clientes,
            "pedidos": pedidos,
            "pedidos_pagos": pedidos_pagos,
            "faturamento_total": total,
            "faturamento_regiao": por_regiao,
            "faturamento_mensal": mensal,
            "faturamento_pago": pagos,
            "fragmento": fragmento,
            "fragmentos_evitados": 4,
            "reducao_pct": 80
        }

        print(f"[OK] Faturamento: R$ {i * 100}")
        print(f"[OK] Fragmento: {fragmento}")
        print("[OK] Agregacao mensal correta")
        print("[OK] Agregacao regional correta")
        print("[OK] Agregacao de pedidos pagos correta")
        print("[OK] Reducao de fragmentos: 80%")


def limpar():
    falhas = []

    for identificador in reversed(pedidos_criados):
        try:
            requisicao(
                f"/pedidos/{identificador}", "DELETE"
            )
            print(f"[OK] Pedido {identificador} removido")
        except Exception as erro:
            falhas.append(str(erro))

    for identificador in reversed(clientes_criados):
        try:
            requisicao(
                f"/clientes/{identificador}", "DELETE"
            )
            print(f"[OK] Cliente {identificador} removido")
        except Exception as erro:
            falhas.append(str(erro))

    if falhas:
        raise RuntimeError(f"Falhas na limpeza: {falhas}")


if __name__ == "__main__":
    try:
        executar()
    finally:
        limpar()

    final = requisicao("/agregacao/faturamento/total")

    validar_total(final, 0, 0)

    evidencias["estado_final"] = final
    evidencias["resultado"] = "sucesso"

    arquivo = Path(
        "docs/evidencias/issue-26-pruning.json"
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
    print("[OK] Todos os testes passaram")
