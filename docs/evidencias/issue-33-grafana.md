# Issue #33 - Dashboard Grafana provisionado

## 1. Objetivo

Disponibilizar um dashboard pronto, criado por arquivos de
provisionamento, sem configuracao manual.

## 2. Implementacoes

Servicos adicionados ao `docker-compose.yml`:

| Servico | Imagem | Porta |
|---|---|---|
| prometheus | prom/prometheus:v3.0.1 | `${PROMETHEUS_PORT}` (9090) |
| grafana | grafana/grafana:11.4.0 | `${GRAFANA_PORT}` (3000) |

Arquivos de provisionamento:

```
monitoring/
  prometheus/prometheus.yml
  grafana/
    provisioning/datasources/prometheus.yml
    provisioning/dashboards/dashboards.yml
    dashboards/multistore.json
```

- Datasource `multistore-prometheus` criado automaticamente.
- Dashboard `MultiStore - Visao Geral` (uid
  `multistore-overview`) na pasta `MultiStore`, definido como
  pagina inicial.
- Acesso anonimo somente leitura (Viewer) para a demonstracao;
  administracao protegida por `GRAFANA_ADMIN_USER` e
  `GRAFANA_ADMIN_PASSWORD` do `.env`.
- Volumes `prometheus_data` e `grafana_data`.
- Healthchecks em todos os servicos.

## 3. Paineis

| Painel | Tema |
|---|---|
| Saude dos SGBDs | Saude |
| Requisicoes com erro 5xx | Saude |
| Requisicoes atendidas | Volume |
| Requisicoes por segundo por rota | Volume |
| Latencia p95 por rota | Latencia |
| Distribuicao de acessos por SGBD | Distribuicao |
| Acessos por fragmento | Distribuicao |
| Latencia p95 de acesso aos fragmentos por SGBD | Latencia |
| Transacoes Saga por estado | Transacoes |
| Falhas de acesso a fragmentos | Saude |

## 4. Validacao

```
docker compose config -q      -> configuracao valida
docker compose up -d --build  -> 6 conteineres healthy
GET /api/datasources          -> Prometheus (multistore-prometheus)
GET /api/dashboards/uid/multistore-overview
                              -> provisionado: True, pode editar: False
```

Trafego usado na captura: testes de integracao HTTP
existentes, consultas repetidas aos endpoints e compras
reais via `POST /compras` (3 concluidas e 1 compensada
por estoque insuficiente).

![Dashboard MultiStore](img/issue-33-grafana-dashboard.png)

Leitura do dashboard na captura:

- Os tres SGBDs estao `UP` e nao houve respostas 5xx.
- PostgreSQL recebeu 53% dos acessos a fragmentos, MySQL 40%
  e MongoDB 7%.
- `PROD_COMERCIAL` e `PROD_OPERACIONAL` tem o mesmo volume,
  refletindo a juncao vertical do Produto.
- Sagas: 3 concluidas e 1 compensada.

## 5. Limitacoes

O acesso anonimo deve ser desativado fora do ambiente
academico (`GF_AUTH_ANONYMOUS_ENABLED=false`).

Os paineis de janela usam `increase()` sobre o intervalo
selecionado e mostram valores aproximados (extrapolacao
do Prometheus).

## 6. Evidencias

- issue-33-grafana.txt
- img/issue-33-grafana-dashboard.png

## 7. Execucao

```bash
cp .env.example .env
docker compose up -d --build
# Grafana:    http://localhost:3000
# Prometheus: http://localhost:9090
```

## 8. Conclusao

O dashboard e criado automaticamente no `docker compose up`
e exibe distribuicao, saude, latencia e transacoes do sistema.
