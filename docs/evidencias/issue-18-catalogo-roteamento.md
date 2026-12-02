# Issue #18 - Catalogo e Roteamento Distribuido

## 1. Objetivo

Implementar um mecanismo de roteamento distribuido
baseado no catalogo global do MultiStore, permitindo
identificar os fragmentos e SGBDs responsaveis por
cada operacao de leitura e escrita.

## 2. Componentes implementados

- catalog.py: carregamento e validacao do catalogo.
- registry.py: registro e execucao dos adapters.
- routing.py: planejamento das operacoes distribuidas.
- types.py: estruturas de dados e planos de roteamento.
- logging.py: registro dos planos e acessos aos nos.

## 3. Catalogo global

O catalogo contempla:

- 3 SGBDs.
- 5 regioes brasileiras.
- 5 entidades.
- 18 fragmentos.

## 4. Estrategias de roteamento

| Entidade | Fragmentacao | SGBD |
|---|---|---|
| Cliente | Horizontal primaria | PostgreSQL e MySQL |
| Pedido | Horizontal primaria | PostgreSQL e MySQL |
| Item_Pedido | Horizontal derivada | PostgreSQL e MySQL |
| Produto | Vertical | PostgreSQL e MySQL |
| Avaliacao | Nao fragmentada | MongoDB |

## 5. Operacoes suportadas

- FIND
- COUNT
- INSERT
- UPDATE
- DELETE

O roteador seleciona os fragmentos de acordo com
a estrategia definida no catalogo global.

## 6. Exemplos de roteamento

| Operacao | Fragmento selecionado |
|---|---|
| Consultar clientes do Nordeste | CLI_NE |
| Consultar clientes do Sul | CLI_S |
| Consultar pedidos do Sudeste | PED_SE |
| Consultar itens de PED_NE | ITEM_NE |
| Consultar nome e preco | PROD_COMERCIAL |
| Consultar descricao e estoque | PROD_OPERACIONAL |
| Consultar produto completo | Ambos os fragmentos |
| Consultar avaliacoes | AVALIACAO |

## 7. Logs e monitoramento

Os logs registram:

- Entidade.
- Operacao.
- Fragmento.
- SGBD.
- Status da operacao.
- Tempo de execucao em milissegundos.

Foram realizados testes de leitura nos tres SGBDs.

## 8. Testes automatizados

Os testes contemplam:

- Carregamento e validacao do catalogo.
- Registro e selecao dos adapters.
- Roteamento horizontal primario e derivado.
- Roteamento vertical.
- Roteamento de entidades nao fragmentadas.
- Planejamento de leitura e escrita.
- Tratamento de operacoes invalidas.
- Registro dos logs de acesso.

## 9. Restricoes e trabalhos futuros

- Escritas horizontais exigem um unico fragmento.
- Alteracoes de regiao exigem migracao de registros.
- Escritas verticais exigem identificacao pela chave
  primaria nas operacoes de atualizacao e exclusao.
- A reconstrucao efetiva por JOIN e UNION sera
  implementada nas proximas issues.
- A execucao global do CRUD e a compensacao de
  falhas distribuidas nao fazem parte desta entrega.

## 10. Conclusao

O mecanismo de roteamento fornece a base para a
execucao distribuida das operacoes do MultiStore,
utilizando o catalogo global para identificar os
fragmentos e adapters responsaveis.
