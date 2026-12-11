# Evidencia - Issue #29: testes de integracao end-to-end

**Data:** 11/12/2026
**Ambiente:** Docker Compose local (6 servicos), testes executados dentro
do conteiner `multistore-gateway`.

## Como reproduzir

```bash
scripts/executar_e2e.sh          # ambiente limpo -> base vazia -> carga -> base carregada
```

Ou, com a base ja carregada:

```bash
docker exec -e RUN_E2E_INTEGRATION=1 -e RUN_CRUD_INTEGRATION=1 \
  -e RUN_AGREGACAO_INTEGRATION=1 -e RUN_COMPRA_INTEGRATION=1 \
  -e RUN_STATS_INTEGRATION=1 -e RUN_POSTGRES_INTEGRATION=1 \
  -e RUN_RECONSTRUCAO_INTEGRATION=1 -e RUN_RANKING_INTEGRATION=1 \
  multistore-gateway python -m unittest tests.test_e2e_fluxo \
  tests.test_crud_http tests.test_agregacao_http \
  tests.test_compra_verificada_http tests.test_stats_http \
  tests.test_postgresql_adapter tests.test_reconstrucao_http \
  tests.test_ranking_http -v
```

## Resultados

| Execucao | Base | Resultado | Arquivo |
|---|---|---|---|
| `executar_e2e.sh` completo (10/12) | vazia (fase A) | 36 testes, 1 falha + 1 erro intermitentes | `issue-29-e2e.txt` |
| `executar_e2e.sh` completo (10/12) | carregada (fase B) | 20 testes, 1 falha (avaliacoes nao carregadas) | `issue-29-e2e.txt` |
| Integracao no conteiner, codigo final (11/12) | carregada, 12.000 registros | **46 testes, OK** | `issue-29-integracao-base-carregada.txt` |

A falha da fase B foi corrigida em `fix/e2e-carga-avaliacoes` (o script
passou a carregar as avaliacoes). As duas falhas da fase A (conexao
PostgreSQL recusada apos 4,2 s e timeout de 30 s) ocorreram com o host
sobrecarregado pela carga paralela; o log do PostgreSQL nao registrou
erro e elas nao se repetiram nas execucoes seguintes.

## Defeitos encontrados pelos testes

1. **E-mail unico so por fragmento** - dois clientes de regioes
   diferentes podiam ter o mesmo e-mail. Corrigido no gateway
   (`fix/email-cliente-unico-global`).
2. **Semantica de filtro diferente entre SGBDs** - a collation padrao do
   MySQL (`utf8mb4_0900_ai_ci`) ignora caixa e acentos, o PostgreSQL nao.
   `GET /agregacao/faturamento/total?status=pendente` devolvia 323 pedidos
   (so os fragmentos MySQL) e `status=Pendente` devolvia 595. O adapter
   MySQL passou a comparar texto com `BINARY`; agora `pendente` devolve 0
   em todos os fragmentos e `Pendente` devolve 595.
   Encontrado por `test_agregacao_http.test_filtro_pendente`.
3. **Saga com PostgreSQL parado respondia 500** - `SagaRepository` e
   `IdentificadorService` convertiam a falha de conexao em
   `DATABASE_ERROR`. Agora respondem `CONNECTION_ERROR` (503).
   Encontrado pela simulacao da Issue #30; teste em
   `tests/test_erros_conexao.py`.

## Pendencia

Reexecutar `scripts/executar_e2e.sh` completo em ambiente limpo (cerca de
40 minutos, a maior parte na carga) para registrar uma execucao unica
totalmente verde.
