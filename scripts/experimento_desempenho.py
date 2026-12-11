"""Issue #31 - Experimentos de desempenho distribuido.

Mede a latencia fim a fim (cliente HTTP -> gateway -> SGBDs) de
consultas tipicas, comparando consultas com predicado de regiao
(pruning, Issue #26) com as equivalentes globais.

Metodo:
  - base carregada pelo gerador (Issues #20/#21), >= 10.000 registros;
  - aquecimento descartado antes de cada cenario;
  - N amostras sequenciais por cenario (padrao 30);
  - fragmentos acessados por requisicao medidos pela metrica
    multistore_fragment_access_total (Issue #32).

Uso:
    python3 scripts/experimento_desempenho.py --amostras 30
"""

import argparse
import json
import math
import platform
import statistics
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


SAIDA_PADRAO = Path("docs/evidencias/issue-31-desempenho.json")
MINIMO_REGISTROS = 10_000

# (nome, metodo, rota, grupo de comparacao)
CENARIOS = [
    ("cliente_por_id", "GET", "/clientes/{id_cliente}", None),
    ("clientes_regional", "GET", "/clientes?regiao=Sul", "clientes"),
    ("clientes_global", "GET", "/clientes", "clientes"),
    ("pedidos_regional", "GET", "/pedidos?regiao=Norte", "pedidos"),
    ("pedidos_global", "GET", "/pedidos", "pedidos"),
    ("faturamento_regional", "GET",
     "/agregacao/faturamento/total?regiao=Sul", "agregacao"),
    ("faturamento_global", "GET",
     "/agregacao/faturamento/total", "agregacao"),
    ("faturamento_por_regiao", "GET", "/agregacao/faturamento/regiao", None),
    ("reconstrucao_produto", "GET", "/reconstrucao/Produto", None),
    ("ranking_produtos_mongodb", "GET", "/ranking/produtos", None),
    ("compra_saga", "POST", "/compras", None),
]


def chamar(base, metodo, rota, dados=None, cabecalhos=None):
    corpo = json.dumps(dados).encode() if dados is not None else None
    req = Request(
        base + rota, data=corpo, method=metodo,
        headers={"Content-Type": "application/json", **(cabecalhos or {})}
    )

    inicio = time.perf_counter()

    try:
        with urlopen(req, timeout=120) as resposta:
            corpo_resposta = resposta.read()
            status = resposta.status
    except HTTPError as erro:
        corpo_resposta = erro.read()
        status = erro.code

    return (time.perf_counter() - inicio) * 1000, status, corpo_resposta


def acessos_fragmentos(base):
    _, _, corpo = chamar(base, "GET", "/metrics")
    total = 0.0

    for linha in corpo.decode().splitlines():
        if linha.startswith("multistore_fragment_access_total{"):
            total += float(linha.rsplit(" ", 1)[1])

    return total


def total_registros(base):
    _, status, corpo = chamar(base, "GET", "/stats")
    entidades = json.loads(corpo)["data"]["entidades"]

    return {
        nome: dados["total_logico"] for nome, dados in entidades.items()
    }


def percentil(valores, p):
    # Metodo do posto mais proximo (nearest-rank).
    ordenados = sorted(valores)
    posto = math.ceil(p / 100 * len(ordenados))
    return ordenados[max(0, posto - 1)]


def medir(base, nome, metodo, rota, corpo=None, amostras=30,
          aquecimento=3):
    def executar():
        cabecalhos = None
        if metodo == "POST":
            cabecalhos = {"Idempotency-Key": f"exp-{uuid.uuid4().hex}"}
        return chamar(base, metodo, rota, corpo, cabecalhos)

    for _ in range(aquecimento):
        executar()

    acessos_antes = acessos_fragmentos(base)
    tempos, codigos = [], {}

    for _ in range(amostras):
        duracao, status, _ = executar()
        tempos.append(duracao)
        codigos[str(status)] = codigos.get(str(status), 0) + 1

    acessos = acessos_fragmentos(base) - acessos_antes

    return {
        "cenario": nome,
        "metodo": metodo,
        "rota": rota,
        "amostras": amostras,
        "status_http": codigos,
        "media_ms": round(statistics.mean(tempos), 2),
        "mediana_ms": round(statistics.median(tempos), 2),
        "p95_ms": round(percentil(tempos, 95), 2),
        "desvio_ms": round(statistics.stdev(tempos), 2),
        "min_ms": round(min(tempos), 2),
        "max_ms": round(max(tempos), 2),
        # /metrics e lido 2x fora da janela; nao gera acesso a fragmento.
        "fragmentos_por_requisicao": round(acessos / amostras, 2)
    }


def comparar(resultados):
    por_nome = {r["cenario"]: r for r in resultados}
    comparacoes = []

    for regional, global_ in [
        ("clientes_regional", "clientes_global"),
        ("pedidos_regional", "pedidos_global"),
        ("faturamento_regional", "faturamento_global"),
    ]:
        r, g = por_nome[regional], por_nome[global_]
        comparacoes.append({
            "regional": regional,
            "global": global_,
            "fragmentos_regional": r["fragmentos_por_requisicao"],
            "fragmentos_global": g["fragmentos_por_requisicao"],
            "mediana_regional_ms": r["mediana_ms"],
            "mediana_global_ms": g["mediana_ms"],
            "reducao_mediana_pct": round(
                (1 - r["mediana_ms"] / g["mediana_ms"]) * 100, 1
            ),
            "aceleracao": round(g["mediana_ms"] / r["mediana_ms"], 2)
        })

    return comparacoes


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--amostras", type=int, default=30)
    parser.add_argument("--aquecimento", type=int, default=3)
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    args = parser.parse_args()

    if args.amostras < 2:
        parser.error("--amostras precisa ser pelo menos 2.")

    totais = total_registros(args.base_url)

    if sum(totais.values()) < MINIMO_REGISTROS:
        parser.exit(1, (
            f"ERRO: base com {sum(totais.values())} registros; carregue "
            f"pelo menos {MINIMO_REGISTROS} (scripts/executar_e2e.sh).\n"
        ))

    _, _, corpo = chamar(args.base_url, "GET", "/clientes?regiao=Sul")
    id_cliente = json.loads(corpo)["data"][0]["id_cliente"]

    _, _, corpo = chamar(args.base_url, "GET", "/produtos")
    produto = max(json.loads(corpo)["data"],
                  key=lambda p: p.get("estoque") or 0)

    necessario = args.amostras + args.aquecimento
    if (produto.get("estoque") or 0) < necessario:
        parser.exit(1, "ERRO: nenhum produto com estoque suficiente.\n")

    compra = {
        "id_cliente": id_cliente,
        "itens": [{"id_produto": produto["id_produto"], "quantidade": 1}]
    }

    resultados = []

    for nome, metodo, rota, _ in CENARIOS:
        rota_final = rota.format(id_cliente=id_cliente)
        corpo = compra if metodo == "POST" else None
        resultado = medir(
            args.base_url, nome, metodo, rota_final, corpo,
            args.amostras, args.aquecimento
        )
        resultados.append(resultado)
        print(f"{nome:28} mediana={resultado['mediana_ms']:9.2f} ms  "
              f"p95={resultado['p95_ms']:9.2f} ms  "
              f"fragmentos/req={resultado['fragmentos_por_requisicao']}"
              f"  status={resultado['status_http']}")

    comparacoes = comparar(resultados)

    print()
    for c in comparacoes:
        print(f"{c['regional']} vs {c['global']}: "
              f"{c['fragmentos_regional']} vs {c['fragmentos_global']} "
              f"fragmentos, mediana {c['mediana_regional_ms']} vs "
              f"{c['mediana_global_ms']} ms "
              f"({c['reducao_mediana_pct']}% menor)")

    args.saida.write_text(json.dumps({
        "issue": 31,
        "data_execucao": datetime.now().isoformat(timespec="seconds"),
        "ambiente": {
            "python_cliente": platform.python_version(),
            "sistema": platform.platform(),
            "processador": platform.processor() or platform.machine()
        },
        "metodo": {
            "amostras": args.amostras,
            "aquecimento": args.aquecimento,
            "execucao": "sequencial, um cliente HTTP no host",
            "medida": "latencia fim a fim da requisicao HTTP"
        },
        "base": totais,
        "resultados": resultados,
        "comparacoes": comparacoes
    }, indent=2, ensure_ascii=False))

    print(f"\nArquivo: {args.saida}")


if __name__ == "__main__":
    main()
