import logging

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
        "entidade=%s | operacao=%s | "
        "fragmento=%s | sgbd=%s | "
        "status=%s | duracao_ms=%s",
        rota.entidade,
        operacao,
        rota.fragmento,
        rota.sgbd,
        status,
        duracao_ms
    )


def registrar_plano(plano):
    logger.info(
        "PLANO | entidade=%s | operacao=%s | "
        "fragmentos=%s | sgbds=%s | "
        "reconstrucao=%s",
        plano.entidade,
        plano.operacao,
        [rota.fragmento for rota in plano.rotas],
        plano.sgbds,
        plano.reconstrucao
    )
