# Issue #24 - Agregacao Distribuida

## Objetivo

Implementar consultas de agregacao distribuida
sobre os fragmentos da entidade Pedido, utilizando
PostgreSQL e MySQL.

## Implementacao

- Operacao AGGREGATE no AdapterRegistry.
- Subconsultas SQL utilizando SUM, COUNT e GROUP BY.
- Agregacao local em cada fragmento.
- Consolidacao dos resultados no Gateway.
- Precisao monetaria utilizando Decimal.
- Filtro opcional por status do pedido.
- Tratamento de falhas de conexao e falhas parciais.

## Endpoints

- GET /agregacao/faturamento/total
- GET /agregacao/faturamento/regiao
- GET /agregacao/faturamento/mes

Todos os endpoints aceitam o parametro opcional status.

Por padrao, o faturamento representa a soma dos valores
dos pedidos, independentemente do status.

## Fragmentos consultados

| Fragmento | SGBD | Regiao |
|---|---|---|
| PED_N | PostgreSQL | Norte |
| PED_NE | PostgreSQL | Nordeste |
| PED_CO | PostgreSQL | Centro-Oeste |
| PED_SE | MySQL | Sudeste |
| PED_S | MySQL | Sul |

## Validacao pratica

Foram cadastrados 5 clientes e 10 pedidos,
distribuidos entre os cinco fragmentos.

| Indicador | Resultado |
|---|---:|
| Faturamento total | R$ 1500,00 |
| Norte | R$ 100,00 |
| Nordeste | R$ 200,00 |
| Centro-Oeste | R$ 300,00 |
| Sudeste | R$ 400,00 |
| Sul | R$ 500,00 |
| Novembro de 2026 | R$ 600,00 |
| Dezembro de 2026 | R$ 900,00 |
| Pedidos pagos | R$ 600,00 |
| Pedidos pendentes | R$ 900,00 |

Todos os valores corresponderam aos resultados esperados.

Os registros cadastrados pelo teste foram removidos
apos a validacao.

## Testes automatizados

- 9 testes unitarios aprovados.
- 6 testes de integracao HTTP aprovados.
- 15 testes executados em 0,651 segundos.
- Nenhuma falha ou erro.

Os testes HTTP foram executados com a base vazia.
A validacao com dados preenchidos foi realizada
separadamente pelo script de validacao.

## Evidencias

- issue-24-agregacao-distribuida.json
- issue-24-testes.txt
- scripts/validar_agregacao.py

## Checklist

- [x] Executar subconsultas.
- [x] Combinar totais.
- [x] Validar resultado em teste.
- [x] Registrar evidencias.
- [ ] Revisao por outro integrante.
- [ ] Integracao na branch dev via Pull Request.
