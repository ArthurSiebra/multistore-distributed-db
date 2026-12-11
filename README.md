# multistore-distributed-db

Sistema de e-commerce multirregional com banco de dados distribuído,
fragmentação horizontal e vertical, integração PostgreSQL, MySQL e
MongoDB, gateway FastAPI e Docker.

Projeto da disciplina **Banco de Dados II**.

## Visão geral

O MultiStore distribui cinco entidades de um e-commerce que atende as
cinco regiões brasileiras entre três SGBDs heterogêneos. Um gateway
FastAPI oferece uma interface REST única: consulta o catálogo global,
decide quais fragmentos acessar, executa as operações nos adapters de
cada SGBD e reconstrói o resultado lógico.

```
Cliente HTTP ──> Gateway FastAPI ──> Catálogo + Roteador ──> Registry de adapters
                     │                                         ├─> PostgreSQL
                     │                                         ├─> MySQL
                     └─ /metrics ─> Prometheus ─> Grafana      └─> MongoDB
```

## Fragmentação e alocação

| Entidade | Fragmentação | Fragmentos | SGBD |
|---|---|---|---|
| Cliente | Horizontal primária (região) | `CLI_N`, `CLI_NE`, `CLI_CO` | PostgreSQL |
| | | `CLI_SE`, `CLI_S` | MySQL |
| Pedido | Horizontal primária (região) | `PED_N`, `PED_NE`, `PED_CO` | PostgreSQL |
| | | `PED_SE`, `PED_S` | MySQL |
| Item_Pedido | Horizontal derivada de Pedido | `ITEM_N`, `ITEM_NE`, `ITEM_CO` | PostgreSQL |
| | | `ITEM_SE`, `ITEM_S` | MySQL |
| Produto | Vertical | `PROD_COMERCIAL` (id, nome, categoria, preço) | PostgreSQL |
| | | `PROD_OPERACIONAL` (id, descrição, estoque) | MySQL |
| Avaliacao | Não fragmentada | `AVALIACAO` | MongoDB |

Catálogo: [`config/catalogo.json`](config/catalogo.json).
Provas de completude, disjunção e reconstrução:
[`docs/04-propriedades-fragmentacao.md`](docs/04-propriedades-fragmentacao.md).

## Pré-requisitos

- Docker 24+ com Docker Compose v2
- Python 3.12+ (apenas para scripts e testes no host)
- Portas livres: 8000 (gateway), 9090 (Prometheus), 3000 (Grafana)

## Como executar

```bash
cp .env.example .env          # valores de desenvolvimento
docker compose up -d --build  # 6 serviços com healthcheck
curl http://localhost:8000/health
```

| Serviço | Endereço |
|---|---|
| Gateway (Swagger) | http://localhost:8000/docs |
| Métricas | http://localhost:8000/metrics |
| Prometheus | http://localhost:9090 |
| Grafana (dashboard sem login) | http://localhost:3000 |

Os SGBDs não expõem portas ao host: todo acesso passa pelo gateway.
Para consultas diretas use `docker exec` (ver
[`docs/apresentacao/roteiro-demo.md`](docs/apresentacao/roteiro-demo.md)).

### Carga de dados (12.000 registros)

```bash
python3 scripts/gerar_dados.py                       # seed 42
python3 scripts/carregar_dados_gateway.py --lote 1000
```

### Parar

```bash
docker compose down       # mantém os dados
docker compose down -v    # remove os volumes
```

## Endpoints

| Método | Rota | Descrição |
|---|---|---|
| GET | `/health` | Saúde dos três SGBDs |
| CRUD | `/clientes`, `/produtos`, `/pedidos`, `/itens-pedido`, `/avaliacoes` | CRUD global com roteamento por fragmento |
| GET | `/clientes?regiao=Sul`, `/pedidos?regiao=Norte&status=pago` | Consultas com pruning de fragmentos |
| GET | `/stats` | Registros por fragmento, SGBD e entidade |
| GET | `/reconstrucao/{entidade}` | Reconstrução global (UNION / JOIN) |
| GET | `/agregacao/faturamento/{total,regiao,mes}` | Agregação distribuída |
| GET | `/ranking/produtos` | Consulta relacional SQL + MongoDB |
| POST | `/compras` | Compra multinó com Saga (cabeçalho `Idempotency-Key`) |
| GET | `/sagas`, `/sagas/{id}`, `/sagas/{id}/etapas` | Histórico das Sagas |
| GET | `/metrics` | Métricas Prometheus |

## Testes

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt

python -m pytest -m unit                      # sem bancos
python -m pytest --cov=gateway                # cobertura
scripts/executar_e2e.sh                       # ambiente limpo + e2e + carga
```

Os testes de integração rodam dentro do contêiner do gateway e são
habilitados por variáveis `RUN_*_INTEGRATION=1`, por exemplo:

```bash
docker exec -e RUN_E2E_INTEGRATION=1 multistore-gateway \
  python -m unittest tests.test_e2e_fluxo -v
```

## Experimentos

```bash
python3 scripts/simular_falha.py              # falha e recuperação (#30)
python3 scripts/experimento_desempenho.py     # desempenho (#31)
```

Ambos exigem a base carregada.

## Monitoramento

O Grafana é provisionado por arquivos em [`monitoring/`](monitoring/) e
abre direto no dashboard **MultiStore - Visão Geral** (saúde, latência
p95, distribuição dos acessos por SGBD e fragmento, Sagas por estado).
O acesso anônimo é somente leitura; a administração usa
`GRAFANA_ADMIN_USER` e `GRAFANA_ADMIN_PASSWORD` do `.env`.

## Estrutura

```
config/catalogo.json        catálogo global de fragmentos
gateway/
  adapters/                 PostgreSQL, MySQL, MongoDB (contrato comum)
  distribution/             catálogo, roteador, registry, logs
  services/                 CRUD global, agregação, ranking, Saga, stats
  repositories/             pedidos, estoque e Saga
  routers/                  endpoints FastAPI
  monitoring/               métricas Prometheus
init/                       esquemas e índices dos SGBDs
monitoring/                 Prometheus e Grafana provisionados
scripts/                    dados, carga, e2e, falha, desempenho
tests/                      unitários e integração
docs/                       requisitos, modelagem, evidências, relatório, slides
```

## Documentação

- Requisitos: [`docs/01-requisitos-e-cenario.md`](docs/01-requisitos-e-cenario.md)
- Fragmentação: [`docs/03-fragmentacao-horizontal-vertical.md`](docs/03-fragmentacao-horizontal-vertical.md)
- Contrato dos adapters: [`docs/06-contrato-adapters.md`](docs/06-contrato-adapters.md)
- Saga: [`docs/arquitetura-saga.md`](docs/arquitetura-saga.md)
- Evidências por Issue: [`docs/evidencias/`](docs/evidencias/)
- Relatório final (SBC): [`docs/relatorio/relatorio.pdf`](docs/relatorio/relatorio.pdf)
- Apresentação: [`docs/apresentacao/slides.pdf`](docs/apresentacao/slides.pdf)

## Equipe

- Arthur Hugo de Castro Siebra
- Lucas Nauã Maciel Rodrigues
- Joao Mateus de Sousa Castro

## Uso de IA

Ferramentas de IA generativa (ChatGPT e Claude) foram usadas como apoio no
planejamento, na documentação, no esclarecimento de dúvidas técnicas e como
auxílio em testes e scripts; as decisões e a revisão são da equipe. Declaração
completa em `docs/relatorio/relatorio.tex` (seção "Declaração de Uso de
Inteligência Artificial").
