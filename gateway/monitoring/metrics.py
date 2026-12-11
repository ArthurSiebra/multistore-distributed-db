from time import perf_counter

from prometheus_client import Counter, Gauge, Histogram
from starlette.middleware.base import BaseHTTPMiddleware


ROTA_NAO_MAPEADA = "nao_mapeada"

STATUS_FINAIS = {"sucesso", "falha", "excecao"}


HTTP_REQUESTS = Counter(
    "multistore_http_requests_total",
    "Requisicoes HTTP atendidas pelo gateway.",
    ["metodo", "rota", "status"]
)

HTTP_LATENCY = Histogram(
    "multistore_http_request_duration_seconds",
    "Latencia das requisicoes HTTP do gateway.",
    ["metodo", "rota"]
)

FRAGMENT_ACCESS = Counter(
    "multistore_fragment_access_total",
    "Acessos concluidos aos fragmentos distribuidos.",
    ["entidade", "fragmento", "sgbd", "operacao", "status"]
)

FRAGMENT_LATENCY = Histogram(
    "multistore_fragment_access_duration_seconds",
    "Duracao dos acessos aos fragmentos por SGBD.",
    ["sgbd"]
)

SGBD_UP = Gauge(
    "multistore_sgbd_up",
    "Disponibilidade do SGBD na ultima verificacao (1 = up).",
    ["sgbd"]
)

SAGAS = Counter(
    "multistore_saga_total",
    "Respostas de compra por estado da Saga (inclui repeticoes idempotentes).",
    ["estado"]
)

ESTADOS_SAGA = (
    "CONCLUIDA",
    "REJEITADA",
    "COMPENSADA",
    "FALHA_COMPENSACAO",
    "RECUPERACAO_PENDENTE"
)

for _estado in ESTADOS_SAGA:
    SAGAS.labels(_estado)


def _rota(request):
    rota = request.scope.get("route")
    caminho = getattr(rota, "path", None)

    return caminho or ROTA_NAO_MAPEADA


class MetricsMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request, call_next):
        inicio = perf_counter()
        status = 500

        try:
            resposta = await call_next(request)
            status = resposta.status_code
            return resposta

        finally:
            rota = _rota(request)

            HTTP_REQUESTS.labels(
                request.method, rota, str(status)
            ).inc()

            HTTP_LATENCY.labels(
                request.method, rota
            ).observe(perf_counter() - inicio)


def registrar_acesso_fragmento(
    rota, operacao, status, duracao_ms=None
):
    if status not in STATUS_FINAIS:
        return

    FRAGMENT_ACCESS.labels(
        rota.entidade,
        rota.fragmento,
        rota.sgbd,
        str(operacao),
        status
    ).inc()

    if duracao_ms is not None:
        FRAGMENT_LATENCY.labels(rota.sgbd).observe(
            duracao_ms / 1000
        )


def registrar_saude(databases):
    for sgbd, estado in databases.items():
        SGBD_UP.labels(sgbd).set(1 if estado == "up" else 0)


def registrar_saga(estado):
    SAGAS.labels(estado).inc()
