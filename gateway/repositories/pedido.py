from gateway.repositories.retry import retry_deadlock

from decimal import Decimal

from pydantic import ValidationError

from gateway.schemas.pedido import PedidoCreate
from gateway.schemas.item_pedido import ItemPedidoCreate
from gateway.services.identificadores import ID_MINIMO_SAGA

import json

from contextlib import contextmanager

from gateway.adapters.types import ErrorCode
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.routing import (
    FragmentRouter,
    RoutingError
)
from gateway.services.crud import CRUDGlobalError


class PedidoRepository:

    OPERACAO = "CRIAR_PEDIDO"

    def __init__(self, registry=None):

        self.registry = (
            registry if registry is not None
            else AdapterRegistry()
        )

        self.catalogo = self.registry.catalogo

        self.router = FragmentRouter(
            self.catalogo
        )

    def _resolver_fragmentos(self, regiao):

        try:

            plano_cliente = self.router.planejar_leitura(
                "Cliente",
                filtros={"regiao": regiao}
            )

            plano_pedido = self.router.planejar_leitura(
                "Pedido",
                filtros={"regiao": regiao}
            )

            if (
                len(plano_cliente.rotas) != 1
                or len(plano_pedido.rotas) != 1
            ):
                raise RoutingError(
                    "Roteamento regional ambiguo."
                )

            cliente = plano_cliente.rotas[0]
            pedido = plano_pedido.rotas[0]

            plano_item = self.router.planejar_leitura(
                "Item_Pedido",
                fragmento_pai=pedido.fragmento
            )

            if len(plano_item.rotas) != 1:

                raise RoutingError(
                    "Fragmento de itens ambiguo."
                )

            item = plano_item.rotas[0]

            if not (
                cliente.sgbd
                == pedido.sgbd
                == item.sgbd
            ):
                raise RoutingError(
                    "Fragmentos nao estao no mesmo SGBD."
                )

            if pedido.sgbd not in {
                "postgresql", "mysql"
            }:
                raise RoutingError(
                    "SGBD regional nao suportado."
                )

            return {
                "regiao": regiao,
                "sgbd": pedido.sgbd,
                "cliente": cliente.fragmento,
                "pedido": pedido.fragmento,
                "item": item.fragmento
            }

        except RoutingError as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                str(erro)
            ) from erro

    @contextmanager
    def _transacao(self, sgbd):

        adapter = self.registry.obter_adapter(
            sgbd
        )

        if sgbd == "postgresql":

            with adapter._cursor() as cursor:

                yield cursor

        elif sgbd == "mysql":

            with adapter._transacao(
                isolamento="READ COMMITTED"
            ) as cursor:

                yield cursor

        else:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "SGBD nao suporta transacao regional."
            )

    def _tabela(self, sgbd, fragmento):

        adapter = self.registry.obter_adapter(
            sgbd
        )

        if sgbd == "postgresql":

            tabela = adapter._validate_fragment(
                fragmento
            )

            return f'public."{tabela}"'

        if sgbd == "mysql":

            adapter._fragmento(fragmento)

            return f'`{fragmento}`'

        raise CRUDGlobalError(
            ErrorCode.VALIDATION_ERROR,
            "SGBD nao suportado."
        )

    @staticmethod
    def _serializar(dados):

        return json.dumps(
            dados,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False
        )

    @staticmethod
    def _normalizar_operacao(registro):

        if registro is None:
            return None

        registro = dict(registro)

        registro["id_saga"] = str(
            registro["id_saga"]
        )

        if isinstance(
            registro["dados"], (str, bytes)
        ):
            registro["dados"] = json.loads(
                registro["dados"]
            )

        return registro

    def _buscar_operacao(
        self, cursor, id_saga, bloquear=False
    ):

        consulta = """
            SELECT *
            FROM saga_operacao
            WHERE id_saga = %s
              AND operacao = %s
        """

        if bloquear:
            consulta += " FOR UPDATE"

        cursor.execute(
            consulta,
            (str(id_saga), self.OPERACAO)
        )

        return self._normalizar_operacao(
            cursor.fetchone()
        )

    def consultar_operacao(
        self, id_saga, regiao
    ):

        rota = self._resolver_fragmentos(
            regiao
        )

        with self._transacao(
            rota["sgbd"]
        ) as cursor:

            return self._buscar_operacao(
                cursor,
                id_saga
            )

    def _validar_operacao(
        self, registro, rota, plano
    ):

        if (
            registro["fragmento"] != rota["pedido"]
            or registro["id_pedido"]
            != plano["pedido"]["id_pedido"]
            or registro["dados"] != plano
        ):

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Operacao existente incompativel."
            )

    def _registrar_operacao(
        self, cursor, rota,
        id_saga, plano, estado
    ):

        from mysql.connector.errors import IntegrityError

        valores = (
            str(id_saga),
            self.OPERACAO,
            plano["pedido"]["id_pedido"],
            rota["pedido"],
            estado,
            self._serializar(plano)
        )

        consulta = """
            INSERT INTO saga_operacao (
                id_saga,
                operacao,
                id_pedido,
                fragmento,
                estado,
                dados
            )
            VALUES (%s, %s, %s, %s, %s, %s)
        """

        if rota["sgbd"] == "postgresql":

            consulta += """
                ON CONFLICT (
                    id_saga, operacao
                ) DO NOTHING
                RETURNING id_saga
            """

            cursor.execute(consulta, valores)

            criada = cursor.fetchone() is not None

        else:

            try:

                cursor.execute(consulta, valores)

                criada = True

            except IntegrityError as erro:

                if erro.errno != 1062:
                    raise

                criada = False

        registro = self._buscar_operacao(
            cursor,
            id_saga,
            bloquear=True
        )

        if registro is None:

            raise CRUDGlobalError(
                ErrorCode.DATABASE_ERROR,
                "Registro da operacao nao encontrado."
            )

        self._validar_operacao(
            registro, rota, plano
        )

        return registro, criada

    def _validar_plano(self, plano):

        try:

            if not isinstance(plano, dict):
                raise ValueError("Plano invalido.")

            if set(plano) != {"pedido", "itens"}:
                raise ValueError("Estrutura invalida.")

            pedido = PedidoCreate.model_validate(
                plano["pedido"]
            )

            if not isinstance(plano["itens"], list):
                raise ValueError("Itens invalidos.")

            if not 1 <= len(plano["itens"]) <= 100:
                raise ValueError(
                    "Quantidade de itens invalida."
                )

            itens = [
                ItemPedidoCreate.model_validate(item)
                for item in plano["itens"]
            ]

            if pedido.id_pedido < ID_MINIMO_SAGA:

                raise ValueError(
                    "Identificador comercial invalido."
                )

            identificadores = set()
            produtos = set()

            total = Decimal("0.00")

            for item in itens:

                if item.id_pedido != pedido.id_pedido:

                    raise ValueError(
                        "Item pertence a outro pedido."
                    )

                if item.id_item < ID_MINIMO_SAGA:

                    raise ValueError(
                        "Identificador de item invalido."
                    )

                if item.id_item in identificadores:

                    raise ValueError(
                        "Identificador de item duplicado."
                    )

                if item.id_produto in produtos:

                    raise ValueError(
                        "Produto duplicado no plano."
                    )

                identificadores.add(item.id_item)
                produtos.add(item.id_produto)

                total += (
                    item.quantidade
                    * item.preco_unitario
                )

            if total != pedido.valor_total:

                raise ValueError(
                    "Valor total do pedido inconsistente."
                )

            return {
                "pedido": pedido.model_dump(
                    mode="json"
                ),
                "itens": [
                    item.model_dump(mode="json")
                    for item in sorted(
                        itens,
                        key=lambda item: item.id_produto
                    )
                ]
            }

        except (
            ValidationError,
            ValueError,
            TypeError,
            KeyError
        ) as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                f"Plano comercial invalido: {erro}"
            ) from erro

    @retry_deadlock
    def criar(self, id_saga, plano):

        plano = self._validar_plano(plano)

        pedido = PedidoCreate.model_validate(
            plano["pedido"]
        )

        itens = [
            ItemPedidoCreate.model_validate(item)
            for item in plano["itens"]
        ]

        rota = self._resolver_fragmentos(
            plano["pedido"]["regiao"]
        )

        sgbd = rota["sgbd"]

        tabela_cliente = self._tabela(
            sgbd, rota["cliente"]
        )

        tabela_pedido = self._tabela(
            sgbd, rota["pedido"]
        )

        tabela_item = self._tabela(
            sgbd, rota["item"]
        )

        with self._transacao(sgbd) as cursor:

            registro, criada = (
                self._registrar_operacao(
                    cursor,
                    rota,
                    id_saga,
                    plano,
                    "EXECUTADA"
                )
            )

            if registro["estado"] == "COMPENSADA":

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Operacao regional ja compensada."
                )

            if not criada:

                return registro

            cursor.execute(
                f"""
                SELECT id_cliente
                FROM {tabela_cliente}
                WHERE id_cliente = %s
                FOR UPDATE
                """,
                (pedido.id_cliente,)
            )

            if cursor.fetchone() is None:

                raise CRUDGlobalError(
                    ErrorCode.RECORD_NOT_FOUND,
                    "Cliente nao encontrado na regiao."
                )

            cursor.execute(
                f"""
                INSERT INTO {tabela_pedido} (
                    id_pedido,
                    id_cliente,
                    data_pedido,
                    valor_total,
                    status,
                    regiao
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (
                    pedido.id_pedido,
                    pedido.id_cliente,
                    pedido.data_pedido,
                    pedido.valor_total,
                    pedido.status,
                    plano["pedido"]["regiao"]
                )
            )

            for item in itens:

                cursor.execute(
                    f"""
                    INSERT INTO {tabela_item} (
                        id_item,
                        id_pedido,
                        id_produto,
                        quantidade,
                        preco_unitario
                    )
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (
                        item.id_item,
                        item.id_pedido,
                        item.id_produto,
                        item.quantidade,
                        item.preco_unitario
                    )
                )

            return registro

    @retry_deadlock
    def compensar(self, id_saga, plano):

        plano = self._validar_plano(plano)

        pedido = plano["pedido"]

        rota = self._resolver_fragmentos(
            pedido["regiao"]
        )

        sgbd = rota["sgbd"]

        tabela_pedido = self._tabela(
            sgbd, rota["pedido"]
        )

        tabela_item = self._tabela(
            sgbd, rota["item"]
        )

        with self._transacao(sgbd) as cursor:

            registro, criada = (
                self._registrar_operacao(
                    cursor,
                    rota,
                    id_saga,
                    plano,
                    "COMPENSADA"
                )
            )

            if criada:
                return registro

            if registro["estado"] == "COMPENSADA":
                return registro

            if registro["estado"] != "EXECUTADA":

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Estado regional invalido."
                )

            cursor.execute(
                f"""
                SELECT id_pedido
                FROM {tabela_pedido}
                WHERE id_pedido = %s
                  AND id_cliente = %s
                FOR UPDATE
                """,
                (
                    pedido["id_pedido"],
                    pedido["id_cliente"]
                )
            )

            if cursor.fetchone() is None:

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Pedido da Saga nao encontrado."
                )

            cursor.execute(
                f"""
                SELECT id_item
                FROM {tabela_item}
                WHERE id_pedido = %s
                FOR UPDATE
                """,
                (pedido["id_pedido"],)
            )

            encontrados = {
                item["id_item"]
                for item in cursor.fetchall()
            }

            esperados = {
                item["id_item"]
                for item in plano["itens"]
            }

            if encontrados != esperados:

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Itens do pedido divergentes do plano."
                )

            for item in plano["itens"]:

                cursor.execute(
                    f"""
                    DELETE FROM {tabela_item}
                    WHERE id_item = %s
                      AND id_pedido = %s
                    """,
                    (
                        item["id_item"],
                        pedido["id_pedido"]
                    )
                )

                if cursor.rowcount != 1:

                    raise CRUDGlobalError(
                        ErrorCode.PARTIAL_FAILURE,
                        "Falha ao compensar item."
                    )

            cursor.execute(
                f"""
                DELETE FROM {tabela_pedido}
                WHERE id_pedido = %s
                  AND id_cliente = %s
                """,
                (
                    pedido["id_pedido"],
                    pedido["id_cliente"]
                )
            )

            if cursor.rowcount != 1:

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Falha ao compensar pedido."
                )

            cursor.execute(
                """
                UPDATE saga_operacao
                SET estado = 'COMPENSADA',
                    atualizado_em = CURRENT_TIMESTAMP
                WHERE id_saga = %s
                  AND operacao = %s
                  AND estado = 'EXECUTADA'
                """,
                (
                    str(id_saga),
                    self.OPERACAO
                )
            )

            if cursor.rowcount != 1:

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Falha ao atualizar diario regional."
                )

            return self._buscar_operacao(
                cursor,
                id_saga
            )
