from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


Regiao = Literal[
    "Norte",
    "Nordeste",
    "Centro-Oeste",
    "Sudeste",
    "Sul"
]


ESTADOS_POR_REGIAO = {
    "Norte": {"AC", "AP", "AM", "PA", "RO", "RR", "TO"},
    "Nordeste": {"AL", "BA", "CE", "MA", "PB", "PE", "PI", "RN", "SE"},
    "Centro-Oeste": {"DF", "GO", "MT", "MS"},
    "Sudeste": {"ES", "MG", "RJ", "SP"},
    "Sul": {"PR", "RS", "SC"}
}


class ClienteCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    id_cliente: int = Field(gt=0, le=9223372036854775807, strict=True)
    nome: str = Field(min_length=1, max_length=150)
    email: str = Field(min_length=3, max_length=255)
    telefone: str | None = Field(default=None, max_length=20)
    cidade: str = Field(min_length=1, max_length=100)
    estado: str = Field(pattern=r"^[A-Z]{2}$")
    regiao: Regiao

    @field_validator("email")
    @classmethod
    def validar_email(cls, valor):
        partes = valor.split("@")

        if (
            len(partes) != 2
            or not partes[0]
            or "." not in partes[1]
            or any(c.isspace() for c in valor)
        ):
            raise ValueError("Email invalido")

        return valor


    @model_validator(mode="after")
    def validar_regiao(self):
        if self.estado not in ESTADOS_POR_REGIAO[self.regiao]:
            raise ValueError("Estado incompativel com a regiao")
        return self


class ClienteUpdate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True
    )

    nome: str = Field(default=None, min_length=1, max_length=150)
    email: str = Field(default=None, min_length=3, max_length=255)
    telefone: str | None = Field(default=None, max_length=20)
    cidade: str = Field(default=None, min_length=1, max_length=100)
    estado: str = Field(default=None, pattern=r"^[A-Z]{2}$")

    @field_validator("email")
    @classmethod
    def validar_email(cls, valor):
        return ClienteCreate.validar_email(valor)


    @model_validator(mode="after")
    def validar_atualizacao(self):
        if not self.model_fields_set:
            raise ValueError(
                "Informe pelo menos um atributo para atualizar"
            )

        if (
            "estado" in self.model_fields_set
            and not any(
                self.estado in estados
                for estados in ESTADOS_POR_REGIAO.values()
            )
        ):
            raise ValueError("Estado invalido")

        return self
