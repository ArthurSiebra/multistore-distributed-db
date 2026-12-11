from gateway.adapters.types import ErrorCode


class IntegrityService:

    DEPENDENCIAS = {
        "Cliente": [
            ("Pedido", "id_cliente"),
            ("Avaliacao", "id_cliente")
        ],
        "Produto": [
            ("Item_Pedido", "id_produto"),
            ("Avaliacao", "id_produto")
        ],
        "Pedido": [
            ("Item_Pedido", "id_pedido")
        ],
        "Item_Pedido": [],
        "Avaliacao": []
    }

    def __init__(self, service):
        self.service = service

    def validar_exclusao(self, entidade, identificador):

        from gateway.services.crud import CRUDGlobalError

        dependencias = self.DEPENDENCIAS.get(
            entidade,
            []
        )

        for entidade_filha, atributo in dependencias:

            plano = self.service.router.planejar_leitura(
                entidade_filha,
                filtros={atributo: identificador}
            )

            resultados = self.service._executar_leitura(
                plano
            )

            for resultado in resultados:

                if resultado.dados:

                    raise CRUDGlobalError(
                        ErrorCode.VALIDATION_ERROR,
                        f"Exclusao bloqueada: "
                        f"{entidade} possui referencias "
                        f"em {entidade_filha}"
                    )

    STATUS_COMPRA_VERIFICADA = {
        "pago",
        "confirmado",
        "enviado",
        "entregue"
    }

    def validar_compra_verificada(
        self,
        id_cliente,
        id_produto,
        regiao=None
    ):

        from gateway.services.crud import CRUDGlobalError

        filtros_pedidos = {
            "id_cliente": id_cliente
        }

        fragmento_pai = None

        if regiao is not None:

            filtros_pedidos["regiao"] = regiao

            fragmentos = (
                self.service.router.catalogo.listar_fragmentos(
                    "Pedido"
                )
            )

            for nome, configuracao in fragmentos.items():

                if configuracao["predicado"]["regiao"] == regiao:
                    fragmento_pai = nome
                    break

            if fragmento_pai is None:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Regiao do cliente invalida"
                )

        plano_pedidos = self.service.router.planejar_leitura(
            "Pedido",
            filtros=filtros_pedidos
        )

        resultados_pedidos = self.service._executar_leitura(
            plano_pedidos
        )

        pedidos_validos = []

        for resultado in resultados_pedidos:

            for pedido in resultado.dados or []:

                if (
                    pedido["status"].strip().casefold()
                    in self.STATUS_COMPRA_VERIFICADA
                ):

                    pedidos_validos.append(
                        pedido["id_pedido"]
                    )

        if not pedidos_validos:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Avaliacao bloqueada: cliente nao possui "
                "pedidos com compra verificada"
            )

        plano_itens = self.service.router.planejar_leitura(
            "Item_Pedido",
            filtros={
                "id_pedido": {"in": pedidos_validos},
                "id_produto": id_produto
            },
            fragmento_pai=fragmento_pai
        )

        resultados_itens = self.service._executar_leitura(
            plano_itens
        )

        for resultado in resultados_itens:

            if resultado.dados:
                return

        raise CRUDGlobalError(
            ErrorCode.VALIDATION_ERROR,
            "Avaliacao bloqueada: cliente nao adquiriu "
            "o produto informado"
        )
