# Issue #25 - Consulta Relacional com MongoDB

## 1. Objetivo

Implementar uma consulta distribuida capaz de combinar
produtos e vendas armazenados em bancos relacionais com
avaliacoes armazenadas no MongoDB.

## 2. Endpoint implementado

GET /ranking/produtos

O endpoint retorna um ranking global de produtos contendo:

- Posicao no ranking;
- Identificador do produto;
- Nome e categoria;
- Preco e estoque;
- Nota media;
- Quantidade de avaliacoes;
- Unidades vendidas;
- Quantidade de itens de pedido;
- Faturamento por produto.

Tambem apresenta os totais globais da consulta.

## 3. Arquitetura da consulta

### PostgreSQL

Responsavel pela recuperacao dos atributos comerciais
dos produtos e pela agregacao das vendas dos fragmentos:

- ITEM_N;
- ITEM_NE;
- ITEM_CO.

### MySQL

Responsavel pela recuperacao dos atributos operacionais
dos produtos e pela agregacao das vendas dos fragmentos:

- ITEM_SE;
- ITEM_S.

### MongoDB

Responsavel pela agregacao das avaliacoes por produto,
utilizando os operadores $group, $avg e $sum.

### Gateway

Responsavel por:

- Reconstruir os produtos fragmentados verticalmente;
- Consolidar as vendas dos cinco fragmentos regionais;
- Consolidar as avaliacoes;
- Realizar a juncao logica pelo id_produto;
- Ordenar os resultados;
- Calcular os totais globais.

A estrategia reduz a transferencia de registros de vendas
e avaliacoes, realizando agregacoes locais nos SGBDs.

## 4. Criterios de ordenacao

1. Maior nota media;
2. Maior quantidade de avaliacoes;
3. Maior quantidade de unidades vendidas;
4. Menor identificador do produto.

Produtos sem avaliacoes aparecem no final do ranking,
com nota media nula.

Produtos sem vendas apresentam valores zerados.

Falhas em qualquer fragmento interrompem a consulta,
evitando a apresentacao de resultados incompletos.

## 5. Validacao com dados conhecidos

Foram cadastrados temporariamente:

| Entidade | Quantidade |
|---|---:|
| Cliente | 5 |
| Produto | 6 |
| Pedido | 5 |
| Item_Pedido | 12 |
| Avaliacao | 10 |
| Total | 38 |

As vendas foram distribuidas entre as cinco regioes.

As avaliacoes do cenario foram associadas a clientes
que compraram os respectivos produtos.

## 6. Resultado obtido

| Posicao | Produto | Nota media | Avaliacoes | Unidades | Faturamento |
|---:|---|---:|---:|---:|---:|
| 1 | Notebook | 4.67 | 3 | 5 | 15000.00 |
| 2 | Headset | 4.50 | 2 | 3 | 450.00 |
| 3 | Mouse | 4.33 | 3 | 15 | 1500.00 |
| 4 | Teclado | 3.50 | 2 | 10 | 2000.00 |
| 5 | Monitor | null | 0 | 5 | 4000.00 |
| 6 | Webcam | null | 0 | 0 | 0.00 |

Totais:

- Produtos: 6;
- Produtos avaliados: 4;
- Avaliacoes: 10;
- Unidades vendidas: 38;
- Faturamento: R$ 22950.00;
- Divergencias no cenario controlado: 0.

Todos os registros temporarios foram removidos apos
a validacao, restaurando o estado inicial dos bancos.

## 7. Testes automatizados

| Categoria | Total | Aprovados | Ignorados | Falhas |
|---|---:|---:|---:|---:|
| Testes unitarios de ranking | 16 | 16 | 0 | 0 |
| Testes HTTP de ranking | 4 | 4 | 0 | 0 |
| Regressao geral | 238 | 207 | 31 | 0 |

Os testes HTTP foram executados separadamente com
a variavel RUN_RANKING_INTEGRATION=1.

Os testes HTTP utilizaram a base vazia. A validacao
com dados nao vazios foi realizada pelo script
scripts/validar_ranking.py.

Os testes de ranking fazem parte da regressao geral,
portanto os totais das categorias nao devem ser somados.

## 8. Evidencias

- issue-25-consulta-relacional-mongodb.json
- issue-25-validacao.txt
- issue-25-testes.txt
- issue-25-testes-http.txt
- issue-25-regressao.txt

## 9. Limitacoes e melhorias futuras

A agregacao contabiliza todos os itens de pedido,
independentemente do status do pedido.

O faturamento representa o valor agregado dos itens,
nao necessariamente a receita efetivamente recebida.

A API ainda nao exige uma compra anterior para permitir
o cadastro de uma avaliacao.

A validacao de compra verificada sera implementada
em uma issue separada.

## 10. Conclusao

A consulta distribuida foi implementada e validada
com sucesso, integrando PostgreSQL, MySQL e MongoDB.

Os resultados do cenario controlado corresponderam
aos valores esperados.

Nenhuma falha foi identificada na regressao executada.

A revisao por outro integrante e a integracao na branch
dev permanecem pendentes ate a aprovacao do Pull Request.
