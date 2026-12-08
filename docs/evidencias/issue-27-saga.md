# Issue #27 — Saga com compensações para escrita multinó

## 1. Objetivo

Coordenar operações comerciais distribuídas entre
PostgreSQL e MySQL, garantindo consistência eventual
por meio de transações locais e compensações.

## 2. Funcionalidades implementadas

- Orquestração centralizada da Saga.
- Endpoint comercial POST /compras.
- Reserva atômica de estoque.
- Prevenção de estoque negativo.
- Criação transacional de pedidos e itens.
- Identificadores comerciais gerados por sequências.
- Idempotência por chave e hash da requisição.
- Compensações executadas em ordem inversa.
- Persistência dos estados e etapas da Saga.
- Controle de concorrência.
- Retentativas em situações de deadlock.
- Retomada de operações não finalizadas.
- Consulta do histórico das transações.

## 3. Endpoints disponibilizados

| Método | Endpoint | Finalidade |
|---|---|---|
| POST | /compras | Realizar compra distribuída |
| GET | /sagas | Listar Sagas |
| GET | /sagas/{id_saga} | Consultar uma Saga |
| GET | /sagas/{id_saga}/etapas | Consultar histórico |

## 4. Estratégia de execução

1. Validar e normalizar a solicitação.
2. Registrar a chave de idempotência.
3. Consultar cliente e produtos.
4. Determinar a região do pedido.
5. Calcular valores utilizando preços do banco.
6. Persistir o plano de execução.
7. Reservar estoque no MySQL.
8. Criar pedido e itens no SGBD regional.
9. Registrar a conclusão da Saga.

Em caso de falha durante a execução, compensar
primeiro o pedido e depois a reserva de estoque.

## 5. Resultados dos testes

| Validação | Resultado |
|---|---|
| Testes unitários da Issue #27 | 55/55 |
| Validação sequencial de estoque | 7/7 |
| Concorrência de estoque | 10 rodadas aprovadas |
| Repositório de pedidos | 45/45 |
| Testes avançados de pedidos | 8/8 |
| Integração do orquestrador | 7/7 |
| Idempotência e integridade HTTP | 5/5 |
| Regressão geral | 295 aprovados |
| Testes ignorados na regressão | 30 |
| Falhas na regressão | 0 |
| Total de testes descobertos | 325 |
| Tempo da regressão | 17,183 segundos |

Os testes ignorados correspondem a integrações
não habilitadas nessa execução da regressão.

## 6. Cenário comercial validado

Compra realizada para um cliente do Nordeste:

- Notebook: 2 unidades de R$ 3.000,00.
- Mouse: 3 unidades de R$ 100,00.
- Valor total: R$ 6.300,00.
- Estoque do notebook: 10 para 8.
- Estoque do mouse: 20 para 17.
- Um pedido e dois itens persistidos.
- Estado final: CONCLUIDA.

A repetição da requisição com a mesma chave não
duplicou pedidos, itens ou reservas de estoque.

Uma compra com estoque insuficiente retornou
HTTP 409 e estado COMPENSADA, preservando os
estoques e registros comerciais existentes.

## 7. Histórico validado

- CONCLUIDA: 4 eventos registrados.
- COMPENSADA: 6 eventos registrados.
- REJEITADA: nenhuma etapa comercial executada.

## 8. Limitações

- A Saga não fornece atomicidade ACID global.
- A consistência distribuída depende das compensações.
- Falhas de compensação podem exigir nova tentativa.
- Não existe recuperação automática em segundo plano.
- Falhas de comunicação foram simuladas em testes,
  não representando todas as possibilidades de falhas
  físicas ou de rede.
- O CRUD administrativo não oferece as mesmas
  garantias do endpoint comercial.
- O cancelamento comercial será implementado
  separadamente.
- Os endpoints administrativos de monitoramento
  destinam-se ao ambiente acadêmico controlado.
- Não existe integração com pagamentos reais.

## 9. Limpeza do ambiente

Os registros comerciais e históricos temporários
dos testes da Saga foram removidos.

A consulta de estatísticas confirmou os 18 fragmentos
operacionais, distribuídos entre os três SGBDs,
sem falhas após a limpeza.

## 10. Conclusão

Os requisitos técnicos da Issue #27 foram
implementados e validados nos cenários testados.

A solução utiliza transações locais, operações
idempotentes, registros persistentes e compensações
para coordenar escritas distribuídas.

A aprovação definitiva depende da revisão do
Pull Request e integração na branch dev.
