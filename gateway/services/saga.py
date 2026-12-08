from datetime import datetime, timezone
from decimal import Decimal

from pydantic import ValidationError

from gateway.adapters.types import ErrorCode
from gateway.distribution.registry import AdapterRegistry

from gateway.repositories.saga import SagaRepository
from gateway.repositories.estoque import EstoqueRepository
from gateway.repositories.pedido import PedidoRepository

from gateway.schemas.compra import CompraCreate

from gateway.services.crud import (
    GlobalCRUDService,
    CRUDGlobalError
)

from gateway.services.identificadores import (
    IdentificadorService
)


class SagaService:

    ESTADOS_TERMINAIS = {
        "CONCLUIDA",
        "COMPENSADA",
        "REJEITADA"
    }

    VALOR_MAXIMO = Decimal("9999999999.99")

    def __init__(self, registry=None):

        self.registry = (
            registry if registry is not None
            else AdapterRegistry()
        )

        self.sagas = SagaRepository(
            self.registry
        )

        self.estoque = EstoqueRepository(
            self.registry
        )

        self.pedidos = PedidoRepository(
            self.registry
        )

        self.identificadores = IdentificadorService(
            self.registry
        )

        self.crud = GlobalCRUDService(
            catalogo=self.registry.catalogo,
            registry=self.registry
        )

    @staticmethod
    def _normalizar_solicitacao(solicitacao):

        try:

            if isinstance(solicitacao, CompraCreate):

                solicitacao = solicitacao.model_dump()

            compra = CompraCreate.model_validate(
                solicitacao
            )

            return compra.model_dump(mode="json")

        except ValidationError as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                f"Solicitacao de compra invalida: {erro}"
            ) from erro

    def _preparar_plano(self, solicitacao):

        solicitacao = self._normalizar_solicitacao(
            solicitacao
        )

        cliente = self.crud.buscar_por_id(
            "Cliente",
            solicitacao["id_cliente"]
        )

        regiao = cliente["regiao"]

        itens_preparados = []

        valor_total = Decimal("0.00")

        for item in solicitacao["itens"]:

            produto = self.crud.buscar_por_id(
                "Produto",
                item["id_produto"]
            )

            preco = Decimal(
                str(produto["preco"])
            )

            quantidade = item["quantidade"]

            if not preco.is_finite() or preco < 0:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Preco de produto invalido."
                )

            subtotal = preco * quantidade

            valor_total += subtotal

            if valor_total > self.VALOR_MAXIMO:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Valor total excede o limite permitido."
                )

            itens_preparados.append({
                "id_produto": item["id_produto"],
                "quantidade": quantidade,
                "preco_unitario": str(
                    preco.quantize(Decimal("0.01"))
                )
            })

        id_pedido = self.identificadores.gerar(
            "Pedido"
        )

        itens = []

        for item in itens_preparados:

            id_item = self.identificadores.gerar(
                "Item_Pedido"
            )

            itens.append({
                "id_item": id_item,
                "id_pedido": id_pedido,
                **item
            })

        data_pedido = datetime.now(
            timezone.utc
        ).replace(
            tzinfo=None,
            microsecond=0
        )

        plano = {
            "pedido": {
                "id_pedido": id_pedido,
                "id_cliente": solicitacao["id_cliente"],
                "data_pedido": data_pedido.isoformat(),
                "valor_total": str(
                    valor_total.quantize(
                        Decimal("0.01")
                    )
                ),
                "status": "Confirmado",
                "regiao": regiao
            },
            "itens": itens
        }

        return self.pedidos._validar_plano(plano)

    def _compensar(self, saga, motivo):

        id_saga = str(saga["id_saga"])
        plano = saga["plano"]

        rota = self.pedidos._resolver_fragmentos(
            plano["pedido"]["regiao"]
        )

        if saga["estado"] != "COMPENSANDO":

            saga = self.sagas.atualizar_estado(
                id_saga,
                "COMPENSANDO",
                saga["estado"],
                erro=motivo
            )

        operacao = "COMPENSAR_PEDIDO"
        sgbd = rota["sgbd"]
        fragmento = rota["pedido"]

        try:

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "INICIADA",
                fragmento=fragmento
            )

            self.pedidos.compensar(
                id_saga, plano
            )

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "COMPENSADA",
                fragmento=fragmento
            )

            operacao = "COMPENSAR_ESTOQUE"
            sgbd = "mysql"
            fragmento = "PROD_OPERACIONAL"

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "INICIADA",
                fragmento=fragmento
            )

            self.estoque.compensar(id_saga)

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "COMPENSADA",
                fragmento=fragmento
            )

        except Exception as erro:

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "FALHA_COMPENSACAO",
                fragmento=fragmento,
                erro=str(erro)
            )

            return self.sagas.atualizar_estado(
                id_saga,
                "FALHA_COMPENSACAO",
                "COMPENSANDO",
                erro=motivo
            )

        return self.sagas.atualizar_estado(
            id_saga,
            "COMPENSADA",
            "COMPENSANDO",
            erro=motivo
        )

    def _executar_plano(self, saga):

        id_saga = str(saga["id_saga"])
        plano = saga["plano"]

        rota = self.pedidos._resolver_fragmentos(
            plano["pedido"]["regiao"]
        )

        operacao = "RESERVAR_ESTOQUE"
        sgbd = "mysql"
        fragmento = "PROD_OPERACIONAL"

        try:

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "INICIADA",
                fragmento=fragmento
            )

            reservas = self.estoque.reservar(
                id_saga,
                plano["itens"]
            )

            esperadas = {
                item["id_produto"]: item["quantidade"]
                for item in plano["itens"]
            }

            encontradas = {
                reserva["id_produto"]: reserva["quantidade"]
                for reserva in reservas
                if reserva["estado"] == "RESERVADA"
            }

            if encontradas != esperadas:

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Reservas divergentes do plano."
                )

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "CONCLUIDA",
                fragmento=fragmento
            )

            operacao = "CRIAR_PEDIDO"
            sgbd = rota["sgbd"]
            fragmento = rota["pedido"]

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "INICIADA",
                fragmento=fragmento
            )

            registro = self.pedidos.criar(
                id_saga,
                plano
            )

            if registro["estado"] != "EXECUTADA":

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Pedido nao confirmado."
                )

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "CONCLUIDA",
                fragmento=fragmento
            )

        except Exception as erro:

            self.sagas.registrar_etapa(
                id_saga,
                operacao,
                sgbd,
                "INDETERMINADA",
                fragmento=fragmento,
                erro=str(erro)
            )

            return self._compensar(
                saga,
                str(erro)
            )

        resultado = {
            "id_saga": id_saga,
            "pedido": plano["pedido"],
            "itens": plano["itens"]
        }

        return self.sagas.atualizar_estado(
            id_saga,
            "CONCLUIDA",
            "EM_EXECUCAO",
            resultado=resultado
        )

    def executar_compra(self, chave, solicitacao):

        solicitacao = self._normalizar_solicitacao(
            solicitacao
        )

        saga, criada = self.sagas.criar_ou_obter(
            chave,
            solicitacao
        )

        id_saga = str(saga["id_saga"])

        with self.sagas.bloquear_execucao(id_saga):

            saga = self.sagas.buscar(id_saga)

            estado = saga["estado"]

            if estado in self.ESTADOS_TERMINAIS:

                return saga

            if estado in {
                "COMPENSANDO",
                "FALHA_COMPENSACAO"
            }:

                return self._compensar(
                    saga,
                    saga["erro"] or "Retomada da compensacao."
                )

            if estado == "RECUPERACAO_PENDENTE":

                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Saga necessita de recuperacao."
                )

            if estado == "INICIADA":

                if saga["plano"] is None:

                    try:

                        plano = self._preparar_plano(
                            saga["solicitacao"]
                        )

                    except CRUDGlobalError as erro:

                        if erro.codigo not in {
                            ErrorCode.VALIDATION_ERROR,
                            ErrorCode.RECORD_NOT_FOUND
                        }:

                            raise

                        return self.sagas.atualizar_estado(
                            id_saga,
                            "REJEITADA",
                            "INICIADA",
                            erro=str(erro)
                        )

                    saga = self.sagas.salvar_plano(
                        id_saga,
                        plano["pedido"]["id_pedido"],
                        plano["pedido"]["regiao"],
                        Decimal(
                            plano["pedido"]["valor_total"]
                        ),
                        plano
                    )

                saga = self.sagas.atualizar_estado(
                    id_saga,
                    "EM_EXECUCAO",
                    "INICIADA"
                )

            if saga["estado"] == "EM_EXECUCAO":

                return self._executar_plano(saga)

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Estado da Saga nao suportado."
            )
