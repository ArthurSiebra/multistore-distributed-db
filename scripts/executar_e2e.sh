#!/usr/bin/env bash
# Issue #29 - Testes de integracao end-to-end com Docker.
#
# Fluxo:
#   1. Ambiente limpo (docker compose down -v / up --build).
#   2. Fase A - base vazia: CRUD, e2e, agregacao, compra verificada,
#      stats e adapter PostgreSQL.
#   3. Carga do dataset sintetico (Issues #20 e #21) pelo gateway.
#   4. Fase B - base carregada: reconstrucao, ranking, e2e e stats.
#
# Uso:
#   scripts/executar_e2e.sh                 # fluxo completo
#   SEM_CARGA=1 scripts/executar_e2e.sh     # somente a fase A
#   MANTER_AMBIENTE=1 scripts/executar_e2e.sh  # nao recria o ambiente
#
# Saida completa: docs/evidencias/issue-29-e2e.txt

set -uo pipefail

cd "$(dirname "$0")/.."

PYTHON="${PYTHON:-python3}"
GATEWAY="${GATEWAY:-multistore-gateway}"
BASE_URL="${BASE_URL:-http://localhost:8000}"
SAIDA="${SAIDA:-docs/evidencias/issue-29-e2e.txt}"
DATASET="data/gerados/dataset.json"
FALHAS=0

exec > >(tee "$SAIDA") 2>&1

etapa() {
    echo
    echo "=================================================="
    echo "$(date '+%Y-%m-%d %H:%M:%S') | $*"
    echo "=================================================="
}

aguardar_gateway() {
    local limite=$((SECONDS + 300))

    until curl -sf "$BASE_URL/health" > /dev/null; do
        if (( SECONDS > limite )); then
            echo "ERRO: gateway nao ficou saudavel em 300 s"
            docker compose ps
            exit 1
        fi
        sleep 3
    done

    curl -s "$BASE_URL/health"
    echo
}

testes_no_gateway() {
    # Os SGBDs nao expoem portas ao host; os testes rodam no conteiner.
    docker exec \
        -e RUN_E2E_INTEGRATION=1 \
        -e RUN_CRUD_INTEGRATION=1 \
        -e RUN_AGREGACAO_INTEGRATION=1 \
        -e RUN_COMPRA_INTEGRATION=1 \
        -e RUN_STATS_INTEGRATION=1 \
        -e RUN_POSTGRES_INTEGRATION=1 \
        -e RUN_RECONSTRUCAO_INTEGRATION=1 \
        -e RUN_RANKING_INTEGRATION=1 \
        "$GATEWAY" python -m unittest "$@" -v

    local codigo=$?

    if (( codigo != 0 )); then
        FALHAS=$((FALHAS + 1))
        echo ">>> FALHA no grupo: $*"
    fi
}

etapa "Versoes"
docker --version
docker compose version
git log -1 --format='commit %h %s' 2>/dev/null || true

if [[ "${MANTER_AMBIENTE:-0}" != "1" ]]; then
    etapa "Ambiente limpo: docker compose down -v"
    docker compose down -v --remove-orphans

    etapa "docker compose up -d --build"
    docker compose up -d --build
fi

etapa "Aguardando /health"
inicio=$SECONDS
aguardar_gateway
echo "Gateway saudavel em $((SECONDS - inicio)) s"
docker compose ps --format "table {{.Name}}\t{{.Status}}"

etapa "Fase A - base vazia"
testes_no_gateway \
    tests.test_e2e_fluxo \
    tests.test_crud_http \
    tests.test_agregacao_http \
    tests.test_compra_verificada_http \
    tests.test_stats_http \
    tests.test_postgresql_adapter

if [[ "${SEM_CARGA:-0}" == "1" ]]; then
    etapa "Carga ignorada (SEM_CARGA=1)"
else
    etapa "Geracao do dataset (seed 42)"
    "$PYTHON" scripts/gerar_dados.py --saida "$DATASET"

    etapa "Carga pelo gateway"
    inicio=$SECONDS
    "$PYTHON" scripts/carregar_dados_gateway.py \
        --arquivo "$DATASET" \
        --base-url "$BASE_URL" \
        --lote 1000 \
        --relatorio /tmp/multistore-carga.json || FALHAS=$((FALHAS + 1))
    "$PYTHON" scripts/carregar_dados_gateway.py \
        --arquivo "$DATASET" \
        --base-url "$BASE_URL" \
        --lote 1000 \
        --somente-avaliacoes \
        --relatorio /tmp/multistore-carga-avaliacoes.json \
        || FALHAS=$((FALHAS + 1))
    echo "Carga concluida em $((SECONDS - inicio)) s"

    etapa "Fase B - base carregada"
    testes_no_gateway \
        tests.test_reconstrucao_http \
        tests.test_ranking_http \
        tests.test_e2e_fluxo \
        tests.test_stats_http

    etapa "Resumo de /stats"
    curl -s "$BASE_URL/stats" | "$PYTHON" -c '
import json, sys
dados = json.load(sys.stdin)["data"]
print("resumo:", json.dumps(dados["resumo"]))
for nome, entidade in dados["entidades"].items():
    totais = {f: v["total"] for f, v in entidade["fragmentos"].items()}
    logico = entidade["total_logico"]
    print(f"{nome}: total_logico={logico} {totais}")
'
fi

etapa "Resultado"
if (( FALHAS == 0 )); then
    echo "E2E APROVADO: todos os grupos passaram"
else
    echo "E2E REPROVADO: $FALHAS grupo(s) com falha"
fi

exit $(( FALHAS > 0 ))
