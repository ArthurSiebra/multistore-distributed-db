# Issue #26 - Otimizacao de consultas e registro de nos acessados

## 1. Objetivo

Otimizar a localizacao das consultas distribuidas,
evitando o acesso a fragmentos irrelevantes conforme
os predicados informados.

## 2. Implementacoes

- Pruning regional nas consultas de clientes.
- Pruning regional nas consultas de pedidos.
- Filtros combinados de regiao e status.
- Pruning nas agregacoes distribuidas.
- Otimizacao da verificacao de compras.
- Identificador UUID por plano de consulta.
- Registro dos fragmentos disponiveis.
- Registro dos fragmentos selecionados e descartados.
- Registro dos acessos, status e duracao.
- Tratamento de regioes invalidas com HTTP 422.

## 3. Endpoints otimizados

GET /clientes?regiao=Nordeste

GET /pedidos?regiao=Sul

GET /pedidos?regiao=Sul&status=pago

GET /agregacao/faturamento/total?regiao=Sul

GET /agregacao/faturamento/regiao?regiao=Sudeste

GET /agregacao/faturamento/mes?regiao=Norte

## 4. Reducao de acessos

| Cenario | Antes | Depois | Reducao |
|---|---:|---:|---:|
| Consulta regional | 5 | 1 | 80% |
| Consulta de duas regioes | 5 | 2 | 60% |
| Consulta global | 5 | 5 | 0% |
| Compra verificada com pedido valido | 10 | 2 | 80% |

A reducao da compra verificada considera somente
as leituras de pedidos e itens de pedido.

## 5. Validacao com dados conhecidos

Foram cadastrados temporariamente cinco clientes
e dez pedidos, distribuidos pelas cinco regioes.

| Regiao | Fragmento | SGBD | Faturamento | Pedidos |
|---|---|---|---:|---:|
| Norte | PED_N | PostgreSQL | 100 | 2 |
| Nordeste | PED_NE | PostgreSQL | 200 | 2 |
| Centro-Oeste | PED_CO | PostgreSQL | 300 | 2 |
| Sudeste | PED_SE | MySQL | 400 | 2 |
| Sul | PED_S | MySQL | 500 | 2 |
| Total | 5 fragmentos | Distribuido | 1500 | 10 |

Resultados adicionais:

- Faturamento global: R$ 1500,00.
- Pedidos pagos: R$ 600,00.
- Pedidos pendentes: R$ 900,00.
- Consultas regionais validadas: 35.
- Registros temporarios removidos: 15.
- Base final sem pedidos.

## 6. Testes

- 13 testes unitarios de pruning aprovados.
- 5 testes de integracao de compra verificada aprovados.
- 20 tentativas de avaliacoes invalidas bloqueadas.
- 5 avaliacoes validas aceitas.
- 3 consultas com regioes invalidas retornaram HTTP 422.

Regressao geral:

- Total identificado: 270 testes.
- Aprovados: 240.
- Ignorados: 30.
- Falhas: 0.
- Tempo de execucao: 17,590 segundos.

## 7. Rastreabilidade

Os logs registram:

- consulta_id
- entidade
- operacao
- fragmento
- sgbd
- status
- duracao_ms
- fragmentos_disponiveis
- fragmentos_selecionados
- fragmentos_descartados
- reducao_planejada_pct

O identificador permite correlacionar o planejamento
com as tentativas de acesso aos fragmentos.

## 8. Limitacoes

A reducao percentual representa a quantidade de
fragmentos, nao uma reducao garantida de latencia.

Consultas sem predicados de localizacao continuam
acessando os fragmentos necessarios.

O identificador representa um plano de execucao,
nao necessariamente uma requisicao HTTP completa.

A otimizacao da compra verificada depende da
consistencia regional entre clientes e pedidos.

Os testes ignorados nao foram considerados aprovados.

A validacao com dados conhecidos pressupoe uma base
de clientes e pedidos vazia e sem escritas concorrentes.

## 9. Evidencias

- issue-26-pruning.json
- issue-26-validacao.txt
- issue-26-testes.txt
- issue-26-regressao.txt
- issue-26-compra-verificada.txt
- issue-26-logs.txt

## 10. Conclusao

O pruning regional preservou os resultados esperados
das consultas e agregacoes, reduzindo a quantidade
de fragmentos consultados quando existe um predicado
de localizacao aplicavel.

Os testes executados foram aprovados sem falhas.
