# Issue #25 - Compra verificada nas avaliações

## Objetivo

Garantir que um cliente somente possa cadastrar
uma avaliação de um produto que tenha adquirido
em um pedido válido.

## Implementação

A validação foi integrada ao CRUD global por meio
do IntegrityService.

Antes de inserir uma avaliação no MongoDB,
o Gateway:

1. Verifica a existência do cliente e do produto.
2. Consulta os pedidos do cliente nos fragmentos
   relacionais.
3. Seleciona os pedidos com status válido.
4. Consulta os itens dos pedidos selecionados.
5. Verifica se o produto avaliado foi adquirido.
6. Autoriza ou bloqueia o cadastro da avaliação.

## Status aceitos

- Pago
- Confirmado
- Enviado
- Entregue

A comparação ignora diferenças entre letras
maiúsculas, minúsculas e espaços nas extremidades.

Pedidos pendentes, cancelados ou com status
desconhecido não autorizam avaliações.

## Adequações realizadas

- Validação de compra no CRUD global.
- Adequação do gerador de dados.
- Validação de compras no carregador de datasets.
- Atualização dos testes existentes.
- Criação de testes unitários e de integração.

## Resultados da integração

| Região | SGBD relacional | Resultado |
|---|---|---|
| Norte | PostgreSQL | Aprovado |
| Nordeste | PostgreSQL | Aprovado |
| Centro-Oeste | PostgreSQL | Aprovado |
| Sudeste | MySQL | Aprovado |
| Sul | MySQL | Aprovado |

Foram aceitas cinco avaliações válidas e
bloqueadas vinte tentativas inválidas.

Os trinta registros temporários dos testes
regionais foram removidos.

## Testes

- Testes unitários específicos: 8 aprovados.
- Suíte do carregador: 30 aprovados.
- Integração regional: 5 aprovados.
- CRUD global: aprovado.
- Ranking distribuído: revalidado com sucesso.

### Regressão final

- Total: 257 testes.
- Aprovados: 227.
- Desabilitados: 30.
- Falhas: 0.
- Erros: 0.
- Tempo: 16,732 segundos.

## Evidências

- issue-25-compra-verificada-unitarios.txt
- issue-25-compra-verificada-http.txt
- issue-25-compra-verificada-crud.txt
- issue-25-compra-verificada-regressao.txt

## Limitações

A compra é verificada no momento do cadastro
da avaliação.

Alterações ou cancelamentos posteriores dos
pedidos não provocam revalidação automática
das avaliações existentes.

A validação não constitui uma transação
atômica entre os diferentes SGBDs.

## Conclusão

A funcionalidade foi implementada e validada
nas cinco regiões, preservando a compatibilidade
com o CRUD global e o ranking distribuído.

A integração entre PostgreSQL, MySQL e MongoDB
permite aplicar uma regra de negócio que depende
de informações armazenadas em diferentes SGBDs.
