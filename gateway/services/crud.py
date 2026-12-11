from gateway.adapters.types import ErrorCode
from gateway.distribution.catalog import Catalog
from gateway.distribution.registry import AdapterRegistry
from gateway.distribution.routing import FragmentRouter
from gateway.distribution.logging import registrar_plano


class CRUDGlobalError(Exception):

    def __init__(self, codigo, mensagem):
        self.codigo = codigo
        self.mensagem = mensagem

        super().__init__(mensagem)


class GlobalCRUDService:

    def __init__(
        self,
        catalogo=None,
        router=None,
        registry=None
    ):
        self.catalogo = (
            catalogo if catalogo is not None
            else Catalog()
        )

        self.router = (
            router if router is not None
            else FragmentRouter(self.catalogo)
        )

        self.registry = (
            registry if registry is not None
            else AdapterRegistry(self.catalogo)
        )

    def _executar_rota(self, rota, operacao):

        resultado = self.registry.executar_rota(
            rota,
            operacao
        )

        if not resultado.sucesso:

            if resultado.erro is not None:
                raise CRUDGlobalError(
                    resultado.erro.codigo,
                    resultado.erro.mensagem
                )

            raise CRUDGlobalError(
                ErrorCode.DATABASE_ERROR,
                "Falha ao executar operacao"
            )

        return resultado

    def _executar_leitura(self, plano):

        registrar_plano(plano, self.catalogo)

        resultados = []

        for rota in plano.rotas:

            resultado = self._executar_rota(
                rota,
                plano.operacao
            )

            resultados.append(resultado)

        return resultados

    def _reconstruir_union(self, resultados, chave):

        registros = []
        identificadores = set()

        for resultado in resultados:

            for registro in resultado.dados or []:

                identificador = registro[chave]

                if identificador in identificadores:
                    raise CRUDGlobalError(
                        ErrorCode.DUPLICATE_KEY,
                        f"Identificador global duplicado: {identificador}"
                    )

                identificadores.add(identificador)
                registros.append(registro.copy())

        return registros

    def _reconstruir_join(self, resultados, chave):

        if not resultados:
            return []

        fragmentos = []

        for resultado in resultados:

            indice = {}

            for registro in resultado.dados or []:

                identificador = registro[chave]

                if identificador in indice:
                    raise CRUDGlobalError(
                        ErrorCode.DUPLICATE_KEY,
                        f"Identificador duplicado: {identificador}"
                    )

                indice[identificador] = registro

            fragmentos.append(indice)

        identificadores = set(fragmentos[0])

        for fragmento in fragmentos[1:]:

            if set(fragmento) != identificadores:
                raise CRUDGlobalError(
                    ErrorCode.PARTIAL_FAILURE,
                    "Inconsistencia entre fragmentos verticais"
                )

        registros = []

        for identificador in sorted(identificadores):

            registro = {}

            for fragmento in fragmentos:
                registro.update(
                    fragmento[identificador]
                )

            registros.append(registro)

        return registros

    def listar(self, entidade, filtros=None):

        from gateway.distribution.types import Reconstruction
        from gateway.distribution.routing import RoutingError
        from gateway.adapters.exceptions import ValidationException

        try:
            plano = self.router.planejar_leitura(
                entidade,
                filtros=filtros
            )

        except (RoutingError, ValidationException) as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                str(erro)
            ) from erro

        resultados = self._executar_leitura(plano)

        chave = self.catalogo.obter_chave_primaria(
            entidade
        )

        if plano.reconstrucao == Reconstruction.JOIN:

            registros = self._reconstruir_join(
                resultados,
                chave
            )

        else:

            registros = self._reconstruir_union(
                resultados,
                chave
            )

        return sorted(
            registros,
            key=lambda registro: registro[chave]
        )

    def buscar_por_id(self, entidade, identificador):

        from gateway.distribution.types import Reconstruction

        chave = self.catalogo.obter_chave_primaria(
            entidade
        )

        if (
            type(identificador) is not int
            or identificador <= 0
            or identificador > 9223372036854775807
        ):
            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Identificador invalido"
            )

        plano = self.router.planejar_leitura(
            entidade,
            filtros={chave: identificador}
        )

        resultados = self._executar_leitura(plano)

        if plano.reconstrucao == Reconstruction.JOIN:

            registros = self._reconstruir_join(
                resultados,
                chave
            )

        else:

            registros = self._reconstruir_union(
                resultados,
                chave
            )

        if not registros:
            raise CRUDGlobalError(
                ErrorCode.RECORD_NOT_FOUND,
                f"{entidade} nao encontrado: {identificador}"
            )

        return registros[0]

    def _garantir_id_disponivel(
        self,
        entidade,
        identificador
    ):

        try:
            self.buscar_por_id(
                entidade,
                identificador
            )

        except CRUDGlobalError as erro:

            if erro.codigo == ErrorCode.RECORD_NOT_FOUND:
                return

            raise

        raise CRUDGlobalError(
            ErrorCode.DUPLICATE_KEY,
            f"{entidade} ja existe: {identificador}"
        )

    def _garantir_email_disponivel(
        self,
        email,
        ignorar_id=None
    ):
        # O UNIQUE dos SGBDs vale por fragmento; a regra de
        # negocio exige email unico entre todas as regioes.
        plano = self.router.planejar_leitura(
            "Cliente",
            filtros={"email": email}
        )

        for resultado in self._executar_leitura(plano):

            for registro in resultado.dados or []:

                if registro["id_cliente"] != ignorar_id:
                    raise CRUDGlobalError(
                        ErrorCode.DUPLICATE_KEY,
                        "Email ja cadastrado para outro cliente"
                    )

    def _executar_escrita(self, plano):

        registrar_plano(plano, self.catalogo)

        resultados = []

        for rota in plano.rotas:

            try:

                resultado = self._executar_rota(
                    rota,
                    plano.operacao
                )

                resultados.append(resultado)

            except Exception as erro:

                if resultados:
                    raise CRUDGlobalError(
                        ErrorCode.PARTIAL_FAILURE,
                        "Falha parcial na escrita distribuida"
                    ) from erro

                raise

        return resultados

    def criar(self, entidade, dados):

        from gateway.distribution.types import Operation
        from gateway.schemas.cliente import ClienteCreate
        from gateway.schemas.produto import ProdutoCreate
        from gateway.schemas.pedido import PedidoCreate
        from gateway.schemas.item_pedido import ItemPedidoCreate
        from gateway.schemas.avaliacao import AvaliacaoCreate
        from pydantic import ValidationError

        schemas = {
            "Cliente": ClienteCreate,
            "Produto": ProdutoCreate,
            "Pedido": PedidoCreate,
            "Item_Pedido": ItemPedidoCreate,
            "Avaliacao": AvaliacaoCreate
        }

        if entidade not in schemas:
            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Entidade invalida"
            )

        try:
            dados = schemas[entidade](
                **dados
            ).model_dump()

        except ValidationError as erro:
            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                str(erro)
            ) from erro

        chave = self.catalogo.obter_chave_primaria(
            entidade
        )

        identificador = dados[chave]

        if entidade in {"Pedido", "Item_Pedido"}:

            from gateway.services.identificadores import (
                ID_MINIMO_SAGA
            )

            if identificador >= ID_MINIMO_SAGA:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Identificador reservado para "
                    "operacoes comerciais da Saga"
                )

        self._garantir_id_disponivel(
            entidade,
            identificador
        )

        if entidade == "Cliente":
            self._garantir_email_disponivel(dados["email"])

        fragmento_pai = None

        if entidade == "Pedido":

            cliente = self.buscar_por_id(
                "Cliente",
                dados["id_cliente"]
            )

            if cliente["regiao"] != dados["regiao"]:
                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Regiao do pedido incompativel com o cliente"
                )

        elif entidade == "Item_Pedido":

            pedido = self.buscar_por_id(
                "Pedido",
                dados["id_pedido"]
            )

            self.buscar_por_id(
                "Produto",
                dados["id_produto"]
            )

            fragmentos = self.catalogo.listar_fragmentos(
                "Pedido"
            )

            for nome, configuracao in fragmentos.items():

                if configuracao["predicado"]["regiao"] == pedido["regiao"]:
                    fragmento_pai = nome
                    break

            if fragmento_pai is None:
                raise CRUDGlobalError(
                    ErrorCode.FRAGMENT_NOT_FOUND,
                    "Fragmento do pedido nao encontrado"
                )

        elif entidade == "Avaliacao":

            cliente = self.buscar_por_id(
                "Cliente",
                dados["id_cliente"]
            )

            self.buscar_por_id(
                "Produto",
                dados["id_produto"]
            )

            from gateway.services.integrity import IntegrityService

            integrity = IntegrityService(self)

            integrity.validar_compra_verificada(
                dados["id_cliente"],
                dados["id_produto"],
                regiao=cliente["regiao"]
            )

        plano = self.router.planejar_escrita(
            entidade,
            Operation.INSERT,
            dados=dados,
            fragmento_pai=fragmento_pai
        )

        self._executar_escrita(plano)

        return self.buscar_por_id(
            entidade,
            identificador
        )

    def _contexto_escrita(self, entidade, registro):

        chave = self.catalogo.obter_chave_primaria(
            entidade
        )

        filtros = {chave: registro[chave]}
        fragmento_pai = None

        if entidade in {"Cliente", "Pedido"}:

            filtros["regiao"] = registro["regiao"]

        elif entidade == "Item_Pedido":

            pedido = self.buscar_por_id(
                "Pedido",
                registro["id_pedido"]
            )

            fragmentos = self.catalogo.listar_fragmentos(
                "Pedido"
            )

            for nome, configuracao in fragmentos.items():

                if configuracao["predicado"]["regiao"] == pedido["regiao"]:
                    fragmento_pai = nome
                    break

            if fragmento_pai is None:
                raise CRUDGlobalError(
                    ErrorCode.FRAGMENT_NOT_FOUND,
                    "Fragmento pai nao encontrado"
                )

        return filtros, fragmento_pai

    def atualizar(self, entidade, identificador, dados):

        from gateway.distribution.types import Operation
        from gateway.schemas.cliente import (
            ClienteUpdate,
            ESTADOS_POR_REGIAO
        )
        from gateway.schemas.produto import ProdutoUpdate
        from gateway.schemas.pedido import PedidoUpdate
        from gateway.schemas.item_pedido import ItemPedidoUpdate
        from gateway.schemas.avaliacao import AvaliacaoUpdate
        from pydantic import ValidationError

        schemas = {
            "Cliente": ClienteUpdate,
            "Produto": ProdutoUpdate,
            "Pedido": PedidoUpdate,
            "Item_Pedido": ItemPedidoUpdate,
            "Avaliacao": AvaliacaoUpdate
        }

        if entidade not in schemas:
            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                "Entidade invalida"
            )

        try:

            dados = schemas[entidade](
                **dados
            ).model_dump(exclude_unset=True)

        except ValidationError as erro:

            raise CRUDGlobalError(
                ErrorCode.VALIDATION_ERROR,
                str(erro)
            ) from erro

        registro = self.buscar_por_id(
            entidade,
            identificador
        )

        if entidade == "Cliente" and "estado" in dados:

            regiao = registro["regiao"]

            if dados["estado"] not in ESTADOS_POR_REGIAO[regiao]:

                raise CRUDGlobalError(
                    ErrorCode.VALIDATION_ERROR,
                    "Estado incompativel com a regiao atual"
                )

        # Evitar escritas quando os valores permanecem iguais.
        dados = {
            campo: valor
            for campo, valor in dados.items()
            if registro.get(campo) != valor
        }

        if not dados:
            return registro

        if entidade == "Cliente" and "email" in dados:
            self._garantir_email_disponivel(
                dados["email"],
                ignorar_id=identificador
            )

        filtros, fragmento_pai = self._contexto_escrita(
            entidade,
            registro
        )

        plano = self.router.planejar_escrita(
            entidade,
            Operation.UPDATE,
            dados=dados,
            filtros=filtros,
            fragmento_pai=fragmento_pai
        )

        self._executar_escrita(plano)

        return self.buscar_por_id(
            entidade,
            identificador
        )

    def excluir(self, entidade, identificador):

        from gateway.distribution.types import Operation
        from gateway.services.integrity import IntegrityService

        registro = self.buscar_por_id(
            entidade,
            identificador
        )

        integrity = IntegrityService(self)

        integrity.validar_exclusao(
            entidade,
            identificador
        )

        filtros, fragmento_pai = self._contexto_escrita(
            entidade,
            registro
        )

        plano = self.router.planejar_escrita(
            entidade,
            Operation.DELETE,
            filtros=filtros,
            fragmento_pai=fragmento_pai
        )

        self._executar_escrita(plano)

        try:

            self.buscar_por_id(
                entidade,
                identificador
            )

        except CRUDGlobalError as erro:

            if erro.codigo == ErrorCode.RECORD_NOT_FOUND:
                return registro

            raise

        raise CRUDGlobalError(
            ErrorCode.DATABASE_ERROR,
            "Registro permaneceu armazenado apos exclusao"
        )
