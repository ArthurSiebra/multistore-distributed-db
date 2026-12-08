
import argparse
import json
import time

from datetime import datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


# Caminhos e configurações padrão
RAIZ_PROJETO = Path(__file__).resolve().parent.parent

ARQUIVO_PADRAO = (
    RAIZ_PROJETO / "data" / "gerados" / "dataset.json"
)

RELATORIO_PADRAO = (
    RAIZ_PROJETO / "docs" / "evidencias"
    / "issue-21-carga-gateway.json"
)

RELATORIO_AVALIACOES = (
    RAIZ_PROJETO / "docs" / "evidencias"
    / "issue-22-carga-avaliacoes.json"
)


# Ordem necessária por causa das dependências entre entidades.
ENTIDADES = [
    {
        "nome": "Cliente",
        "rota": "/clientes",
        "chave": "id_cliente"
    },
    {
        "nome": "Produto",
        "rota": "/produtos",
        "chave": "id_produto"
    },
    {
        "nome": "Pedido",
        "rota": "/pedidos",
        "chave": "id_pedido"
    },
    {
        "nome": "Item_Pedido",
        "rota": "/itens-pedido",
        "chave": "id_item"
    }
]


# Avaliações são armazenadas separadamente no MongoDB.
ENTIDADES_AVALIACAO = [
    {
        "nome": "Avaliacao",
        "rota": "/avaliacoes",
        "chave": "id_avaliacao"
    }
]


def carregar_dataset(caminho, entidades=ENTIDADES):
    """Lê e valida a estrutura básica do dataset JSON."""

    caminho = Path(caminho)

    if not caminho.exists():
        raise FileNotFoundError(
            f"Dataset não encontrado: {caminho}"
        )

    with caminho.open("r", encoding="utf-8") as arquivo:
        dados = json.load(arquivo)

    if not isinstance(dados, dict):
        raise ValueError(
            "O dataset precisa ser um objeto JSON."
        )

    for entidade in entidades:
        nome = entidade["nome"]

        if nome not in dados:
            raise ValueError(
                f"Entidade ausente no dataset: {nome}"
            )

        if not isinstance(dados[nome], list):
            raise ValueError(
                f"Os registros de {nome} precisam estar em uma lista."
            )

        if not dados[nome]:
            raise ValueError(
                f"A entidade {nome} não possui registros."
            )

    return dados


def validar_dataset(dados, entidades=ENTIDADES):
    """Valida a estrutura, os IDs e as referências do dataset."""

    for entidade in entidades:
        nome = entidade["nome"]

        if nome not in dados:
            raise ValueError(
                f"Entidade ausente no dataset: {nome}"
            )

        if not isinstance(dados[nome], list):
            raise ValueError(
                f"Os registros de {nome} precisam estar em uma lista."
            )

        if not dados[nome]:
            raise ValueError(
                f"A entidade {nome} não possui registros."
            )

    def validar_ids(registros, chave, entidade):
        ids = [registro.get(chave) for registro in registros]

        if any(
            not isinstance(identificador, int)
            or isinstance(identificador, bool)
            or identificador <= 0
            for identificador in ids
        ):
            raise ValueError(
                f"Existem IDs inválidos em {entidade}."
            )

        if len(ids) != len(set(ids)):
            raise ValueError(
                f"Existem IDs duplicados em {entidade}."
            )

        return set(ids)

    # Validação específica da carga de avaliações.
    if any(
        entidade["nome"] == "Avaliacao"
        for entidade in entidades
    ):
        for nome in ("Cliente", "Produto"):
            if nome not in dados:
                raise ValueError(
                    f"Entidade necessária para validar avaliações: {nome}"
                )

            if not isinstance(dados[nome], list) or not dados[nome]:
                raise ValueError(
                    f"A entidade {nome} não possui registros válidos."
                )

        ids_clientes = validar_ids(
            dados["Cliente"], "id_cliente", "Cliente"
        )

        ids_produtos = validar_ids(
            dados["Produto"], "id_produto", "Produto"
        )

        validar_ids(
            dados["Avaliacao"],
            "id_avaliacao",
            "Avaliacao"
        )

        for avaliacao in dados["Avaliacao"]:
            id_cliente = avaliacao.get("id_cliente")
            id_produto = avaliacao.get("id_produto")

            if (
                not isinstance(id_cliente, int)
                or isinstance(id_cliente, bool)
                or id_cliente <= 0
                or id_cliente not in ids_clientes
            ):
                raise ValueError(
                    f"Avaliação {avaliacao.get('id_avaliacao')} "
                    "referencia um cliente inexistente ou inválido."
                )

            if (
                not isinstance(id_produto, int)
                or isinstance(id_produto, bool)
                or id_produto <= 0
                or id_produto not in ids_produtos
            ):
                raise ValueError(
                    f"Avaliação {avaliacao.get('id_avaliacao')} "
                    "referencia um produto inexistente ou inválido."
                )

        # Validar entidades relacionais e suas referencias.
        validar_dataset(dados, ENTIDADES)

        status_validos = {
            "pago",
            "confirmado",
            "enviado",
            "entregue"
        }

        pedidos_validos = {
            pedido["id_pedido"]: pedido
            for pedido in dados["Pedido"]
            if isinstance(pedido.get("status"), str)
            and pedido["status"].strip().casefold()
            in status_validos
        }

        compras_validas = {
            (
                pedidos_validos[item["id_pedido"]]["id_cliente"],
                item["id_produto"]
            )
            for item in dados["Item_Pedido"]
            if item["id_pedido"] in pedidos_validos
        }

        for avaliacao in dados["Avaliacao"]:

            chave = (
                avaliacao["id_cliente"],
                avaliacao["id_produto"]
            )

            if chave not in compras_validas:

                raise ValueError(
                    f"Avaliacao {avaliacao['id_avaliacao']} "
                    "nao possui compra verificada."
                )

        return True

    # Validação original das quatro entidades.
    clientes = dados["Cliente"]
    produtos = dados["Produto"]
    pedidos = dados["Pedido"]
    itens = dados["Item_Pedido"]

    ids_clientes = validar_ids(
        clientes, "id_cliente", "Cliente"
    )

    ids_produtos = validar_ids(
        produtos, "id_produto", "Produto"
    )

    ids_pedidos = validar_ids(
        pedidos, "id_pedido", "Pedido"
    )

    validar_ids(itens, "id_item", "Item_Pedido")

    for pedido in pedidos:
        if pedido.get("id_cliente") not in ids_clientes:
            raise ValueError(
                f"Pedido {pedido.get('id_pedido')} "
                "referencia um cliente inexistente."
            )

    for item in itens:
        if item.get("id_pedido") not in ids_pedidos:
            raise ValueError(
                f"Item {item.get('id_item')} "
                "referencia um pedido inexistente."
            )

        if item.get("id_produto") not in ids_produtos:
            raise ValueError(
                f"Item {item.get('id_item')} "
                "referencia um produto inexistente."
            )

    return True


def enviar_registro(base_url, rota, registro, timeout):
    """Envia um registro individual para o gateway."""

    url = base_url.rstrip("/") + rota

    corpo = json.dumps(
        registro,
        ensure_ascii=False
    ).encode("utf-8")

    requisicao = Request(
        url,
        data=corpo,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json"
        },
        method="POST"
    )

    try:
        with urlopen(requisicao, timeout=timeout) as resposta:
            resultado = json.loads(
                resposta.read().decode("utf-8")
            )

            if not resultado.get("success", False):
                return False, resultado

            return True, None

    except HTTPError as erro:
        corpo_erro = erro.read().decode(
            "utf-8", errors="replace"
        )

        return False, {
            "status": erro.code,
            "erro": corpo_erro
        }

    except (URLError, TimeoutError, OSError) as erro:
        return False, {
            "erro": str(erro)
        }

    except (json.JSONDecodeError, UnicodeDecodeError) as erro:
        return False, {
            "erro": f"Resposta inválida do gateway: {erro}"
        }


def processar_entidade(
    entidade,
    registros,
    base_url,
    lote,
    timeout
):
    """Envia todos os registros de uma entidade."""

    nome = entidade["nome"]
    rota = entidade["rota"]

    total = len(registros)
    sucessos = 0
    falhas = 0
    erros = []

    inicio = time.perf_counter()

    print(f"\n=== CARREGANDO {nome.upper()} ===")
    print(f"Total de registros: {total}")

    for indice, registro in enumerate(registros, start=1):

        sucesso, erro = enviar_registro(
            base_url,
            rota,
            registro,
            timeout
        )

        if sucesso:
            sucessos += 1
        else:
            falhas += 1

            erros.append({
                "indice": indice,
                "id": registro.get(entidade["chave"]),
                "detalhe": erro
            })

        if indice % lote == 0 or indice == total:
            print(
                f"{nome}: {indice}/{total} | "
                f"Sucessos: {sucessos} | "
                f"Falhas: {falhas}"
            )

    duracao = time.perf_counter() - inicio

    print(
        f"Finalizado: {nome} | "
        f"Tempo: {duracao:.2f}s"
    )

    return {
        "total": total,
        "sucessos": sucessos,
        "falhas": falhas,
        "duracao_segundos": round(duracao, 2),
        "erros": erros
    }


def salvar_relatorio(relatorio, caminho):
    """Salva os resultados da execução em JSON."""

    caminho = Path(caminho)
    caminho.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    with caminho.open("w", encoding="utf-8") as arquivo:
        json.dump(
            relatorio,
            arquivo,
            ensure_ascii=False,
            indent=4
        )

    print(f"\nRelatório salvo em: {caminho}")


def executar_carga(args):
    """Coordena a validação e a carga dos registros."""

    somente_avaliacoes = getattr(
        args, "somente_avaliacoes", False
    )

    if somente_avaliacoes:
        entidades = ENTIDADES_AVALIACAO
        numero_issue = 22
        relatorio_padrao = RELATORIO_AVALIACOES
        print("=== ISSUE 22: CARGA DE AVALIACOES ===")
    else:
        entidades = ENTIDADES
        numero_issue = 21
        relatorio_padrao = RELATORIO_PADRAO
        print("=== ISSUE 21: CARGA VIA GATEWAY ===")

    dados = carregar_dataset(args.arquivo, entidades)

    validar_dataset(dados, entidades)

    print("\nDataset validado com sucesso!")

    quantidades = {
        entidade["nome"]: len(dados[entidade["nome"]])
        for entidade in entidades
    }

    total_registros = sum(quantidades.values())

    print("\n=== RESUMO DO DATASET ===")

    for nome, quantidade in quantidades.items():
        print(f"{nome}: {quantidade}")

    print(f"Total lógico: {total_registros}")

    if args.validar:
        print("\nModo de validação: nenhuma requisição foi enviada.")
        return

    if not somente_avaliacoes and total_registros < 10000:
        raise ValueError(
            "O dataset possui menos de 10.000 registros."
        )

    inicio = time.perf_counter()

    resultados = {}

    for entidade in entidades:

        nome = entidade["nome"]

        resultados[nome] = processar_entidade(
            entidade=entidade,
            registros=dados[nome],
            base_url=args.base_url,
            lote=args.lote,
            timeout=args.timeout
        )

        # Se houver falhas, interrompe as próximas entidades.
        if resultados[nome]["falhas"] > 0:
            print(
                f"\nCarga interrompida após falhas em {nome}."
            )
            break

    duracao_total = time.perf_counter() - inicio

    total_sucessos = sum(
        resultado["sucessos"]
        for resultado in resultados.values()
    )

    total_falhas = sum(
        resultado["falhas"]
        for resultado in resultados.values()
    )

    relatorio = {
        "issue": numero_issue,
        "data_execucao": datetime.now().isoformat(
            timespec="seconds"
        ),
        "base_url": args.base_url,
        "arquivo_dataset": str(args.arquivo),
        "total_planejado": total_registros,
        "total_processado": total_sucessos + total_falhas,
        "total_sucessos": total_sucessos,
        "total_falhas": total_falhas,
        "duracao_total_segundos": round(
            duracao_total, 2
        ),
        "resultados": resultados
    }

    print("\n=== RESULTADO FINAL ===")
    print(f"Registros enviados com sucesso: {total_sucessos}")
    print(f"Falhas: {total_falhas}")
    print(f"Tempo total: {duracao_total:.2f}s")

    caminho_relatorio = (
        args.relatorio
        if args.relatorio is not None
        else relatorio_padrao
    )

    salvar_relatorio(
        relatorio,
        caminho_relatorio
    )


def main():
    parser = argparse.ArgumentParser(
        description="Carga de dados pelo gateway MultiStore."
    )

    parser.add_argument(
        "--arquivo",
        type=Path,
        default=ARQUIVO_PADRAO,
        help="Caminho do dataset JSON."
    )

    parser.add_argument(
        "--relatorio",
        type=Path,
        default=None,
        help="Caminho do relatório JSON."
    )

    parser.add_argument(
        "--base-url",
        default="http://localhost:8000",
        help="Endereço do gateway."
    )

    parser.add_argument(
        "--lote",
        type=int,
        default=100,
        help="Quantidade de registros entre atualizações de progresso."
    )

    parser.add_argument(
        "--timeout",
        type=int,
        default=30,
        help="Tempo máximo de espera por requisição, em segundos."
    )

    parser.add_argument(
        "--validar",
        action="store_true",
        help="Valida o dataset sem enviar registros."
    )

    parser.add_argument(
        "--somente-avaliacoes",
        action="store_true",
        help="Carrega exclusivamente as avaliações."
    )

    args = parser.parse_args()

    if args.lote <= 0:
        parser.error("--lote precisa ser maior que zero.")

    if args.timeout <= 0:
        parser.error("--timeout precisa ser maior que zero.")

    try:
        executar_carga(args)
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as erro:
        parser.exit(1, f"\nERRO: {erro}\n")


if __name__ == "__main__":
    main()
