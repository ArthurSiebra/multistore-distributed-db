from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.types import FragmentRoute, Operation


class StatsService:

    def __init__(self, catalogo=None, registry=None):
        self.catalogo = (
            catalogo
            if catalogo is not None
            else (
                registry.catalogo
                if registry is not None
                else Catalog()
            )
        )

        self.registry = (
            registry
            if registry is not None
            else AdapterRegistry(self.catalogo)
        )

    def gerar_estatisticas(self):
        entidades = {}
        bancos = {
            sgbd: {
                "total_registros": 0,
                "fragmentos_consultados": 0,
                "fragmentos_com_falha": 0
            }
            for sgbd in self.catalogo.listar_sgbds()
        }

        total_fragmentos = 0
        total_falhas = 0

        for entidade in self.catalogo.listar_entidades():
            tipo = self.catalogo.obter_tipo_fragmentacao(
                entidade
            )

            fragmentos_catalogo = (
                self.catalogo.listar_fragmentos(entidade)
            )

            fragmentos_resultado = {}
            contagens_validas = []
            todos_sucesso = True

            for identificador, configuracao in (
                fragmentos_catalogo.items()
            ):
                total_fragmentos += 1
                sgbd = configuracao["sgbd"]

                rota = FragmentRoute(
                    entidade=entidade,
                    fragmento=identificador,
                    sgbd=sgbd
                )

                try:
                    resultado = self.registry.executar_rota(
                        rota,
                        Operation.COUNT
                    )

                    if not resultado.sucesso:
                        raise RuntimeError(
                            str(resultado.erro)
                        )

                    total = resultado.total

                    if not isinstance(total, int) or total < 0:
                        raise RuntimeError(
                            "Contagem retornada pelo adapter invalida."
                        )

                    fragmentos_resultado[identificador] = {
                        "sgbd": sgbd,
                        "sucesso": True,
                        "total": total,
                        "erro": None
                    }

                    contagens_validas.append(total)

                    bancos[sgbd]["total_registros"] += total
                    bancos[sgbd]["fragmentos_consultados"] += 1

                except Exception as erro:
                    todos_sucesso = False
                    total_falhas += 1

                    bancos[sgbd]["fragmentos_com_falha"] += 1

                    fragmentos_resultado[identificador] = {
                        "sgbd": sgbd,
                        "sucesso": False,
                        "total": None,
                        "erro": str(erro)
                    }

            consistente = None
            total_logico = None

            if todos_sucesso:
                if tipo == "vertical":
                    consistente = (
                        len(set(contagens_validas)) == 1
                    )

                    if consistente:
                        total_logico = contagens_validas[0]

                else:
                    consistente = True
                    total_logico = sum(contagens_validas)

            if not todos_sucesso:
                status = "parcial"
            elif consistente is False:
                status = "inconsistente"
            else:
                status = "sucesso"

            entidades[entidade] = {
                "tipo_fragmentacao": tipo,
                "status": status,
                "total_logico": total_logico,
                "consistente": consistente,
                "fragmentos": fragmentos_resultado
            }

        for dados_banco in bancos.values():
            dados_banco["completo"] = (
                dados_banco["fragmentos_com_falha"] == 0
            )

        return {
            "resumo": {
                "total_entidades": len(entidades),
                "total_fragmentos": total_fragmentos,
                "total_falhas": total_falhas,
                "completo": total_falhas == 0
            },
            "bancos": bancos,
            "entidades": entidades
        }
