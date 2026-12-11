from datetime import datetime

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


class AvaliacaoCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    id_avaliacao: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    id_cliente: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    id_produto: int = Field(
        gt=0,
        le=9223372036854775807,
        strict=True
    )

    nota: int = Field(
        ge=1,
        le=5,
        strict=True
    )

    comentario: str = Field(default="")

    data_avaliacao: datetime


class AvaliacaoUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    nota: int = Field(
        default=None,
        ge=1,
        le=5,
        strict=True
    )

    comentario: str = Field(default=None)

    @model_validator(mode="after")
    def validar_atualizacao(self):

        if not self.model_fields_set:
            raise ValueError(
                "Informe pelo menos um atributo para atualizar"
            )

        return self
