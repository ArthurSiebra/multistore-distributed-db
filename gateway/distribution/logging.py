import logging

from gateway.monitoring.metrics import registrar_acesso_fragmento

logger = logging.getLogger("multistore.distribution")

logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = logging.StreamHandler()

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )

    handler.setFormatter(formatter)
    logger.addHandler(handler)

logger.propagate = False


def registrar_acesso(
    rota, operacao, status,
    duracao_ms=None
):
    logger.info(
        "ACESSO | consulta_id=%s | "
        "entidade=%s | operacao=%s | "
        "fragmento=%s | sgbd=%s | "
        "status=%s | duracao_ms=%s",
        rota.consulta_id,
        rota.entidade,
        operacao,
        rota.fragmento,
        rota.sgbd,
        status,
        duracao_ms
    )

    registrar_acesso_fragmento(
        rota, operacao, status, duracao_ms
    )


def registrar_plano(plano, catalogo=None):

    selecionados = [
        rota.fragmento for rota in plano.rotas
    ]

    disponiveis = (
        list(catalogo.listar_fragmentos(plano.entidade))
        if catalogo is not None
        else selecionados.copy()
    )

    descartados = [
        fragmento
        for fragmento in disponiveis
        if fragmento not in selecionados
    ]

    reducao = (
        round(
            len(descartados) / len(disponiveis) * 100,
            2
        )
        if disponiveis
        else 0.0
    )

    logger.info(
        "PLANO | consulta_id=%s | "
        "entidade=%s | operacao=%s | "
        "fragmentos=%s | sgbds=%s | "
        "reconstrucao=%s | "
        "fragmentos_disponiveis=%s | "
        "fragmentos_selecionados=%s | "
        "fragmentos_descartados=%s | "
        "total_disponiveis=%s | "
        "total_selecionados=%s | "
        "total_descartados=%s | "
        "reducao_planejada_pct=%s",
        plano.consulta_id,
        plano.entidade,
        plano.operacao,
        selecionados,
        plano.sgbds,
        plano.reconstrucao,
        disponiveis,
        selecionados,
        descartados,
        len(disponiveis),
        len(selecionados),
        len(descartados),
        reducao
    )
