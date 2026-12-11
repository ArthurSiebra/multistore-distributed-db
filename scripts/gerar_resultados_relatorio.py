"""Gera os numeros e tabelas LaTeX do relatorio (#34) e dos slides (#35).

Le as evidencias das Issues #30 e #31 e escreve, em docs/relatorio/:
resultados.tex, tabela-falhas.tex, tabela-falhas-slide.tex,
tabela-desempenho.tex e tabela-desempenho-slide.tex.

Uso:
    python3 scripts/gerar_resultados_relatorio.py \\
        --unit 400 --cobertura 81 --integracao 46
"""

import argparse
import json

from pathlib import Path

EVIDENCIAS = Path("docs/evidencias")
SAIDA = Path("docs/relatorio")
SGBDS = ("postgresql", "mysql", "mongodb")
NOMES = {"postgresql": "PostgreSQL", "mysql": "MySQL", "mongodb": "MongoDB"}


def tex(texto):
    return str(texto).replace("_", r"\_").replace("%", r"\%")


def numero(valor):
    return f"{valor:,.0f}".replace(",", ".")


def decimal(valor, casas=1):
    return f"{valor:.{casas}f}".replace(".", ",")


def resumo_falha(sgbd):
    dados = json.loads(
        (EVIDENCIAS / f"issue-30-falha-{sgbd}.json").read_text()
    )
    resultado = dados["resultados"][0]
    durante = resultado["durante"]

    return {
        "sgbd": sgbd,
        "afetados": sum(1 for r in durante.values() if r["status"] != 200),
        "mantidos": sum(1 for r in durante.values() if r["status"] == 200),
        "total": len(durante),
        "recuperacao_s": resultado.get("tempo_recuperacao_s"),
        "compra": resultado["compra_durante"]["status"],
        "compra_repetida": resultado["compra_repetida"]["estado"],
        "divergencias": dados["total_divergencias"],
    }


def tabela_falhas(resumos, slide=False):
    linhas = [
        r"\begin{tabular}{@{}lccccc@{}}",
        r"\toprule",
        r"SGBD parado & Indisp. & Mantidos & Compra & Recuperação"
        r" & Diverg. \\",
        r"\midrule",
    ]

    for r in resumos:
        recuperacao = (
            decimal(r["recuperacao_s"]) + " s"
            if r["recuperacao_s"] is not None else "--"
        )
        linhas.append(
            f"{NOMES[r['sgbd']]} & {r['afetados']} & {r['mantidos']} & "
            f"{r['compra']} & {recuperacao} & {r['divergencias']} \\\\"
        )

    linhas += [r"\bottomrule", r"\end{tabular}"]
    corpo = "\n".join(linhas)

    if slide:
        return corpo + "\n"

    return (
        "\\begin{table}[ht]\n\\centering\n"
        "\\caption{Endpoints durante a parada de cada SGBD (13 consultados;"
        " Compra = status HTTP de \\texttt{POST /compras} durante a falha).}\n"
        "\\label{tab:falhas}\n\\small\n" + corpo + "\n\\end{table}\n"
    )


def tabela_desempenho(dados, slide=False):
    cenarios = dados["resultados"]

    if slide:
        escolhidos = {
            "clientes_regional", "clientes_global", "pedidos_regional",
            "pedidos_global", "faturamento_regional", "faturamento_global",
            "compra_saga",
        }
        cenarios = [c for c in cenarios if c["cenario"] in escolhidos]

    linhas = [
        r"\begin{tabular}{@{}lrrr@{}}",
        r"\toprule",
        r"Cenário & Frag./req. & Mediana (ms) & p95 (ms) \\",
        r"\midrule",
    ]

    for c in cenarios:
        linhas.append(
            f"{tex(c['cenario'])} & "
            f"{decimal(c['fragmentos_por_requisicao'])} & "
            f"{decimal(c['mediana_ms'])} & {decimal(c['p95_ms'])} \\\\"
        )

    linhas += [r"\bottomrule", r"\end{tabular}"]
    corpo = "\n".join(linhas)

    if slide:
        return corpo + "\n"

    return (
        "\\begin{table}[ht]\n\\centering\n"
        "\\caption{Latência fim a fim e fragmentos acessados por cenário.}\n"
        "\\label{tab:desempenho}\n\\small\n" + corpo + "\n\\end{table}\n"
    )


def texto_desempenho(dados):
    partes = []

    for c in dados["comparacoes"]:
        nome = c["regional"].replace("_regional", "")
        partes.append(
            f"{tex(nome)}: {decimal(c['mediana_regional_ms'])} ms contra "
            f"{decimal(c['mediana_global_ms'])} ms "
            f"({decimal(c['reducao_mediana_pct'])}\\% menor)"
        )

    return (
        "Com o \\emph{pruning}, as consultas regionais acessaram 1 dos 5 "
        "fragmentos e tiveram mediana menor que a das globais: "
        + "; ".join(partes) + ". A compra (Saga) foi o cenário mais caro, "
        "por gravar plano, reserva, pedido e itens em dois SGBDs."
    )


def resultados_tex(args, resumos, dados):
    compra = {r["sgbd"]: r["compra"] for r in resumos}
    registros = sum(dados["base"].values())

    macros = {
        "resUnitTotal": str(args.unit),
        "resCobertura": f"{args.cobertura}\\%",
        "resEtoETotal": f"{args.integracao} de {args.integracao}",
        "resRegistros": numero(registros),
        "resAmostras": str(dados["metodo"]["amostras"]),
        "resFalhaStatus": "503",
        "resFalhaCompra": (
            "A compra enviada durante a falha recebeu "
            f"{compra['postgresql']} com o PostgreSQL parado e "
            f"{compra['mysql']} com o MySQL parado, sem efeitos parciais, "
            "e foi concluída ao ser repetida com a mesma chave de "
            "idempotência; com o MongoDB parado ela seguiu normalmente "
            f"({compra['mongodb']}), pois não depende de avaliações."
        ),
        "resDesempenhoTexto": texto_desempenho(dados),
    }

    linhas = ["% Gerado por scripts/gerar_resultados_relatorio.py"]
    linhas += [
        f"\\newcommand{{\\{nome}}}{{{valor}}}"
        for nome, valor in macros.items()
    ]

    return "\n".join(linhas) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--unit", type=int, required=True)
    parser.add_argument("--cobertura", type=int, required=True)
    parser.add_argument("--integracao", type=int, required=True)
    args = parser.parse_args()

    resumos = [resumo_falha(sgbd) for sgbd in SGBDS]
    dados = json.loads(
        (EVIDENCIAS / "issue-31-desempenho.json").read_text()
    )

    arquivos = {
        "resultados.tex": resultados_tex(args, resumos, dados),
        "tabela-falhas.tex": tabela_falhas(resumos),
        "tabela-falhas-slide.tex": tabela_falhas(resumos, slide=True),
        "tabela-desempenho.tex": tabela_desempenho(dados),
        "tabela-desempenho-slide.tex": tabela_desempenho(dados, slide=True),
    }

    for nome, conteudo in arquivos.items():
        (SAIDA / nome).write_text(conteudo, encoding="utf-8")
        print("escrito:", SAIDA / nome)


if __name__ == "__main__":
    main()
