# Arquitetura da Saga de Compra

## 1. Objetivo

Implementar uma transacao distribuida por meio
do padrao Saga com orquestracao centralizada.

A operacao deve coordenar escritas em diferentes
SGBDs e executar compensacoes em caso de falha.

## 2. Arquitetura

O Gateway FastAPI sera responsavel pela orquestracao.

- PostgreSQL: dados comerciais dos produtos,
  pedidos regionais e historico da Saga.
- MySQL: estoque dos produtos e pedidos regionais.
- MongoDB: avaliacoes independentes da compra.

Nenhuma avaliacao sera obrigatoria para concluir
uma compra.

## 3. Endpoint principal

POST /compras

A solicitacao devera informar o cliente,
os produtos e suas respectivas quantidades.

Uma chave de idempotencia identificara a solicitacao.

O Gateway sera responsavel por determinar:

- Identificador do pedido.
- Regiao do cliente.
- Fragmentos envolvidos.
- Precos unitarios.
- Valor total.
- Estado inicial do pedido.

## 4. Etapas da Saga

1. Validar a solicitacao.
2. Verificar a existencia do cliente.
3. Consultar os produtos e seus precos.
4. Consolidar quantidades por produto.
5. Calcular o valor total.
6. Registrar a Saga.
7. Reservar os estoques atomicamente.
8. Criar o pedido no fragmento regional.
9. Criar os itens do pedido.
10. Registrar a conclusao da Saga.

## 5. Compensacoes

| Operacao | Compensacao |
|---|---|
| Reservar estoque | Devolver quantidade reservada |
| Criar pedido | Excluir pedido da Saga |
| Criar item | Excluir item da Saga |

As compensacoes devem ocorrer na ordem inversa
das etapas executadas.

Somente operacoes pertencentes a Saga podem
ser compensadas.

## 6. Estados

- INICIADA
- EM_EXECUCAO
- CONCLUIDA
- COMPENSANDO
- COMPENSADA
- FALHA_COMPENSACAO
- REJEITADA

## 7. Controle de concorrencia

A reserva de estoque deve utilizar uma atualizacao
atomica e condicional no MySQL.

Exemplo conceitual:

UPDATE produto_operacional
SET estoque = estoque - quantidade
WHERE id_produto = identificador
AND estoque >= quantidade;

A quantidade de linhas afetadas determina
se a reserva foi realizada.

Nao sera utilizada uma simples leitura seguida
de uma atualizacao absoluta do estoque.

## 8. Persistencia

O historico da Saga sera persistido no PostgreSQL.

Informacoes previstas:

- Identificador da Saga.
- Chave de idempotencia.
- Identificador do cliente.
- Identificador do pedido.
- Estado atual.
- Etapas executadas.
- Fragmentos envolvidos.
- Dados de compensacao.
- Datas de execucao.
- Erros encontrados.

A estrutura definitiva sera definida apos
a analise dos adapters existentes.

## 9. Idempotencia e recuperacao

Repetir uma solicitacao com a mesma chave
nao deve criar uma segunda compra.

A reutilizacao da chave com dados diferentes
deve ser rejeitada.

Reservas e compensacoes devem possuir
identificadores persistentes.

O registro de uma reserva e a alteracao do
estoque devem ocorrer na mesma transacao local.

A recuperacao deve verificar se uma operacao
foi efetivamente confirmada antes de repeti-la
ou compensa-la.

Uma falha de comunicacao nao significa
necessariamente que a escrita falhou.

## 10. Testes previstos

- Compra bem-sucedida.
- Compra com multiplos produtos.
- Cliente inexistente.
- Produto inexistente.
- Estoque insuficiente.
- Falha durante reserva de estoque.
- Falha durante criacao do pedido.
- Falha durante criacao dos itens.
- Compensacao de reservas anteriores.
- Repeticao de requisicao.
- Repeticao de compensacao.
- Compras simultaneas.
- Falha durante compensacao.
- Recuperacao apos interrupcao.
- Compras nas cinco regioes.
- Regressao das funcionalidades existentes.

## 11. Garantias e limitacoes

A Saga utiliza transacoes locais e compensacoes.

Nao representa uma transacao ACID global.

Podem existir estados intermediarios durante
a execucao das operacoes distribuidas.

A consistencia depende da conclusao da Saga
ou da execucao bem-sucedida das compensacoes.

Falhas nao resolvidas devem permanecer registradas
para recuperacao.

O CRUD existente sera preservado, mas nao oferece
automaticamente as mesmas garantias da Saga.

A arquitetura descrita e uma proposta de
implementacao, ainda sujeita a validacao tecnica.
