from datetime import datetime
from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)

from gateway.schemas.cliente import Regiao


class PedidoCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    id_pedido: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    id_cliente: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    data_pedido: datetime

    valor_total: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )

    status: str = Field(
        min_length=1,
        max_length=30
    )

    regiao: Regiao


class PedidoUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    valor_total: Decimal = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )

    status: str = Field(
        default=None,
        min_length=1,
        max_length=30
    )

    @model_validator(mode="after")
    def validar_atualizacao(self):

        if not self.model_fields_set:
            raise ValueError(
                "Informe pelo menos um atributo para atualizar"
            )

        return self
