import json
from pathlib import Path
from copy import deepcopy


CATALOG_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "catalogo.json"
)


class CatalogError(Exception):
    """Erro relacionado ao catalogo global."""


class Catalog:

    def __init__(self, caminho=None):
        self.caminho = (
            Path(caminho)
            if caminho is not None
            else CATALOG_PATH
        )

        self._dados = self._carregar()
        self._validar()
        self._validar_estrutura()

    def _carregar(self):
        try:
            with self.caminho.open(
                "r", encoding="utf-8"
            ) as arquivo:
                return json.load(arquivo)

        except FileNotFoundError as erro:
            raise CatalogError(
                f"Catalogo nao encontrado: {self.caminho}"
            ) from erro

        except json.JSONDecodeError as erro:
            raise CatalogError(
                "Catalogo possui JSON invalido."
            ) from erro

        except OSError as erro:
            raise CatalogError(
                "Nao foi possivel ler o catalogo."
            ) from erro

    def _validar(self):
        if not isinstance(self._dados, dict):
            raise CatalogError(
                "O catalogo deve ser um objeto JSON."
            )

        campos = ("sgbds", "regioes", "entidades")

        for campo in campos:
            valor = self._dados.get(campo)

            if not isinstance(valor, dict) or not valor:
                raise CatalogError(
                    f"Secao obrigatoria invalida: {campo}"
                )

    def listar_sgbds(self):
        return list(self._dados["sgbds"])

    def listar_regioes(self):
        return deepcopy(self._dados["regioes"])

    def listar_entidades(self):
        return list(self._dados["entidades"])

    def obter_sgbd(self, nome):
        sgbds = self._dados["sgbds"]

        if nome not in sgbds:
            raise CatalogError(
                f"SGBD inexistente: {nome}"
            )

        return deepcopy(sgbds[nome])

    def obter_entidade(self, nome):
        entidades = self._dados["entidades"]

        if nome not in entidades:
            raise CatalogError(
                f"Entidade inexistente: {nome}"
            )

        return deepcopy(entidades[nome])

    def listar_fragmentos(self, entidade):
        dados = self.obter_entidade(entidade)

        return deepcopy(dados["fragmentos"])

    def obter_fragmento(self, entidade, fragmento):
        fragmentos = self.listar_fragmentos(entidade)

        if fragmento not in fragmentos:
            raise CatalogError(
                f"Fragmento inexistente: {fragmento}"
            )

        return deepcopy(fragmentos[fragmento])

    def obter_tipo_fragmentacao(self, entidade):
        dados = self.obter_entidade(entidade)

        return dados["tipo_fragmentacao"]

    def obter_chave_primaria(self, entidade):
        dados = self.obter_entidade(entidade)

        return dados["chave_primaria"]

    def _validar_estrutura(self):
        sgbds = self._dados["sgbds"]
        entidades = self._dados["entidades"]
        regioes = self._dados["regioes"]

        tipos_validos = {
            "horizontal_primaria",
            "horizontal_derivada",
            "vertical",
            "nao_fragmentada"
        }

        for nome, sgbd in sgbds.items():
            if not isinstance(sgbd, dict):
                raise CatalogError(
                    f"SGBD invalido: {nome}"
                )

            if sgbd.get("tipo") not in {
                "relacional", "documental"
            }:
                raise CatalogError(
                    f"Tipo de SGBD invalido: {nome}"
                )

            if not self._texto_valido(sgbd.get("adapter")):
                raise CatalogError(
                    f"Adapter invalido: {nome}"
                )

        if not all(
            self._texto_valido(regiao)
            for regiao in regioes.values()
        ):
            raise CatalogError("Regioes invalidas.")

        if len(set(regioes.values())) != len(regioes):
            raise CatalogError("Regioes duplicadas.")

        fragmentos_globais = set()

        for nome, entidade in entidades.items():

            if not isinstance(entidade, dict):
                raise CatalogError(
                    f"Entidade invalida: {nome}"
                )

            tipo = entidade.get("tipo_fragmentacao")

            if tipo not in tipos_validos:
                raise CatalogError(
                    f"Tipo de fragmentacao invalido: {nome}"
                )

            if not self._texto_valido(
                entidade.get("chave_primaria")
            ):
                raise CatalogError(
                    f"Chave primaria invalida: {nome}"
                )

            fragmentos = entidade.get("fragmentos")

            if not isinstance(fragmentos, dict) or not fragmentos:
                raise CatalogError(
                    f"Entidade sem fragmentos: {nome}"
                )

            for identificador, fragmento in fragmentos.items():

                if identificador in fragmentos_globais:
                    raise CatalogError(
                        f"Fragmento duplicado: {identificador}"
                    )

                fragmentos_globais.add(identificador)

                if not isinstance(fragmento, dict):
                    raise CatalogError(
                        f"Fragmento invalido: {identificador}"
                    )

                sgbd = fragmento.get("sgbd")

                if not isinstance(sgbd, str) or sgbd not in sgbds:
                    raise CatalogError(
                        f"SGBD inexistente no fragmento: "
                        f"{identificador}"
                    )

                if sgbds[sgbd]["tipo"] == "documental":
                    if not self._texto_valido(
                        fragmento.get("colecao")
                    ):
                        raise CatalogError(
                            f"Colecao invalida: {identificador}"
                        )

        for nome, entidade in entidades.items():
            tipo = entidade["tipo_fragmentacao"]

            if tipo == "horizontal_primaria":
                self._validar_horizontal(nome, entidade)

            elif tipo == "horizontal_derivada":
                self._validar_derivada(nome, entidade)

            elif tipo == "vertical":
                self._validar_vertical(nome, entidade)

            elif tipo == "nao_fragmentada":
                if len(entidade["fragmentos"]) != 1:
                    raise CatalogError(
                        f"Entidade nao fragmentada invalida: {nome}"
                    )

    @staticmethod
    def _texto_valido(valor):
        return isinstance(valor, str) and bool(valor.strip())

    def _validar_horizontal(self, nome, entidade):
        atributo = entidade.get("atributo_fragmentacao")

        if atributo != "regiao":
            raise CatalogError(
                f"Atributo de fragmentacao invalido: {nome}"
            )

        regioes_validas = set(
            self._dados["regioes"].values()
        )

        regioes_encontradas = set()

        for identificador, fragmento in entidade["fragmentos"].items():

            predicado = fragmento.get("predicado")

            if not isinstance(predicado, dict):
                raise CatalogError(
                    f"Predicado invalido: {identificador}"
                )

            if set(predicado) != {atributo}:
                raise CatalogError(
                    f"Atributos do predicado invalidos: {identificador}"
                )

            regiao = predicado.get(atributo)

            if not isinstance(regiao, str) or regiao not in regioes_validas:
                raise CatalogError(
                    f"Regiao invalida: {identificador}"
                )

            if regiao in regioes_encontradas:
                raise CatalogError(
                    f"Sobreposicao de fragmentos: {nome}"
                )

            regioes_encontradas.add(regiao)

        if regioes_encontradas != regioes_validas:
            raise CatalogError(
                f"Fragmentacao horizontal incompleta: {nome}"
            )

    def _validar_derivada(self, nome, entidade):
        pai = entidade.get("derivada_de")

        if not isinstance(pai, str) or pai not in self._dados["entidades"]:
            raise CatalogError(
                f"Entidade pai inexistente: {nome}"
            )

        entidade_pai = self._dados["entidades"][pai]

        if entidade_pai["tipo_fragmentacao"] != "horizontal_primaria":
            raise CatalogError(
                f"Fragmentacao da entidade pai invalida: {nome}"
            )

        chave = entidade.get("chave_relacionamento")

        if chave != entidade_pai["chave_primaria"]:
            raise CatalogError(
                f"Chave de relacionamento invalida: {nome}"
            )

        fragmentos_pai = entidade_pai["fragmentos"]
        referencias = set()

        for identificador, fragmento in entidade["fragmentos"].items():

            referencia = fragmento.get("fragmento_pai")

            if not isinstance(referencia, str) or referencia not in fragmentos_pai:
                raise CatalogError(
                    f"Fragmento pai inexistente: {identificador}"
                )

            if referencia in referencias:
                raise CatalogError(
                    f"Fragmento pai repetido: {referencia}"
                )

            if fragmento["sgbd"] != fragmentos_pai[referencia]["sgbd"]:
                raise CatalogError(
                    f"SGBD diferente do fragmento pai: {identificador}"
                )

            referencias.add(referencia)

        if referencias != set(fragmentos_pai):
            raise CatalogError(
                f"Fragmentacao derivada incompleta: {nome}"
            )

    def _validar_vertical(self, nome, entidade):
        chave = entidade["chave_primaria"]
        atributos_encontrados = set()
        fragmentos = entidade["fragmentos"]

        if len(fragmentos) < 2:
            raise CatalogError(
                f"Fragmentacao vertical invalida: {nome}"
            )

        for identificador, fragmento in fragmentos.items():

            atributos = fragmento.get("atributos")

            if not isinstance(atributos, list) or not atributos:
                raise CatalogError(
                    f"Atributos invalidos: {identificador}"
                )

            if not all(
                self._texto_valido(atributo)
                for atributo in atributos
            ):
                raise CatalogError(
                    f"Atributo invalido: {identificador}"
                )

            if len(set(atributos)) != len(atributos):
                raise CatalogError(
                    f"Atributos duplicados: {identificador}"
                )

            if chave not in atributos:
                raise CatalogError(
                    f"Chave primaria ausente: {identificador}"
                )

            atributos_sem_chave = set(atributos) - {chave}

            if atributos_encontrados & atributos_sem_chave:
                raise CatalogError(
                    f"Sobreposicao vertical: {nome}"
                )

            atributos_encontrados.update(atributos_sem_chave)

        reconstrucao = entidade.get("reconstrucao")

        if not isinstance(reconstrucao, dict):
            raise CatalogError(
                f"Reconstrucao invalida: {nome}"
            )

        if reconstrucao.get("operacao") != "JOIN":
            raise CatalogError(
                f"Operacao de reconstrucao invalida: {nome}"
            )

        if reconstrucao.get("chave") != chave:
            raise CatalogError(
                f"Chave de reconstrucao invalida: {nome}"
            )
