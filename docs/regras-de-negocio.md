# Regras de Negocio - MultiStore

## 1. Objetivo

Definir as regras de negocio do e-commerce
multirregional MultiStore, garantindo consistencia,
integridade e confiabilidade dos dados distribuidos.

## 2. Clientes

- RN01: O cliente deve estar previamente cadastrado.
- RN02: Cada cliente pertence a uma regiao.
- RN03: A regiao do pedido deve ser herdada do cliente.

## 3. Compras

- RN04: Uma compra deve possuir pelo menos um produto.
- RN05: Todos os produtos solicitados devem existir.
- RN06: As quantidades devem ser inteiras e positivas.
- RN07: Uma compra pode possuir varios produtos.
- RN08: Os precos devem ser consultados no banco.
- RN09: O valor total deve ser calculado pelo Gateway.
- RN10: Compras incompletas devem ser compensadas.
- RN11: Requisicoes repetidas com a mesma chave de
  idempotencia nao devem gerar compras duplicadas.
- RN12: O fluxo comercial oficial utiliza POST /compras.

## 4. Estoque

- RN13: O estoque nunca pode ser negativo.
- RN14: A reserva de estoque deve ser atomica.
- RN15: Compras simultaneas nao podem consumir
  as mesmas unidades disponiveis.
- RN16: Falhas devem provocar a devolucao das
  quantidades anteriormente reservadas.
- RN17: Uma compensacao nao pode devolver estoque
  mais de uma vez.
- RN18: Produtos sem estoque podem ser consultados,
  mas nao comprados.
- RN19: Cancelamentos validos devem restaurar
  o estoque uma unica vez.

## 5. Pedidos

- RN20: Todo pedido comercial inicia como Pendente.
- RN21: Pedidos pendentes podem ser confirmados
  ou cancelados.
- RN22: Pedidos confirmados podem ser enviados
  ou cancelados.
- RN23: Pedidos enviados podem ser entregues.
- RN24: Pedidos entregues nao podem ser cancelados
  pelo fluxo comum.
- RN25: Pedidos cancelados nao podem ser reativados.
- RN26: Alteracoes de estado devem ser registradas.
- RN27: Pedidos comerciais nao podem sofrer
  alteracoes diretas que comprometam sua consistencia.

## 6. Avaliacoes

- RN28: Toda avaliacao e opcional.
- RN29: Somente clientes que receberam o produto
  podem avalia-lo.
- RN30: A nota deve estar entre 1 e 5.
- RN31: O comentario e opcional.
- RN32: Cada cliente pode possuir somente uma
  avaliacao por produto.
- RN33: O cliente pode editar sua avaliacao.
- RN34: O cliente pode excluir sua avaliacao.
- RN35: Produtos sem avaliacoes nao possuem nota media.
- RN36: A ausencia de avaliacao nao interfere
  na conclusao da compra.

## 7. Valores financeiros

- RN37: O preco unitario deve ser armazenado
  no item do pedido.
- RN38: Alteracoes futuras de preco nao podem
  modificar pedidos anteriores.
- RN39: O valor total corresponde a soma das
  quantidades multiplicadas pelos precos unitarios.
- RN40: Valores monetarios devem utilizar Decimal.
- RN41: Pedidos cancelados nao devem compor
  o faturamento efetivo.
- RN42: Valor de pedidos e receita efetivamente
  recebida sao conceitos distintos.

## 8. Transacoes distribuidas

- RN43: Cada Saga deve possuir identificador unico.
- RN44: Todas as etapas devem ser registradas.
- RN45: Compensacoes devem ocorrer na ordem inversa.
- RN46: Compensacoes devem ser idempotentes.
- RN47: Falhas de compensacao devem ser registradas.
- RN48: O historico deve permanecer apos reinicializacoes.
- RN49: Uma compra somente e considerada realizada
  apos a conclusao de todas as etapas.
- RN50: Sagas interrompidas devem possuir um
  mecanismo seguro de recuperacao.

## 9. Compatibilidade

- RN51: Os endpoints CRUD existentes serao preservados
  para administracao, testes e carga de dados.
- RN52: O fluxo comercial oficial sera coordenado
  pela Saga de compra.
- RN53: Operacoes administrativas nao devem
  comprometer a consistencia das compras comerciais.

## 10. Escopo de implementacao

### Issue 27

- Saga de compra.
- Reserva atomica de estoque.
- Compensacoes distribuidas.
- Idempotencia.
- Persistencia dos estados.
- Recuperacao de falhas.
- Testes de concorrencia.

### Evolucoes posteriores

- Controle completo do ciclo de vida dos pedidos.
- Cancelamento comercial e devolucao de estoque.
- Protecao dos pedidos comerciais no CRUD.
- Avaliacoes exclusivamente apos a entrega.
- Restricao de avaliacoes duplicadas.
- Adequacao do gerador de dados.
- Revisao das metricas de faturamento.
- Autenticacao e autorizacao.

### Fora do escopo atual

- Pagamentos reais.
- Reembolsos financeiros.
- Frete.
- Cupons.
- Carrinho de compras.

## 11. Situacao das regras

Este documento representa as regras de negocio
acordadas para a evolucao do MultiStore.

Nem todas as regras estao implementadas atualmente.

A implementacao sera realizada progressivamente,
preservando a compatibilidade com as funcionalidades
e os testes das issues anteriores.
