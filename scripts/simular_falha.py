"""Issue #30 - Simulacao de falha e recuperacao de um SGBD.

Para cada SGBD: mede os endpoints com tudo no ar, para o conteiner
(docker stop), mede de novo, religa (docker start), mede o tempo
ate o /health voltar a 200 e mede uma ultima vez.

Uma compra (Saga) e enviada durante a falha e repetida com a mesma
chave de idempotencia apos a recuperacao.

Uso:
    python3 scripts/simular_falha.py
    python3 scripts/simular_falha.py --sgbd mysql
"""

import argparse
import json
import subprocess
import time
import uuid
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


CONTEINERES = {
    "postgresql": "multistore-postgres",
    "mysql": "multistore-mysql",
    "mongodb": "multistore-mongodb"
}

# Endpoint -> SGBDs de que depende (segundo o catalogo global).
ENDPOINTS = {
    "/health": {"postgresql", "mysql", "mongodb"},
    "/clientes?regiao=Norte": {"postgresql"},
    "/clientes?regiao=Sul": {"mysql"},
    "/clientes": {"postgresql", "mysql"},
    "/pedidos?regiao=Nordeste": {"postgresql"},
    "/pedidos?regiao=Sudeste": {"mysql"},
    "/produtos": {"postgresql", "mysql"},
    "/reconstrucao/Produto": {"postgresql", "mysql"},
    "/avaliacoes": {"mongodb"},
    "/agregacao/faturamento/total?regiao=Norte": {"postgresql"},
    "/agregacao/faturamento/total": {"postgresql", "mysql"},
    "/ranking/produtos": {"postgresql", "mysql", "mongodb"},
    "/stats": {"postgresql", "mysql", "mongodb"}
}

# Endpoints que degradam em vez de falhar: respondem 200 e informam
# os fragmentos inacessiveis em data.resumo.total_falhas.
DEGRADAM = {"/stats"}

SAIDA_PADRAO = Path("docs/evidencias/issue-30-falha-recuperacao.json")


def requisicao(base, metodo, rota, dados=None, cabecalhos=None,
               timeout=30):
    corpo = json.dumps(dados).encode() if dados is not None else None
    req = Request(
        base + rota,
        data=corpo,
        method=metodo,
        headers={"Content-Type": "application/json", **(cabecalhos or {})}
    )
    inicio = time.perf_counter()

    try:
        with urlopen(req, timeout=timeout) as resposta:
            status, conteudo = resposta.status, json.load(resposta)
    except HTTPError as erro:
        status = erro.code
        try:
            conteudo = json.loads(erro.read() or b"{}")
        except json.JSONDecodeError:
            conteudo = {}
    except (URLError, TimeoutError) as erro:
        status, conteudo = None, {"message": f"sem resposta: {erro}"}

    duracao = round((time.perf_counter() - inicio) * 1000, 1)

    return {
        "status": status,
        "duracao_ms": duracao,
        "mensagem": conteudo.get("message"),
        "detalhes": conteudo.get("details"),
        "estado": (conteudo.get("data") or {}).get("estado")
        if isinstance(conteudo.get("data"), dict) else None,
        "total_falhas": ((conteudo.get("data") or {}).get("resumo") or {})
        .get("total_falhas")
        if isinstance(conteudo.get("data"), dict) else None
    }


def endpoint_ok(rota, sgbd, antes, durante, depois):
    afetado = sgbd in ENDPOINTS.get(rota, set())

    if not afetado:
        ok = durante["status"] == 200
    elif rota in DEGRADAM:
        ok = (durante["status"] == 200
              and (durante.get("total_falhas") or 0) > 0)
    else:
        ok = durante["status"] != 200

    return ok and antes == 200 and depois == 200


def matriz(base):
    return {rota: requisicao(base, "GET", rota) for rota in ENDPOINTS}


def docker(*argumentos):
    subprocess.run(["docker", *argumentos], check=True,
                   capture_output=True, text=True)


def aguardar_saude(base, limite_s=180):
    inicio = time.perf_counter()

    while time.perf_counter() - inicio < limite_s:
        if requisicao(base, "GET", "/health", timeout=10)["status"] == 200:
            return round(time.perf_counter() - inicio, 1)
        time.sleep(1)

    raise TimeoutError(f"/health nao voltou a 200 em {limite_s} s")


def preparar_compra(base):
    """Escolhe um cliente e um produto com estoque da base carregada."""
    clientes = requisicao_dados(base, "/clientes?regiao=Nordeste")
    produtos = requisicao_dados(base, "/produtos")

    produto = max(produtos, key=lambda p: p.get("estoque") or 0)

    if not clientes or (produto.get("estoque") or 0) < 5:
        raise RuntimeError("Base sem cliente/produto para a compra.")

    return {
        "id_cliente": clientes[0]["id_cliente"],
        "itens": [{"id_produto": produto["id_produto"], "quantidade": 1}]
    }


def requisicao_dados(base, rota):
    with urlopen(base + rota, timeout=60) as resposta:
        return json.load(resposta)["data"]


def comprar(base, compra, chave):
    return requisicao(
        base, "POST", "/compras", compra,
        cabecalhos={"Idempotency-Key": chave}
    )


def simular(base, sgbd, compra):
    conteiner = CONTEINERES[sgbd]
    chave = f"falha-{sgbd}-{uuid.uuid4().hex[:8]}"
    resultado = {"sgbd": sgbd, "conteiner": conteiner}

    print(f"\n=== {sgbd}: estado inicial")
    resultado["antes"] = matriz(base)

    parado = False

    try:
        print(f"=== {sgbd}: docker stop {conteiner}")
        docker("stop", conteiner)
        parado = True
        resultado["parado_em"] = datetime.now().isoformat(timespec="seconds")

        resultado["durante"] = matriz(base)
        resultado["compra_durante"] = comprar(base, compra, chave)

        print(f"=== {sgbd}: docker start {conteiner}")
        docker("start", conteiner)
        parado = False
        resultado["religado_em"] = datetime.now().isoformat(
            timespec="seconds"
        )
        resultado["tempo_recuperacao_s"] = aguardar_saude(base)

    finally:
        if parado:
            # Garante que o ambiente nao fica com um SGBD desligado.
            docker("start", conteiner)

    resultado["depois"] = matriz(base)
    resultado["compra_repetida"] = comprar(base, compra, chave)
    resultado["chave_compra"] = chave

    return resultado


def resumir(resultado):
    sgbd = resultado["sgbd"]
    print(f"\n--- {sgbd} (recuperacao em "
          f"{resultado['tempo_recuperacao_s']} s)")
    print(f"{'endpoint':45} {'antes':>6} {'durante':>8} {'depois':>7}"
          f"  esperado")

    divergencias = 0

    for rota, dependencias in ENDPOINTS.items():
        antes = resultado["antes"][rota]["status"]
        durante = resultado["durante"][rota]["status"]
        depois = resultado["depois"][rota]["status"]
        afetado = sgbd in dependencias
        esperado = ("degradado" if rota in DEGRADAM else "indisponivel") \
            if afetado else "200"
        ok = endpoint_ok(rota, sgbd, antes,
                         resultado["durante"][rota], depois)
        divergencias += not ok
        print(f"{rota:45} {antes!s:>6} {durante!s:>8} {depois!s:>7}"
              f"  {esperado}{'' if ok else '  <-- DIVERGENTE'}")

    print("compra durante a falha:",
          resultado["compra_durante"]["status"],
          resultado["compra_durante"]["mensagem"],
          resultado["compra_durante"]["detalhes"])
    print("compra repetida apos recuperacao:",
          resultado["compra_repetida"]["status"],
          resultado["compra_repetida"]["mensagem"],
          resultado["compra_repetida"]["estado"])

    resultado["divergencias"] = divergencias

    return divergencias


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--base-url", default="http://localhost:8000")
    parser.add_argument("--sgbd", choices=sorted(CONTEINERES),
                        action="append")
    parser.add_argument("--saida", type=Path, default=SAIDA_PADRAO)
    args = parser.parse_args()

    aguardar_saude(args.base_url)
    compra = preparar_compra(args.base_url)

    resultados = []
    divergencias = 0

    for sgbd in args.sgbd or ["postgresql", "mysql", "mongodb"]:
        resultado = simular(args.base_url, sgbd, compra)
        divergencias += resumir(resultado)
        resultados.append(resultado)

    args.saida.write_text(json.dumps({
        "issue": 30,
        "data_execucao": datetime.now().isoformat(timespec="seconds"),
        "compra": compra,
        "endpoints": {r: sorted(d) for r, d in ENDPOINTS.items()},
        "resultados": resultados,
        "total_divergencias": divergencias
    }, indent=2, ensure_ascii=False))

    print(f"\nDivergencias: {divergencias}")
    print(f"Arquivo: {args.saida}")

    raise SystemExit(1 if divergencias else 0)


if __name__ == "__main__":
    main()
