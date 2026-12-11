# Issue #20 - Gerador de Dados Sinteticos

## 1. Objetivo

Implementar um gerador reproduzivel de dados sinteticos
para as cinco entidades do MultiStore Distributed DB.

## 2. Implementacao

Arquivo: scripts/gerar_dados.py

O gerador utiliza bibliotecas nativas do Python,
sem adicionar dependencias externas.

Caracteristicas:

- Seed configuravel.
- Quantidades personalizaveis.
- Identificadores unicos por entidade.
- Emails sinteticos unicos.
- Distribuicao regional ponderada.
- Integridade referencial.
- Calculos monetarios em centavos.
- Exportacao em JSON.

## 3. Quantidades padrao

| Entidade | Registros |
|---|---:|
| Cliente | 2000 |
| Produto | 1000 |
| Pedido | 3000 |
| Item_Pedido | 5000 |
| Avaliacao | 1000 |
| Total | 12000 |

## 4. Distribuicao regional obtida

Seed utilizada: 42.

| Regiao | Peso | Clientes | Pedidos |
|---|---:|---:|---:|
| Norte | 9% | 162 | 244 |
| Nordeste | 27% | 555 | 836 |
| Centro-Oeste | 8% | 159 | 248 |
| Sudeste | 42% | 863 | 1298 |
| Sul | 14% | 261 | 374 |

## 5. Reprodutibilidade

Foram gerados dois arquivos independentes
utilizando a mesma seed e os mesmos parametros.

Ambos apresentaram o mesmo SHA-256:

7b56a7a6595ab522e92b15abd03774300729cb6f75ac6419a4812c4112ea3844

## 6. Integridade referencial

- Pedidos associados a clientes existentes.
- Pedidos localizados na regiao dos clientes.
- Itens associados a pedidos e produtos existentes.
- Avaliacoes associadas a clientes e produtos comprados.
- Cada pedido possui pelo menos um item.
- Valores dos pedidos correspondem a soma dos itens.

## 7. Como executar

Geracao padrao:

    python3 scripts/gerar_dados.py

Geracao com parametros personalizados:

    python3 scripts/gerar_dados.py \
      --seed 42 \
      --clientes 2000 \
      --produtos 1000 \
      --pedidos 3000 \
      --itens 5000 \
      --avaliacoes 1000

Arquivo de saida padrao:

    data/gerados/dataset.json

## 8. Testes automatizados

Arquivo: tests/test_gerador_dados.py

Cenarios contemplados:

- Quantidades geradas.
- Reprodutibilidade.
- Seeds diferentes.
- Unicidade dos identificadores e emails.
- Distribuicao regional.
- Integridade referencial.
- Consistencia monetaria.
- Consistencia temporal.
- Compatibilidade com schemas Pydantic.
- Exportacao JSON.
- Parametros personalizados e invalidos.

Evidencias: issue-20-testes.txt.

## 9. Limitacoes

A distribuicao regional e aproximada e nao representa
estatisticas oficiais.

O gerador nao realiza insercoes nos bancos de dados.

Os identificadores sao unicos dentro de cada entidade
do dataset, mas podem conflitar com registros existentes.

A geracao nao simula todas as regras comerciais,
como disponibilidade de estoque e avaliacoes restritas
a pedidos entregues.

A carga distribuida sera implementada na Issue #21.

## 10. Conclusao

O gerador permite produzir massas de dados sinteticos
reproduziveis para experimentos, testes de integridade
e futuras avaliacoes de desempenho do sistema.
