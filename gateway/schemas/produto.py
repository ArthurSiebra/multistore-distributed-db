from decimal import Decimal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


class ProdutoCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    id_produto: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    nome: str = Field(
        min_length=1,
        max_length=150
    )

    categoria: str = Field(
        min_length=1,
        max_length=100
    )

    preco: Decimal = Field(
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )

    descricao: str | None = None

    estoque: int = Field(
        default=0,
        ge=0,
        le=2147483647,
        strict=True
    )


class ProdutoUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    nome: str = Field(
        default=None,
        min_length=1,
        max_length=150
    )

    categoria: str = Field(
        default=None,
        min_length=1,
        max_length=100
    )

    preco: Decimal = Field(
        default=None,
        ge=0,
        max_digits=12,
        decimal_places=2,
        allow_inf_nan=False
    )

    descricao: str | None = None

    estoque: int = Field(
        default=None,
        ge=0,
        le=2147483647,
        strict=True
    )

    @model_validator(mode="after")
    def validar_atualizacao(self):

        if not self.model_fields_set:
            raise ValueError(
                "Informe pelo menos um atributo para atualizar"
            )

        return self
