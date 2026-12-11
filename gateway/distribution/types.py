from dataclasses import dataclass, field
from enum import StrEnum
from uuid import uuid4

from gateway.adapters.types import Filters, Record


class Operation(StrEnum):
    FIND = "find"
    INSERT = "insert"
    UPDATE = "update"
    DELETE = "delete"
    COUNT = "count"
    AGGREGATE = "aggregate"
    AGGREGATE_SALES = "aggregate_sales"
    AGGREGATE_REVIEWS = "aggregate_reviews"


class Reconstruction(StrEnum):
    NONE = "none"
    UNION = "union"
    JOIN = "join"


@dataclass
class FragmentRoute:
    entidade: str
    fragmento: str
    sgbd: str
    filtros: Filters | None = None
    dados: Record | None = None
    agrupamento: str | None = None
    consulta_id: str | None = None


@dataclass
class RoutingPlan:
    entidade: str
    operacao: Operation
    rotas: list[FragmentRoute] = field(default_factory=list)
    reconstrucao: Reconstruction = Reconstruction.NONE
    chave_reconstrucao: str | None = None
    atributos: list[str] | None = None
    filtros_globais: Filters | None = None
    consulta_id: str = field(
        default_factory=lambda: uuid4().hex
    )

    def __post_init__(self):
        for rota in self.rotas:
            rota.consulta_id = self.consulta_id

    @property
    def total_fragmentos(self):
        return len(self.rotas)

    @property
    def sgbds(self):
        return sorted({
            rota.sgbd for rota in self.rotas
        })
