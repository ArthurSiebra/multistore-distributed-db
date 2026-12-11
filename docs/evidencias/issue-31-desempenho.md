# Evidencia - Issue #31: experimentos de desempenho

**Data:** 11/12/2026  
**Comando:** `python3 scripts/experimento_desempenho.py`  
**Metodo:** 30 amostras por cenario, 3 de aquecimento, sequencial, um cliente HTTP no host.  
**Base:** Cliente 2000, Pedido 3039, Item_Pedido 5039, Produto 1000, Avaliacao 1000

| Cenario | Rota | Frag./req. | Media (ms) | Mediana (ms) | p95 (ms) |
|---|---|---|---|---|---|
| cliente_por_id | `GET /clientes/30` | 5.0 | 63.27 | 62.8 | 69.68 |
| clientes_regional | `GET /clientes?regiao=Sul` | 1.0 | 21.77 | 21.42 | 25.65 |
| clientes_global | `GET /clientes` | 5.0 | 90.59 | 84.78 | 118.47 |
| pedidos_regional | `GET /pedidos?regiao=Norte` | 1.0 | 16.76 | 16.67 | 18.06 |
| pedidos_global | `GET /pedidos` | 5.0 | 107.85 | 102.04 | 138.84 |
| faturamento_regional | `GET /agregacao/faturamento/total?regiao=Sul` | 1.0 | 19.46 | 18.54 | 23.69 |
| faturamento_global | `GET /agregacao/faturamento/total` | 5.0 | 62.41 | 61.98 | 66.28 |
| faturamento_por_regiao | `GET /agregacao/faturamento/regiao` | 5.0 | 65.71 | 65.23 | 69.73 |
| reconstrucao_produto | `GET /reconstrucao/Produto` | 2.0 | 45.68 | 42.66 | 66.37 |
| ranking_produtos_mongodb | `GET /ranking/produtos` | 8.0 | 160.69 | 158.34 | 185.72 |
| compra_saga | `POST /compras` | 7.0 | 272.94 | 269.84 | 306.58 |

## Regional x global (pruning)

| Consulta | Fragmentos | Mediana regional | Mediana global | Reducao |
|---|---|---|---|---|
| clientes | 1.0 x 5.0 | 21.42 ms | 84.78 ms | 74.7% |
| pedidos | 1.0 x 5.0 | 16.67 ms | 102.04 ms | 83.7% |
| faturamento | 1.0 x 5.0 | 18.54 ms | 61.98 ms | 70.1% |

`cliente_por_id` acessa 5 fragmentos porque o ID nao indica a regiao; o ranking combina MongoDB com os itens dos 5 fragmentos.
Limitacoes: uma unica maquina, cliente sequencial, sem latencia de rede entre SGBDs.

Dados brutos: `issue-31-desempenho.json`; saida: `issue-31-execucao.log`.
