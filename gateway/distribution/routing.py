from copy import deepcopy

from gateway.adapters.filters import validate_filters

from .catalog import Catalog
from .types import (
    Operation,
    Reconstruction,
    FragmentRoute,
    RoutingPlan
)


class RoutingError(Exception):
    """Erro relacionado ao roteamento distribuido."""


class FragmentRouter:

    def __init__(self, catalogo=None):
        self.catalogo = (
            catalogo if catalogo is not None else Catalog()
        )

    def _criar_rota(
        self, entidade, fragmento, filtros=None, dados=None
    ):
        configuracao = self.catalogo.obter_fragmento(
            entidade, fragmento
        )

        return FragmentRoute(
            entidade=entidade,
            fragmento=fragmento,
            sgbd=configuracao["sgbd"],
            filtros=deepcopy(filtros),
            dados=deepcopy(dados)
        )

    def _extrair_regioes(self, filtros, atributo):
        if not filtros or atributo not in filtros:
            return None

        valor = filtros[atributo]

        if not isinstance(valor, dict):
            if not isinstance(valor, str):
                raise RoutingError("Regiao invalida.")

            regioes = {valor}

        elif "eq" in valor:
            if not isinstance(valor["eq"], str):
                raise RoutingError("Regiao invalida.")

            regioes = {valor["eq"]}

        elif "in" in valor:
            if not all(
                isinstance(regiao, str)
                for regiao in valor["in"]
            ):
                raise RoutingError("Regioes invalidas.")

            regioes = set(valor["in"])

        else:
            return None

        validas = set(
            self.catalogo.listar_regioes().values()
        )

        if not regioes.issubset(validas):
            raise RoutingError(
                "Regiao nao cadastrada no catalogo."
            )

        return regioes

    def _selecionar_horizontal(self, entidade, filtros):
        configuracao = self.catalogo.obter_entidade(
            entidade
        )

        atributo = configuracao["atributo_fragmentacao"]

        regioes = self._extrair_regioes(
            filtros, atributo
        )

        selecionados = []

        for nome, fragmento in configuracao["fragmentos"].items():

            regiao = fragmento["predicado"][atributo]

            if regioes is None or regiao in regioes:
                selecionados.append(nome)

        return selecionados

    def _leitura_horizontal(
        self, entidade, operacao, filtros
    ):
        fragmentos = self._selecionar_horizontal(
            entidade, filtros
        )

        rotas = [
            self._criar_rota(
                entidade, fragmento, filtros
            )
            for fragmento in fragmentos
        ]

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=rotas,
            reconstrucao=(
                Reconstruction.UNION
                if len(rotas) > 1
                and operacao == Operation.FIND
                else Reconstruction.NONE
            )
        )

    def planejar_leitura(
        self, entidade, filtros=None,
        operacao=Operation.FIND,
        fragmento_pai=None,
        atributos=None
    ):
        validate_filters(filtros)

        if operacao not in {
            Operation.FIND, Operation.COUNT
        }:
            raise RoutingError(
                "Operacao de leitura invalida."
            )

        tipo = self.catalogo.obter_tipo_fragmentacao(
            entidade
        )

        if fragmento_pai is not None and tipo != "horizontal_derivada":
            raise RoutingError(
                "Fragmento pai permitido apenas na fragmentacao derivada."
            )

        if tipo == "vertical":
            return self._leitura_vertical(
                entidade, operacao,
                filtros, atributos
            )

        if atributos is not None:
            raise RoutingError(
                "Projecao disponivel apenas para fragmentacao vertical."
            )

        if tipo == "nao_fragmentada":
            return self._rotear_nao_fragmentada(
                entidade, operacao, filtros
            )

        if tipo == "horizontal_derivada":
            if filtros and "regiao" in filtros:
                raise RoutingError(
                    "Item_Pedido nao possui atributo regiao."
                )

            return self._leitura_derivada(
                entidade, operacao, filtros,
                fragmento_pai
            )

        if tipo == "horizontal_primaria":
            return self._leitura_horizontal(
                entidade, operacao, filtros
            )

        raise RoutingError(
            f"Roteamento ainda nao implementado: {tipo}"
        )

    def _leitura_derivada(
        self, entidade, operacao, filtros,
        fragmento_pai=None
    ):
        configuracao = self.catalogo.obter_entidade(
            entidade
        )

        pai = configuracao["derivada_de"]

        fragmentos_pai = self.catalogo.listar_fragmentos(
            pai
        )

        if fragmento_pai is not None:
            if fragmento_pai not in fragmentos_pai:
                raise RoutingError(
                    f"Fragmento pai invalido: {fragmento_pai}"
                )

        rotas = []

        for nome, fragmento in configuracao["fragmentos"].items():

            referencia = fragmento["fragmento_pai"]

            if fragmento_pai is None or referencia == fragmento_pai:

                rotas.append(
                    self._criar_rota(
                        entidade, nome, filtros
                    )
                )

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=rotas,
            reconstrucao=(
                Reconstruction.UNION
                if len(rotas) > 1
                and operacao == Operation.FIND
                else Reconstruction.NONE
            )
        )

    def planejar_escrita(
        self, entidade, operacao,
        dados=None, filtros=None,
        fragmento_pai=None
    ):
        if operacao not in {
            Operation.INSERT,
            Operation.UPDATE,
            Operation.DELETE
        }:
            raise RoutingError(
                "Operacao de escrita invalida."
            )

        configuracao = self.catalogo.obter_entidade(
            entidade
        )

        tipo = configuracao["tipo_fragmentacao"]

        if tipo not in {
            "horizontal_primaria",
            "horizontal_derivada",
            "vertical",
            "nao_fragmentada"
        }:
            raise RoutingError(
                f"Escrita ainda nao implementada: {tipo}"
            )

        if operacao in {
            Operation.INSERT, Operation.UPDATE
        }:
            if not isinstance(dados, dict) or not dados:
                raise RoutingError(
                    "Dados de escrita invalidos."
                )

        if operacao == Operation.INSERT:
            if filtros is not None:
                raise RoutingError(
                    "INSERT nao deve possuir filtros."
                )
        else:
            validate_filters(filtros, required=True)

        if operacao == Operation.DELETE and dados is not None:
            raise RoutingError(
                "DELETE nao deve possuir dados."
            )

        chave = configuracao["chave_primaria"]

        if operacao == Operation.UPDATE and chave in dados:
            raise RoutingError(
                "Alteracao de chave primaria nao permitida."
            )

        if tipo == "nao_fragmentada":

            if fragmento_pai is not None:
                raise RoutingError(
                    "Fragmento pai nao permitido."
                )

            return self._rotear_nao_fragmentada(
                entidade, operacao,
                filtros, dados
            )

        if tipo == "vertical":

            if fragmento_pai is not None:
                raise RoutingError(
                    "Fragmento pai nao permitido."
                )

            return self._escrita_vertical(
                entidade, operacao,
                dados, filtros
            )

        if tipo == "horizontal_primaria":

            if fragmento_pai is not None:
                raise RoutingError(
                    "Fragmento pai nao permitido."
                )

            fragmentos = self._escrita_horizontal(
                entidade, configuracao,
                operacao, dados, filtros
            )

        else:
            fragmentos = self._escrita_derivada(
                configuracao, operacao,
                dados, filtros, fragmento_pai
            )

        rotas = [
            self._criar_rota(
                entidade, fragmento,
                filtros, dados
            )
            for fragmento in fragmentos
        ]

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=rotas
        )

    def _escrita_horizontal(
        self, entidade, configuracao,
        operacao, dados, filtros
    ):
        atributo = configuracao[
            "atributo_fragmentacao"
        ]

        if operacao == Operation.INSERT:

            if atributo not in dados:
                raise RoutingError(
                    "Regiao obrigatoria para insercao."
                )

            if not isinstance(dados[atributo], str):
                raise RoutingError(
                    "Regiao de insercao invalida."
                )

            fragmentos = self._selecionar_horizontal(
                entidade,
                {atributo: dados[atributo]}
            )

        else:

            if operacao == Operation.UPDATE:
                if atributo in dados:
                    raise RoutingError(
                        "Alteracao de regiao exige migracao."
                    )

            fragmentos = self._selecionar_horizontal(
                entidade, filtros
            )

        if len(fragmentos) != 1:
            raise RoutingError(
                "Escrita exige um unico fragmento."
            )

        return fragmentos

    def _escrita_derivada(
        self, configuracao, operacao,
        dados, filtros, fragmento_pai
    ):
        if fragmento_pai is None:
            raise RoutingError(
                "Fragmento pai obrigatorio para escrita."
            )

        if dados and "regiao" in dados:
            raise RoutingError(
                "Item_Pedido nao possui atributo regiao."
            )

        if filtros and "regiao" in filtros:
            raise RoutingError(
                "Item_Pedido nao possui atributo regiao."
            )

        chave = configuracao["chave_relacionamento"]

        if operacao == Operation.INSERT:
            if chave not in dados or dados[chave] is None:
                raise RoutingError(
                    "Chave de relacionamento obrigatoria."
                )

        if operacao == Operation.UPDATE and chave in dados:
            raise RoutingError(
                "Alteracao do pedido pai nao permitida."
            )

        for nome, fragmento in configuracao["fragmentos"].items():

            if fragmento["fragmento_pai"] == fragmento_pai:
                return [nome]

        raise RoutingError(
            f"Fragmento pai invalido: {fragmento_pai}"
        )

    def _leitura_vertical(
        self, entidade, operacao,
        filtros, atributos=None
    ):
        configuracao = self.catalogo.obter_entidade(
            entidade
        )

        fragmentos = configuracao["fragmentos"]
        chave = configuracao["chave_primaria"]

        atributos_validos = set()

        for fragmento in fragmentos.values():
            atributos_validos.update(
                fragmento["atributos"]
            )

        if atributos is not None:
            if not isinstance(atributos, list) or not atributos:
                raise RoutingError(
                    "Lista de atributos invalida."
                )

            if not all(
                isinstance(atributo, str)
                for atributo in atributos
            ):
                raise RoutingError(
                    "Atributos invalidos."
                )

        solicitados = (
            set(atributos)
            if atributos is not None
            else atributos_validos.copy()
        )

        campos_filtro = set(filtros or {})

        necessarios = solicitados | campos_filtro

        invalidos = necessarios - atributos_validos

        if invalidos:
            raise RoutingError(
                f"Atributos inexistentes: {sorted(invalidos)}"
            )

        if operacao == Operation.COUNT:
            if atributos is not None:
                raise RoutingError(
                    "COUNT nao aceita projecao de atributos."
                )

            necessarios = campos_filtro | {chave}

        selecionados = []

        for nome, fragmento in fragmentos.items():

            campos = set(fragmento["atributos"])

            if campos & (necessarios - {chave}):
                selecionados.append(nome)

        if not selecionados:
            selecionados.append(next(iter(fragmentos)))

        precisa_join = len(selecionados) > 1

        rotas = []

        for nome in selecionados:

            campos = set(
                fragmentos[nome]["atributos"]
            )

            filtros_locais = {
                campo: valor
                for campo, valor in (filtros or {}).items()
                if campo in campos
            }

            rotas.append(
                self._criar_rota(
                    entidade,
                    nome,
                    filtros_locais or None
                )
            )

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=rotas,
            reconstrucao=(
                Reconstruction.JOIN
                if precisa_join
                else Reconstruction.NONE
            ),
            chave_reconstrucao=(
                chave if precisa_join else None
            ),
            atributos=deepcopy(atributos),
            filtros_globais=deepcopy(filtros)
        )

    def _escrita_vertical(
        self, entidade, operacao,
        dados=None, filtros=None
    ):
        configuracao = self.catalogo.obter_entidade(
            entidade
        )

        fragmentos = configuracao["fragmentos"]
        chave = configuracao["chave_primaria"]

        atributos_validos = set()

        for fragmento in fragmentos.values():
            atributos_validos.update(
                fragmento["atributos"]
            )

        campos_dados = set(dados or {})
        campos_filtro = set(filtros or {})

        invalidos = (
            campos_dados | campos_filtro
        ) - atributos_validos

        if invalidos:
            raise RoutingError(
                f"Atributos inexistentes: {sorted(invalidos)}"
            )

        if operacao == Operation.INSERT:

            if chave not in dados or dados[chave] is None:
                raise RoutingError(
                    "Chave primaria obrigatoria."
                )

            faltantes = atributos_validos - campos_dados

            if faltantes:
                raise RoutingError(
                    f"Atributos ausentes: {sorted(faltantes)}"
                )

        else:

            if campos_filtro != {chave}:
                raise RoutingError(
                    "Escrita vertical exige filtro pela chave primaria."
                )

            valor = filtros[chave]

            if isinstance(valor, dict):
                if set(valor) != {"eq"}:
                    raise RoutingError(
                        "Filtro exige igualdade pela chave primaria."
                    )

                valor = valor["eq"]

            if type(valor) is not int or valor <= 0:
                raise RoutingError(
                    "Identificador de produto invalido."
                )

        rotas = []

        for nome, fragmento in fragmentos.items():

            atributos = set(fragmento["atributos"])

            dados_locais = {
                campo: valor
                for campo, valor in (dados or {}).items()
                if campo in atributos
            }

            if operacao == Operation.UPDATE:
                if not dados_locais:
                    continue

            rotas.append(
                self._criar_rota(
                    entidade,
                    nome,
                    filtros,
                    dados_locais or None
                )
            )

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=rotas
        )

    def _rotear_nao_fragmentada(
        self, entidade, operacao,
        filtros=None, dados=None
    ):
        fragmentos = self.catalogo.listar_fragmentos(
            entidade
        )

        fragmento = next(iter(fragmentos))

        rota = self._criar_rota(
            entidade,
            fragmento,
            filtros,
            dados
        )

        return RoutingPlan(
            entidade=entidade,
            operacao=operacao,
            rotas=[rota],
            reconstrucao=Reconstruction.NONE
        )
