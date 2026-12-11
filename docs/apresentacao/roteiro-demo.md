# Roteiro da apresentacao e demonstracao ao vivo (15 minutos)

**Issue:** #35
**Slides:** `docs/apresentacao/slides.pdf`
**Apresentadores:** trio (A = Arthur, B = Lucas, C = Joao Mateus; trocar se o grupo preferir)

## 0. Preparacao (antes da aula)

```bash
cp .env.example .env
docker compose down -v
docker compose up -d --build
# base carregada (12.000 registros, ~15 min):
python3 scripts/gerar_dados.py
python3 scripts/carregar_dados_gateway.py --lote 1000
```

Deixar abertos:

1. Terminal na raiz do repositorio (fonte grande).
2. Navegador: `http://localhost:8000/docs`, `http://localhost:3000`
   (Grafana, sem login) e `http://localhost:9090/targets`.
3. Slides em tela cheia.

Conferir: `docker compose ps` com 6 servicos `healthy` e
`curl -s localhost:8000/health`.

## 1. Cronograma

| Tempo | Quem | Conteudo | Slides / tela |
|---|---|---|---|
| 0:00-1:30 | A | Problema e cenario multirregional | 1-2 |
| 1:30-4:00 | A | Fragmentacao, alocacao e provas | 3-5 |
| 4:00-5:30 | B | Arquitetura do gateway e catalogo | 6 |
| 5:30-7:00 | B | Demo 1: Compose e `/stats` | terminal |
| 7:00-9:00 | C | Demo 2: consultas diretas e distribuidas | terminal / Swagger |
| 9:00-10:30 | C | Demo 3: Saga e idempotencia | terminal |
| 10:30-12:30 | A | Demo 4: falha e recuperacao + Grafana | terminal / Grafana |
| 12:30-14:00 | B | Resultados: testes e desempenho | 9-11 |
| 14:00-15:00 | C | Limitacoes e conclusao | 12-13 |

## 2. Comandos da demonstracao

### Demo 1 - Infraestrutura e distribuicao

```bash
docker compose ps
curl -s localhost:8000/stats | python3 -m json.tool | head -60
```

Mostrar: 18 fragmentos, total por fragmento e por SGBD,
`consistente: true`.

### Demo 2 - Consultas diretas e distribuidas

```bash
# Uma regiao -> um fragmento (pruning)
curl -s "localhost:8000/clientes?regiao=Sul" | python3 -m json.tool | head -20
docker compose logs gateway --tail 5 | grep PLANO

# Global -> cinco fragmentos (UNION)
curl -s "localhost:8000/reconstrucao/Cliente" | python3 -c \
  "import json,sys;d=json.load(sys.stdin)['data'];print(d['operacao'],d['total'],d['fragmentos'])"

# Fragmentacao vertical (JOIN PostgreSQL + MySQL)
curl -s localhost:8000/produtos/1 | python3 -m json.tool

# Agregacao distribuida
curl -s localhost:8000/agregacao/faturamento/regiao | python3 -m json.tool

# SQL + MongoDB
curl -s localhost:8000/ranking/produtos | python3 -m json.tool | head -30
```

Consulta direta no SGBD, para comparar com o gateway:

```bash
docker exec multistore-postgres psql -U postgres -d multistore \
  -c "SELECT COUNT(*) FROM cli_ne;"
docker exec multistore-mysql mysql -uroot -pmysql_dev multistore \
  -e "SELECT COUNT(*) FROM CLI_S;"
docker exec multistore-mongodb mongosh -u admin -p mongo_dev \
  --authenticationDatabase admin multistore --quiet \
  --eval "db.Avaliacao.countDocuments()"
```

### Demo 3 - Saga

```bash
curl -s -X POST localhost:8000/compras \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: demo-aula-1' \
  -d '{"id_cliente": 1, "itens": [{"id_produto": 1, "quantidade": 1}]}' \
  | python3 -m json.tool

# Mesma chave: devolve a mesma Saga, sem nova compra
# (repetir o comando acima)

# Estoque insuficiente: compensacao
curl -s -X POST localhost:8000/compras \
  -H 'Content-Type: application/json' -H 'Idempotency-Key: demo-aula-2' \
  -d '{"id_cliente": 1, "itens": [{"id_produto": 1, "quantidade": 100000}]}' \
  | python3 -m json.tool

curl -s "localhost:8000/sagas?limite=5" | python3 -m json.tool
```

Antes da aula, confirmar que o cliente 1 e o produto 1 existem
(`curl -s localhost:8000/clientes/1`, `curl -s localhost:8000/produtos/1`).

### Demo 4 - Falha e recuperacao

```bash
docker stop multistore-mysql
curl -s localhost:8000/health | python3 -m json.tool
curl -s -o /dev/null -w "%{http_code}\n" "localhost:8000/clientes?regiao=Norte"  # 200 (PostgreSQL)
curl -s "localhost:8000/clientes?regiao=Sul" | python3 -m json.tool              # 503
docker start multistore-mysql
# aguardar ~15 s
curl -s localhost:8000/health | python3 -m json.tool
```

No Grafana, mostrar o painel "Saude dos SGBDs" ficando `DOWN`
e voltando a `UP`, e os erros no painel de falhas.

Alternativa automatizada: `python3 scripts/simular_falha.py --sgbd mysql`.

## 3. Perguntas provaveis

| Pergunta | Resposta curta |
|---|---|
| Por que nao 2PC? | Os SGBDs sao heterogeneos e independentes; a Saga evita bloqueio distribuido e trata falhas por compensacao, aceitando consistencia eventual. |
| O que acontece se o gateway cair no meio da Saga? | Estado e etapas ficam no PostgreSQL; a proxima requisicao com a mesma chave retoma ou compensa a Saga. |
| Como garantem que nao ha cliente em dois fragmentos? | Predicados disjuntos por regiao, ID global verificado antes da insercao e `/stats` e reconstrucao acusam duplicidade. |
| Por que Produto vertical e nao horizontal? | Atributos comerciais (consulta) e operacionais (estoque, concorrencia) tem padroes de acesso distintos; o estoque fica junto da reserva da Saga no MySQL. |
| O pruning sempre reduz latencia? | Reduz fragmentos acessados; a latencia cai quando o custo esta nos fragmentos descartados (ver tabela de desempenho). |
| Por que o MongoDB so para avaliacoes? | Avaliacoes sao semiestruturadas, nao participam da Saga e mostram integracao SQL + documento. |
| Como foi usada IA? | Apoio no planejamento, na documentacao e em duvidas tecnicas, e auxilio em testes e scripts; as decisoes e a revisao sao da equipe (declaracao completa no relatorio). |

## 4. Plano B

- Sem internet: todas as imagens ja baixadas (`docker compose pull` antes).
- Carga demorada: usar um volume ja carregado; nao rodar `down -v`.
- Falha na demo ao vivo: mostrar `docs/evidencias/issue-30-falha-recuperacao.md`
  e o print do Grafana.

## 5. Ensaio do grupo

- [ ] Ensaio 1 cronometrado (meta: 14 min).
- [ ] Ensaio 2 com rodizio de quem opera o terminal (A, B e C).
- [ ] Conferir comandos na maquina da apresentacao.
