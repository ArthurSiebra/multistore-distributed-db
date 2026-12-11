# Issue #32 - Metricas Prometheus no gateway

## 1. Objetivo

Publicar metricas de consultas, latencia, saude dos SGBDs
e transacoes Saga no formato do Prometheus.

## 2. Implementacoes

- Dependencia `prometheus-client==0.21.1`.
- Modulo `gateway/monitoring/metrics.py` com as definicoes
  das metricas e funcoes de registro.
- Middleware HTTP `MetricsMiddleware` registrado em
  `gateway/main.py`.
- Endpoint `GET /metrics` (fora da documentacao OpenAPI).
- Acessos a fragmentos instrumentados no ponto unico
  `registrar_acesso` (`gateway/distribution/logging.py`),
  sem alterar adapters ou roteamento.
- Saude atualizada a cada chamada de `GET /health`.
- Estado final de cada compra registrado em `POST /compras`.
- Healthcheck do gateway no Compose chamando `/health`
  a cada 15 segundos, mantendo o indicador de saude atualizado.

## 3. Metricas publicadas

| Metrica | Tipo | Rotulos |
|---|---|---|
| `multistore_http_requests_total` | Counter | metodo, rota, status |
| `multistore_http_request_duration_seconds` | Histogram | metodo, rota |
| `multistore_fragment_access_total` | Counter | entidade, fragmento, sgbd, operacao, status |
| `multistore_fragment_access_duration_seconds` | Histogram | sgbd |
| `multistore_sgbd_up` | Gauge | sgbd |
| `multistore_saga_total` | Counter | estado |

## 4. Decisoes

- O rotulo `rota` usa o template da rota FastAPI
  (`/clientes/{identificador}`), evitando uma serie por ID.
- Caminhos inexistentes sao agrupados em `rota="nao_mapeada"`.
- Excecoes nao tratadas sao contadas com `status="500"`.
- Apenas acessos concluidos (`sucesso`, `falha`, `excecao`)
  sao contados; o registro `iniciado` e ignorado.
- Os cinco estados da Saga iniciam em zero, para que
  `increase()` contabilize a primeira compra de cada estado.
- `multistore_saga_total` conta respostas de `/compras`,
  incluindo repeticoes idempotentes da mesma chave.

## 5. Testes

`tests/test_metrics.py` - 13 testes unitarios:

- contagem por rota e status;
- template da rota com parametro;
- histograma de latencia;
- rota inexistente agrupada em `nao_mapeada`;
- excecao contada como 500;
- `/metrics` exposto e fora do OpenAPI;
- contagem e duracao dos acessos a fragmentos;
- acesso `iniciado` nao contabilizado;
- gauge de saude atualizado por `/health`;
- estados da Saga iniciados em zero;
- compra registra o estado retornado pela Saga.

Regressao: 382 aprovados, 37 ignorados, 0 falhas.

## 6. Scraping real

Prometheus configurado em `monitoring/prometheus/prometheus.yml`
(intervalo de 5 segundos):

| Alvo | Estado |
|---|---|
| `http://gateway:8000/metrics` | up |

Consulta `sum by (sgbd) (multistore_fragment_access_total)`
apos trafego de teste:

| SGBD | Acessos |
|---|---:|
| postgresql | 768 |
| mysql | 615 |
| mongodb | 90 |

![Alvos do Prometheus](img/issue-32-prometheus-targets.png)

## 7. Limitacoes

As metricas ficam em memoria no processo do gateway e
reiniciam junto com ele; o Prometheus trata a reinicializacao
dos contadores nas funcoes `rate()` e `increase()`.

Com mais de um worker do Uvicorn seria necessario o modo
multiprocesso do `prometheus-client`; o projeto usa um worker.

## 8. Evidencias

- issue-32-metricas.txt
- img/issue-32-prometheus-targets.png

## 9. Conclusao

O gateway publica metricas de requisicoes, latencia, acessos
aos fragmentos, saude e Sagas, coletadas pelo Prometheus sem
alterar a logica de roteamento.
