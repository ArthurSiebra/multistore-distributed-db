from gateway.adapters.base import DatabaseAdapter
from gateway.adapters.postgresql import PostgreSQLAdapter
from gateway.adapters.mysql import MySQLAdapter
from gateway.adapters.mongodb import MongoDBAdapter

from .catalog import Catalog


class RegistryError(Exception):
    """Erro relacionado ao registro de adapters."""


class AdapterRegistry:

    def __init__(self, catalogo=None):
        self.catalogo = (
            catalogo if catalogo is not None else Catalog()
        )

        self._adapters: dict[str, DatabaseAdapter] = {}

        self._classes = {
            "PostgreSQLAdapter": PostgreSQLAdapter,
            "MySQLAdapter": MySQLAdapter,
            "MongoDBAdapter": MongoDBAdapter
        }

        self._registrar_adapters()

    def _registrar_adapters(self):
        for sgbd in self.catalogo.listar_sgbds():

            configuracao = self.catalogo.obter_sgbd(sgbd)
            nome_adapter = configuracao["adapter"]

            classe = self._classes.get(nome_adapter)

            if classe is None:
                raise RegistryError(
                    f"Adapter desconhecido: {nome_adapter}"
                )

            self.registrar(sgbd, classe())

    def registrar(self, sgbd, adapter):
        if sgbd not in self.catalogo.listar_sgbds():
            raise RegistryError(
                f"SGBD nao cadastrado: {sgbd}"
            )

        if not isinstance(adapter, DatabaseAdapter):
            raise RegistryError(
                f"Adapter invalido para: {sgbd}"
            )

        self._adapters[sgbd] = adapter

    def obter_adapter(self, sgbd):
        if sgbd not in self._adapters:
            raise RegistryError(
                f"Adapter nao encontrado: {sgbd}"
            )

        return self._adapters[sgbd]

    def obter_adapter_fragmento(self, entidade, fragmento):
        configuracao = self.catalogo.obter_fragmento(
            entidade, fragmento
        )

        sgbd = configuracao["sgbd"]

        return self.obter_adapter(sgbd)

    def listar_adapters(self):
        return {
            sgbd: type(adapter).__name__
            for sgbd, adapter in self._adapters.items()
        }

    def executar_rota(self, rota, operacao):
        from time import perf_counter
        from .types import Operation
        from .logging import registrar_acesso

        configuracao = self.catalogo.obter_fragmento(
            rota.entidade,
            rota.fragmento
        )

        if configuracao["sgbd"] != rota.sgbd:
            raise RegistryError(
                "SGBD da rota diverge do catalogo."
            )

        adapter = self.obter_adapter(rota.sgbd)

        if operacao not in set(Operation):
            raise RegistryError(
                f"Operacao invalida: {operacao}"
            )

        registrar_acesso(
            rota, operacao, "iniciado"
        )

        inicio = perf_counter()

        try:

            if operacao == Operation.FIND:
                resultado = adapter.find(
                    rota.fragmento,
                    rota.filtros
                )

            elif operacao == Operation.COUNT:
                resultado = adapter.count(
                    rota.fragmento,
                    rota.filtros
                )

            elif operacao == Operation.AGGREGATE:
                resultado = adapter.aggregate_orders(
                    rota.fragmento,
                    rota.agrupamento or "regiao",
                    rota.filtros
                )

            elif operacao == Operation.AGGREGATE_SALES:
                resultado = adapter.aggregate_sales(
                    rota.fragmento,
                    rota.filtros
                )

            elif operacao == Operation.AGGREGATE_REVIEWS:
                resultado = adapter.aggregate_reviews(
                    rota.fragmento,
                    rota.filtros
                )

            elif operacao == Operation.INSERT:
                resultado = adapter.insert(
                    rota.fragmento,
                    rota.dados
                )

            elif operacao == Operation.UPDATE:
                resultado = adapter.update(
                    rota.fragmento,
                    rota.filtros,
                    rota.dados
                )

            elif operacao == Operation.DELETE:
                resultado = adapter.delete(
                    rota.fragmento,
                    rota.filtros
                )

        except Exception:

            duracao = round(
                (perf_counter() - inicio) * 1000, 2
            )

            registrar_acesso(
                rota, operacao,
                "excecao", duracao
            )

            raise

        duracao = round(
            (perf_counter() - inicio) * 1000, 2
        )

        status = (
            "sucesso"
            if resultado.sucesso
            else "falha"
        )

        registrar_acesso(
            rota, operacao,
            status, duracao
        )

        return resultado
