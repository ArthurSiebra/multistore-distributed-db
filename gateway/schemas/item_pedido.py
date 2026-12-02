from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


class ItemPedidoCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    id_item: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    id_pedido: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    id_produto: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    quantidade: int = Field(
        gt=0,
        le=2147483647,
        strict=True
    )

    preco_unitario: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )


class ItemPedidoUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    quantidade: int = Field(
        default=None,
        gt=0,
        le=2147483647,
        strict=True
    )

    preco_unitario: Decimal = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )

    @model_validator(mode="after")
    def validar_atualizacao(self):

        if not self.model_fields_set:
            raise ValueError(
                "Informe pelo menos um atributo para atualizar"
            )

        return self
