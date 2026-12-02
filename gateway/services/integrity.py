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
