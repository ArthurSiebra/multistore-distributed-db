# Evidencia - Issue #30: simulacao de falha e recuperacao

**Data:** 11/12/2026  
**Comando:** `python3 scripts/simular_falha.py --sgbd <sgbd> --saida docs/evidencias/issue-30-falha-<sgbd>.json`

Cada SGBD foi parado com `docker stop` com a base carregada; 13 endpoints foram consultados antes, durante e depois da falha, e uma compra (Saga) foi enviada durante a falha e repetida com a mesma `Idempotency-Key` apos `docker start`.

| SGBD parado | Indisponiveis | Mantidos (200) | Compra durante | Compra repetida | Recuperacao | Divergencias |
|---|---|---|---|---|---|---|
| postgresql | 9 | 4 | 503 CONNECTION_ERROR | 200 CONCLUIDA | 1.1 s | 0 |
| mysql | 8 | 5 | 503 CONNECTION_ERROR | 200 CONCLUIDA | 2.1 s | 0 |
| mongodb | 3 | 10 | 200  | 200 CONCLUIDA | 4.4 s | 0 |

Matriz completa por endpoint: `issue-30-<sgbd>.log` e `issue-30-falha-<sgbd>.json`.

## Observacoes

- Endpoints que dependem so de SGBDs ativos continuaram respondendo (ex.: `/clientes?regiao=Sul` com o PostgreSQL parado).
- `/stats` degrada em vez de falhar: responde 200 e informa os fragmentos inacessiveis em `data.resumo.total_falhas`; o script valida esse campo.
- A primeira execucao revelou que a compra com o PostgreSQL parado respondia **500 DATABASE_ERROR**. A Saga e o gerador de identificadores passaram a mapear falha de conexao para `CONNECTION_ERROR` (503) - teste `tests/test_erros_conexao.py`.
- Apos `docker start`, todos os endpoints voltaram a 200 sem reiniciar o gateway (conexoes abertas por operacao).

![Grafana apos as simulacoes](img/issue-30-grafana-apos-falhas.png)
