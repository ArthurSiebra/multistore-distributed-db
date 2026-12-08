from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator
)


MAX_BIGINT = 9223372036854775807
MAX_INTEGER = 2147483647
MAX_ITENS_COMPRA = 100


class CompraItemCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    id_produto: int = Field(
        gt=0,
        le=MAX_BIGINT,
        strict=True
    )

    quantidade: int = Field(
        gt=0,
        le=MAX_INTEGER,
        strict=True
    )


class CompraCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid"
    )

    id_cliente: int = Field(
        gt=0,
        le=MAX_BIGINT,
        strict=True
    )

    itens: list[CompraItemCreate] = Field(
        min_length=1,
        max_length=MAX_ITENS_COMPRA
    )

    @model_validator(mode="after")
    def consolidar_itens(self):

        produtos = {}

        for item in self.itens:

            quantidade = (
                produtos.get(item.id_produto, 0)
                + item.quantidade
            )

            if quantidade > MAX_INTEGER:
                raise ValueError(
                    "Quantidade total do produto "
                    "excede o limite permitido."
                )

            produtos[item.id_produto] = quantidade

        self.itens = [
            CompraItemCreate(
                id_produto=id_produto,
                quantidade=quantidade
            )
            for id_produto, quantidade
            in sorted(produtos.items())
        ]

        return self
