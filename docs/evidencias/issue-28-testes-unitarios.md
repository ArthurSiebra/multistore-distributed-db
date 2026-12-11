# Issue #28 - Testes unitarios de gateway, catalogo e adapters

## 1. Objetivo

Testar regras, validacoes e contratos do gateway de forma
isolada, sem depender dos SGBDs em execucao.

## 2. Situacao inicial

| Item | Valor |
|---|---:|
| Testes aprovados | 288 |
| Testes ignorados (integracao) | 36 |
| Falhas | 1 |
| Cobertura do pacote `gateway` | 59% |

A falha vinha de `tests/test_stats_http.py`, que acessava
`http://127.0.0.1:8000` sem a protecao por variavel de
ambiente usada pelos demais testes HTTP.

Routers, handlers de erro, `/health` e `main.py` estavam
com 0% de cobertura; o adapter PostgreSQL com 18%.

## 3. Implementacoes

- `pytest.ini` com `testpaths` e marcadores `unit` e
  `integration`.
- `tests/conftest.py` marca automaticamente cada teste:
  modulos `*_http`, `test_e2e*` e o adapter PostgreSQL real
  recebem `integration`; os demais recebem `unit`.
- `requirements-dev.txt` com `pytest`, `pytest-cov` e `httpx`.
- `tests/test_stats_http.py` protegido por
  `RUN_STATS_INTEGRATION=1`.
- Novos arquivos de teste:

| Arquivo | Escopo | Testes |
|---|---|---:|
| `test_exception_handlers.py` | Mapeamento de erros para HTTP | 11 |
| `test_health.py` | `/health` e checks dos tres SGBDs | 9 |
| `test_gateway_routers.py` | Routers CRUD, stats, agregacao, ranking, reconstrucao, compras e sagas | 26 |
| `test_crud_service.py` | CRUD global com registry em memoria | 18 |
| `test_postgresql_adapter_mock.py` | Adapter PostgreSQL com conexao simulada | 17 |
| **Total** | | **81** |

## 4. Cobertura por area

| Area | Itens verificados |
|---|---|
| Roteamento | Cliente Sul grava somente em `CLI_S`; consulta por regiao acessa um fragmento; item vai para o fragmento derivado do pedido |
| Fragmentacao | Produto grava `PROD_COMERCIAL` e `PROD_OPERACIONAL` com os atributos corretos; reconstrucao por juncao; inconsistencia vertical gera `PARTIAL_FAILURE`; ID duplicado entre fragmentos horizontais gera `DUPLICATE_KEY` |
| Erros | `VALIDATION_ERROR`→422, `DUPLICATE_KEY`→409, `RECORD_NOT_FOUND`→404, `CONNECTION_ERROR`→503, `DATABASE_ERROR`/`PARTIAL_FAILURE`/`FRAGMENT_NOT_FOUND`→500, erro generico sem vazar detalhes |
| Adapters simulados | Fragmento de outro SGBD, coluna invalida, update/delete sem filtro bloqueados, chave duplicada, queda de conexao, tempo limite |
| Saga (HTTP) | `CONCLUIDA`→200, `REJEITADA`→422, `COMPENSADA`→409, `FALHA_COMPENSACAO`/`RECUPERACAO_PENDENTE`→500, chave de idempotencia obrigatoria |

## 5. Validacao dos testes por mutacao

Como os testes cobrem codigo ja existente, cada grupo foi
validado alterando deliberadamente o codigo de producao
(alteracao revertida em seguida) e confirmando a falha:

| Mutacao | Resultado |
|---|---|
| `DUPLICATE_KEY` mapeado para 400 | 1 teste falhou |
| `COMPENSADA` mapeada para 400 | 1 teste falhou |
| `/health` com `any` no lugar de `all` | 1 teste falhou |
| Filtro de regiao de clientes ignorado | 1 teste falhou |
| `/sagas/{id}/etapas` sem verificar existencia | 1 teste falhou |
| Pedido aceito com regiao diferente do cliente | 1 teste falhou |
| Verificacao de consistencia vertical removida | 1 teste falhou |
| Atualizacao sem alteracao gravando no banco | 1 teste falhou |
| `UniqueViolation` sem tratamento | 1 teste falhou |
| `DELETE` sem filtro obrigatorio | 1 teste falhou |

## 6. Resultados

```
python -m pytest -q
369 passed, 37 skipped

python -m pytest -q -m unit
369 passed, 37 deselected

python -m pytest -q --cov=gateway
TOTAL 2682 517 81%
```

| Metrica | Antes | Depois |
|---|---:|---:|
| Testes aprovados | 288 | 369 |
| Falhas | 1 | 0 |
| Cobertura total | 59% | 81% |
| Routers | 0% | 79% a 100% |
| Handlers de erro | 0% | 100% |
| Adapter PostgreSQL | 18% | 77% |
| CRUD global | 46% | 86% |

## 7. Limitacoes

Os 37 testes ignorados sao de integracao e exigem o ambiente
Docker; sao executados na Issue #29.

Os repositorios de Saga e estoque continuam cobertos
principalmente pelos scripts de validacao com banco real
da Issue #27.

## 8. Evidencias

- issue-28-pytest.txt
- issue-28-cobertura.txt

## 9. Execucao

```bash
pip install -r requirements-dev.txt
python -m pytest -m unit
python -m pytest --cov=gateway --cov-report=term
```

## 10. Conclusao

A suite unitaria executa sem bancos, sem falhas, e cobre
roteamento, fragmentacao, erros e adapters simulados,
elevando a cobertura do gateway de 59% para 81%.
