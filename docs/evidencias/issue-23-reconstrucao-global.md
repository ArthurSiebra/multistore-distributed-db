# Issue #23 - Reconstrucao Global

## Objetivo

Implementar uma consulta REST capaz de reconstruir
entidades distribuidas entre diferentes fragmentos
e sistemas gerenciadores de bancos de dados.

## Implementacao

Endpoint:

GET /reconstrucao/{entidade}

A implementacao reutiliza o GlobalCRUDService,
evitando duplicacao da logica de reconstrucao.

## Estrategias de reconstrucao

| Entidade | Fragmentacao | Operacao | Fragmentos |
|---|---|---|---:|
| Cliente | Horizontal primaria | UNION | 5 |
| Pedido | Horizontal primaria | UNION | 5 |
| Item_Pedido | Horizontal derivada | UNION | 5 |
| Produto | Vertical | JOIN | 2 |
| Avaliacao | Nao fragmentada | NONE | 1 |

## Validacao experimental

Foram inseridos 22 registros logicos de teste,
distribuidos entre os tres SGBDs.

| SGBD | Fragmentos | Registros fisicos |
|---|---:|---:|
| PostgreSQL | 10 | 11 |
| MySQL | 7 | 8 |
| MongoDB | 1 | 5 |
| Total | 18 | 24 |

Resultados:

- 18 fragmentos consultados.
- 24 registros fisicos.
- 22 registros logicos reconstruidos.
- Zero divergencias de conteudo.
- Cinco entidades validadas.
- Tres SGBDs consultados com sucesso.

A diferenca entre os totais fisico e logico
ocorre devido a fragmentacao vertical de Produto.

## Testes automatizados

Foram implementados:

- 12 testes unitarios de reconstrucao.
- 6 testes de integracao HTTP.

Os testes verificam:

- Reconstrucao horizontal primaria e derivada.
- Juncao vertical por identificador.
- Identificadores duplicados.
- Inconsistencia entre fragmentos verticais.
- Fragmentos vazios.
- Falhas de conexao.
- Recuperacao de documentos do MongoDB.
- Comparacao entre fragmentos fisicos e relacao global.
- Validacao de entidade inexistente.

## Arquivos implementados

- gateway/routers/reconstrucao.py
- gateway/main.py
- tests/test_reconstrucao.py
- tests/test_reconstrucao_http.py

## Executar testes unitarios

docker exec multistore-gateway python -m unittest discover -s tests -p "test_reconstrucao.py" -v

## Executar testes de integracao

docker exec -e RUN_RECONSTRUCAO_INTEGRATION=1 multistore-gateway python -m unittest discover -s tests -p "test_reconstrucao_http.py" -v

## Limitacoes

- A consulta retorna a relacao completa, sem paginacao.
- Nao existe garantia de snapshot simultaneo entre SGBDs.
- Os testes de integracao exigem fragmentos populados.
- A validacao experimental utiliza uma massa controlada.
- A carga completa das issues anteriores nao faz parte
  desta validacao.

## Evidencias

Os resultados da suite de testes estao registrados
no arquivo issue-23-testes.txt.
