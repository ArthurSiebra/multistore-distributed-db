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
        id_produto
    ):

        from gateway.services.crud import CRUDGlobalError

        plano_pedidos = self.service.router.planejar_leitura(
            "Pedido",
            filtros={"id_cliente": id_cliente}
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
            }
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
