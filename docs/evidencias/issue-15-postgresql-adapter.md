# Issue #15 - Implementação do PostgreSQL Adapter

## 1. Objetivo

Implementar o adapter PostgreSQL seguindo o contrato
comum definido na Issue #14, permitindo a execução
de operações genéricas sobre os fragmentos relacionais.

## 2. Tecnologias utilizadas

- Python 3.12
- PostgreSQL 17
- psycopg2-binary
- Docker
- Docker Compose
- unittest
- unittest.mock

## 3. Arquivos desenvolvidos

- gateway/adapters/postgresql.py
- tests/test_postgresql_adapter.py

## 4. Operações implementadas

| Operação | Responsabilidade |
|---|---|
| find | Consultar registros |
| insert | Inserir registros |
| update | Atualizar registros |
| delete | Excluir registros |
| count | Contabilizar registros |

## 5. Fragmentos suportados

| Fragmento | SGBD | Resultado do acesso |
|---|---|---|
| CLI_N | PostgreSQL | OK |
| CLI_NE | PostgreSQL | OK |
| CLI_CO | PostgreSQL | OK |
| PED_N | PostgreSQL | OK |
| PED_NE | PostgreSQL | OK |
| PED_CO | PostgreSQL | OK |
| ITEM_N | PostgreSQL | OK |
| ITEM_NE | PostgreSQL | OK |
| ITEM_CO | PostgreSQL | OK |
| PROD_COMERCIAL | PostgreSQL | OK |

Todos os dez fragmentos foram acessados com sucesso.

## 6. Segurança e validação

O adapter utiliza consultas SQL parametrizadas,
validação de fragmentos e colunas permitidas,
tratamento de exceções e gerenciamento de conexões.

Foram implementados os operadores:

- eq
- ne
- gt
- gte
- lt
- lte
- in

As operações update e delete exigem filtros,
evitando alterações e exclusões globais acidentais.

## 7. Gerenciamento de transações

As conexões utilizam context managers para
gerenciar commit, rollback e fechamento de recursos.

O teste de atualização com preço negativo confirmou
que o valor original permaneceu preservado após
a rejeição da operação pelo banco.

## 8. Testes de integração PostgreSQL

| Teste | Resultado |
|---|---|
| Inserção | OK |
| Consulta | OK |
| Atualização | OK |
| Exclusão | OK |
| Contagem | OK |
| Filtros de comparação | OK |
| Operador IN | OK |
| Chave duplicada | OK |
| Fragmento inválido | OK |
| Coluna inválida | OK |
| Atualização sem filtro | OK |
| Exclusão sem filtro | OK |
| SQL Injection | OK |
| Rollback | OK |

Total: 14 testes aprovados.

## 9. Teste de falha de conexão

Foi utilizada a biblioteca unittest.mock para
simular uma falha de conexão com PostgreSQL.

Resultado:

- sucesso: False
- codigo: CONNECTION_ERROR
- mensagem: Nao foi possivel conectar ao PostgreSQL.

O comportamento corresponde ao contrato dos adapters.

## 10. Testes gerais do projeto

Comando utilizado:

    docker exec -e RUN_POSTGRES_INTEGRATION=1 \
    multistore-gateway \
    python -m unittest discover -s tests -v

Resultados:

| Suite | Testes aprovados |
|---|---:|
| Contrato dos adapters | 11 |
| Validação de filtros | 12 |
| MongoDB Adapter | 15 |
| MySQL Adapter | 15 |
| PostgreSQL Adapter | 14 |
| Total | 67 |

Saída final:

    Ran 67 tests in 0.840s

    OK

Taxa de aprovação: 100%.

## 11. Limitações dos testes

Os testes CRUD de integração utilizaram o fragmento
PROD_COMERCIAL. Os demais fragmentos foram validados
por operações de contagem.

A falha de conexão foi simulada, sem desligamento
real do serviço PostgreSQL.

Nem todas as combinações de operadores e filtros
foram testadas individualmente no banco real.

## 12. Conclusão

O PostgreSQL Adapter implementa as cinco operações
obrigatórias do contrato comum e foi validado
por testes de integração com o PostgreSQL.

A suíte geral do projeto apresentou 67 testes
aprovados, sem falhas na execução.

A implementação está pronta para revisão e
integração na branch dev.
