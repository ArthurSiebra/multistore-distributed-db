# Issue #19 - Implementacao do CRUD Global

## 1. Objetivo

Disponibilizar operacoes CRUD para as cinco entidades
do MultiStore Distributed DB por meio do gateway,
garantindo transparencia de localizacao dos dados.

## 2. Entidades implementadas

- Cliente
- Produto
- Pedido
- Item_Pedido
- Avaliacao

## 3. Endpoints disponibilizados

| Entidade | Rota base |
|---|---|
| Cliente | /clientes |
| Produto | /produtos |
| Pedido | /pedidos |
| Item_Pedido | /itens-pedido |
| Avaliacao | /avaliacoes |

Cada entidade disponibiliza cinco endpoints:

- POST: cadastrar registro.
- GET: listar registros.
- GET /{identificador}: consultar registro.
- PUT /{identificador}: atualizar registro.
- DELETE /{identificador}: excluir registro.

Total: 25 endpoints CRUD.

## 4. Arquitetura

Fluxo de processamento:

Cliente HTTP -> FastAPI -> Schemas Pydantic
-> GlobalCRUDService -> FragmentRouter
-> AdapterRegistry -> SGBDs.

O gateway utiliza o catalogo de distribuicao
para identificar os fragmentos envolvidos
em cada operacao.

## 5. Fragmentacao e reconstrucao

- Cliente: fragmentacao horizontal primaria.
- Pedido: fragmentacao horizontal primaria.
- Item_Pedido: fragmentacao horizontal derivada.
- Produto: fragmentacao vertical.
- Avaliacao: armazenamento no MongoDB.

A reconstrucao horizontal utiliza UNION logico.
A reconstrucao vertical utiliza JOIN pela chave primaria.

## 6. Validacao dos dados

- Identificadores positivos.
- Validacao dos campos obrigatorios.
- Compatibilidade entre estado e regiao.
- Validacao de precos e quantidades.
- Avaliacoes com notas entre 1 e 5.
- Bloqueio de identificadores globais duplicados.
- Bloqueio de alteracoes em campos imutaveis.
- Rejeicao de atualizacoes vazias.
- Tratamento de atualizacoes sem alteracao de valores.

## 7. Integridade referencial

O gateway verifica a existencia dos registros
relacionados antes da insercao.

Tambem bloqueia exclusoes de registros que
possuem dependencias em outros fragmentos ou SGBDs.

Relacionamentos verificados:

- Cliente -> Pedido.
- Cliente -> Avaliacao.
- Produto -> Item_Pedido.
- Produto -> Avaliacao.
- Pedido -> Item_Pedido.

## 8. Tratamento de erros HTTP

| Codigo | Significado |
|---|---|
| 200 | Operacao realizada |
| 201 | Registro criado |
| 404 | Registro nao encontrado |
| 409 | Registro duplicado |
| 422 | Dados invalidos ou restricao referencial |
| 500 | Falha interna |
| 503 | Banco de dados indisponivel |

## 9. Testes

Foram implementados testes de integracao HTTP
envolvendo PostgreSQL, MySQL e MongoDB.

Cenarios contemplados:

- Criacao, consulta, atualizacao e exclusao.
- Listagem global das entidades.
- Duplicidade de identificadores.
- Validacao de dados invalidos.
- Integridade referencial entre os nos.
- Atualizacao com valores inalterados.
- Verificacao da exclusao dos registros.

Evidencias da execucao:

- issue-19-testes.txt

## 10. Documentacao interativa

Swagger:
http://localhost:8000/docs

OpenAPI:
http://localhost:8000/openapi.json

ReDoc:
http://localhost:8000/redoc

## 11. Limitacoes

A implementacao realiza verificacoes referenciais
na camada de servico, mas nao garante atomicidade
distribuida em operacoes concorrentes.

Falhas parciais de escrita sao identificadas,
mas ainda nao possuem compensacao automatica.

O metodo PUT realiza atualizacoes parciais.

O CRUD nao implementa regras comerciais como
baixa automatica de estoque ou recalculo de pedidos.

A unicidade global de email nao e garantida.

## 12. Conclusao

A implementacao disponibiliza uma interface global
de acesso aos dados distribuidos, abstraindo
a localizacao fisica dos fragmentos e os diferentes
SGBDs utilizados pelo projeto.
