from fastapi import FastAPI

from gateway.core.config import settings
from gateway.core.exceptions import register_exception_handlers
from gateway.monitoring.metrics import MetricsMiddleware

from gateway.routers.health import router as health_router
from gateway.routers.clientes import router as clientes_router
from gateway.routers.produtos import router as produtos_router
from gateway.routers.pedidos import router as pedidos_router
from gateway.routers.itens_pedido import router as itens_pedido_router
from gateway.routers.avaliacoes import router as avaliacoes_router
from gateway.routers.stats import router as stats_router
from gateway.routers.reconstrucao import router as reconstrucao_router
from gateway.routers.agregacao import router as agregacao_router
from gateway.routers.ranking import router as ranking_router
from gateway.routers.sagas import router as sagas_router
from gateway.routers.compras import router as compras_router
from gateway.routers.metrics import router as metrics_router


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Gateway de banco de dados distribuido "
        "do e-commerce MultiStore."
    ),
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)


register_exception_handlers(app)

app.add_middleware(MetricsMiddleware)

app.include_router(health_router)
app.include_router(clientes_router)
app.include_router(produtos_router)
app.include_router(pedidos_router)
app.include_router(itens_pedido_router)
app.include_router(avaliacoes_router)
app.include_router(stats_router)
app.include_router(reconstrucao_router)
app.include_router(agregacao_router)
app.include_router(ranking_router)
app.include_router(compras_router)
app.include_router(sagas_router)
app.include_router(metrics_router)
