import unittest
from collections import defaultdict
from datetime import datetime
from decimal import Decimal

from gateway.adapters.types import AdapterResult, ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.types import Operation
from gateway.services.crud import CRUDGlobalError, GlobalCRUDService


def corresponde(registro, filtros):
    for campo, condicao in (filtros or {}).items():
        valor = registro.get(campo)

        if isinstance(condicao, dict):
            if "in" in condicao and valor not in condicao["in"]:
                return False
            if "eq" in condicao and valor != condicao["eq"]:
                return False
        elif valor != condicao:
            return False

    return True


class RegistryEmMemoria:
    """Registry falso que guarda os registros por fragmento."""

    def __init__(self):
        self.fragmentos = defaultdict(list)
        self.acessos = []
        self.falhas = {}

    def executar_rota(self, rota, operacao):
        self.acessos.append((rota.fragmento, operacao))

        if rota.fragmento in self.falhas:
            return AdapterResult.failure(*self.falhas[rota.fragmento])

        registros = self.fragmentos[rota.fragmento]

        if operacao == Operation.FIND:
            dados = [
                dict(r) for r in registros
                if corresponde(r, rota.filtros)
            ]
            return AdapterResult.success(dados=dados, total=len(dados))

        if operacao == Operation.INSERT:
            registros.append(dict(rota.dados))
            return AdapterResult.success(dados=dict(rota.dados), total=1)

        if operacao == Operation.UPDATE:
            total = 0
            for registro in registros:
                if corresponde(registro, rota.filtros):
                    registro.update(rota.dados)
                    total += 1
            return AdapterResult.success(total=total)

        if operacao == Operation.DELETE:
            restantes = [
                r for r in registros
                if not corresponde(r, rota.filtros)
            ]
            total = len(registros) - len(restantes)
            self.fragmentos[rota.fragmento] = restantes
            return AdapterResult.success(total=total)

        raise AssertionError(f"Operacao inesperada: {operacao}")


CLIENTE_SUL = {
    "id_cliente": 1,
    "nome": "Ana",
    "email": "ana@teste.com",
    "telefone": None,
    "cidade": "Curitiba",
    "estado": "PR",
    "regiao": "Sul"
}

PRODUTO = {
    "id_produto": 5,
    "nome": "Mouse",
    "categoria": "Perifericos",
    "preco": Decimal("80.00"),
    "descricao": "Sem fio",
    "estoque": 12
}


class TestGlobalCRUDService(unittest.TestCase):

    def setUp(self):
        self.registry = RegistryEmMemoria()
        self.service = GlobalCRUDService(
            catalogo=Catalog(),
            registry=self.registry
        )

    def test_cliente_sul_grava_somente_no_fragmento_cli_s(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        escritas = [
            fragmento for fragmento, operacao in self.registry.acessos
            if operacao == Operation.INSERT
        ]
        self.assertEqual(escritas, ["CLI_S"])
        self.assertEqual(len(self.registry.fragmentos["CLI_S"]), 1)

    def test_cliente_criado_e_reconstruido(self):
        criado = self.service.criar("Cliente", dict(CLIENTE_SUL))

        self.assertEqual(criado["email"], "ana@teste.com")
        self.assertEqual(
            self.service.buscar_por_id("Cliente", 1)["regiao"], "Sul"
        )

    def test_cliente_duplicado_retorna_duplicate_key(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.criar("Cliente", dict(CLIENTE_SUL))

        self.assertEqual(contexto.exception.codigo, ErrorCode.DUPLICATE_KEY)

    def test_buscar_inexistente_retorna_record_not_found(self):
        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.buscar_por_id("Cliente", 999)

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.RECORD_NOT_FOUND
        )

    def test_produto_grava_nos_dois_fragmentos_verticais(self):
        self.service.criar("Produto", dict(PRODUTO))

        comercial = self.registry.fragmentos["PROD_COMERCIAL"][0]
        operacional = self.registry.fragmentos["PROD_OPERACIONAL"][0]

        self.assertEqual(
            set(comercial), {"id_produto", "nome", "categoria", "preco"}
        )
        self.assertEqual(
            set(operacional), {"id_produto", "descricao", "estoque"}
        )

    def test_produto_reconstruido_por_juncao(self):
        self.service.criar("Produto", dict(PRODUTO))

        produto = self.service.buscar_por_id("Produto", 5)

        self.assertEqual(produto["nome"], "Mouse")
        self.assertEqual(produto["estoque"], 12)

    def test_fragmentos_verticais_inconsistentes_retorna_partial_failure(self):
        self.registry.fragmentos["PROD_COMERCIAL"].append(
            {"id_produto": 9, "nome": "X", "categoria": "Y",
             "preco": Decimal("1")}
        )

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.listar("Produto")

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.PARTIAL_FAILURE
        )

    def test_id_duplicado_entre_fragmentos_horizontais(self):
        self.registry.fragmentos["CLI_S"].append(dict(CLIENTE_SUL))
        self.registry.fragmentos["CLI_SE"].append(
            dict(CLIENTE_SUL, regiao="Sudeste", estado="SP")
        )

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.listar("Cliente")

        self.assertEqual(contexto.exception.codigo, ErrorCode.DUPLICATE_KEY)

    def test_falha_do_adapter_propaga_codigo(self):
        self.registry.falhas["CLI_S"] = (
            ErrorCode.CONNECTION_ERROR, "MySQL fora do ar"
        )

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.listar("Cliente", filtros={"regiao": "Sul"})

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.CONNECTION_ERROR
        )

    def test_listar_por_regiao_acessa_um_fragmento(self):
        self.service.listar("Cliente", filtros={"regiao": "Norte"})

        self.assertEqual(
            [f for f, _ in self.registry.acessos], ["CLI_N"]
        )

    def test_pedido_com_regiao_diferente_do_cliente_rejeitado(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.criar("Pedido", {
                "id_pedido": 10,
                "id_cliente": 1,
                "data_pedido": datetime(2026, 1, 1),
                "valor_total": Decimal("10.00"),
                "status": "pendente",
                "regiao": "Norte"
            })

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_item_vai_para_fragmento_derivado_do_pedido(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))
        self.service.criar("Produto", dict(PRODUTO))
        self.service.criar("Pedido", {
            "id_pedido": 10,
            "id_cliente": 1,
            "data_pedido": datetime(2026, 1, 1),
            "valor_total": Decimal("160.00"),
            "status": "pendente",
            "regiao": "Sul"
        })

        self.service.criar("Item_Pedido", {
            "id_item": 100,
            "id_pedido": 10,
            "id_produto": 5,
            "quantidade": 2,
            "preco_unitario": Decimal("80.00")
        })

        self.assertEqual(len(self.registry.fragmentos["ITEM_S"]), 1)
        self.assertEqual(self.registry.fragmentos["ITEM_N"], [])

    def test_atualizar_sem_mudanca_nao_escreve(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))
        self.registry.acessos.clear()

        self.service.atualizar("Cliente", 1, {"nome": "Ana"})

        self.assertNotIn(
            Operation.UPDATE,
            [operacao for _, operacao in self.registry.acessos]
        )

    def test_atualizar_estado_de_outra_regiao_rejeitado(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.atualizar("Cliente", 1, {"estado": "SP"})

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.VALIDATION_ERROR
        )

    def test_atualizar_cliente(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        atualizado = self.service.atualizar(
            "Cliente", 1, {"nome": "Ana Souza"}
        )

        self.assertEqual(atualizado["nome"], "Ana Souza")

    def test_excluir_cliente(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        self.service.excluir("Cliente", 1)

        self.assertEqual(self.registry.fragmentos["CLI_S"], [])

    def test_excluir_cliente_com_pedido_bloqueado(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))
        self.service.criar("Pedido", {
            "id_pedido": 10,
            "id_cliente": 1,
            "data_pedido": datetime(2026, 1, 1),
            "valor_total": Decimal("10.00"),
            "status": "pendente",
            "regiao": "Sul"
        })

        with self.assertRaises(CRUDGlobalError):
            self.service.excluir("Cliente", 1)

        self.assertEqual(len(self.registry.fragmentos["CLI_S"]), 1)

    def test_email_repetido_em_outra_regiao_rejeitado(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        outro = dict(
            CLIENTE_SUL, id_cliente=2, regiao="Norte",
            estado="AM", cidade="Manaus"
        )

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.criar("Cliente", outro)

        self.assertEqual(contexto.exception.codigo, ErrorCode.DUPLICATE_KEY)
        self.assertEqual(self.registry.fragmentos["CLI_N"], [])

    def test_atualizar_para_email_de_outro_cliente_rejeitado(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))
        self.service.criar("Cliente", dict(
            CLIENTE_SUL, id_cliente=2, email="bia@teste.com",
            regiao="Norte", estado="AM", cidade="Manaus"
        ))

        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.atualizar(
                "Cliente", 2, {"email": "ana@teste.com"}
            )

        self.assertEqual(contexto.exception.codigo, ErrorCode.DUPLICATE_KEY)

    def test_atualizar_mantendo_proprio_email_permitido(self):
        self.service.criar("Cliente", dict(CLIENTE_SUL))

        atualizado = self.service.atualizar(
            "Cliente", 1, {"email": "ana@teste.com", "nome": "Ana B"}
        )

        self.assertEqual(atualizado["nome"], "Ana B")

    def test_entidade_invalida(self):
        with self.assertRaises(CRUDGlobalError) as contexto:
            self.service.criar("Fornecedor", {})

        self.assertEqual(
            contexto.exception.codigo, ErrorCode.VALIDATION_ERROR
        )


if __name__ == "__main__":
    unittest.main()
