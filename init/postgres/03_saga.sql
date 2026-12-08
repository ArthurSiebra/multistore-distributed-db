BEGIN;

-- Controle central das sagas de compra

CREATE TABLE IF NOT EXISTS saga (
    id_saga UUID PRIMARY KEY,

    chave_idempotencia VARCHAR(128) NOT NULL UNIQUE,
    hash_requisicao VARCHAR(64) NOT NULL,

    id_cliente BIGINT NOT NULL CHECK (id_cliente > 0),
    id_pedido BIGINT UNIQUE CHECK (id_pedido > 0),

    regiao VARCHAR(20),

    valor_total NUMERIC(12,2)
        CHECK (valor_total >= 0),

    estado VARCHAR(30) NOT NULL DEFAULT 'INICIADA',

    solicitacao JSONB NOT NULL,
    plano JSONB,
    resultado JSONB,

    erro TEXT,

    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT chk_saga_estado CHECK (
        estado IN (
            'INICIADA',
            'EM_EXECUCAO',
            'CONCLUIDA',
            'COMPENSANDO',
            'COMPENSADA',
            'FALHA_COMPENSACAO',
            'REJEITADA',
            'RECUPERACAO_PENDENTE'
        )
    ),

    CONSTRAINT chk_saga_regiao CHECK (
        regiao IN (
            'Norte',
            'Nordeste',
            'Centro-Oeste',
            'Sudeste',
            'Sul'
        )
    )
);

-- Historico das etapas

CREATE TABLE IF NOT EXISTS saga_etapa (
    id_etapa BIGINT GENERATED ALWAYS AS IDENTITY
        PRIMARY KEY,

    id_saga UUID NOT NULL,

    operacao VARCHAR(50) NOT NULL,
    fragmento VARCHAR(50),
    sgbd VARCHAR(20) NOT NULL,
    estado VARCHAR(30) NOT NULL,

    dados JSONB,
    erro TEXT,

    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT fk_saga_etapa
        FOREIGN KEY (id_saga)
        REFERENCES saga(id_saga),

    CONSTRAINT chk_saga_etapa_estado CHECK (
        estado IN (
            'INICIADA',
            'CONCLUIDA',
            'FALHA',
            'COMPENSADA',
            'FALHA_COMPENSACAO',
            'INDETERMINADA'
        )
    )
);

-- Controle idempotente das escritas regionais

CREATE TABLE IF NOT EXISTS saga_operacao (
    id_saga UUID NOT NULL,
    operacao VARCHAR(50) NOT NULL,

    id_pedido BIGINT NOT NULL CHECK (id_pedido > 0),
    fragmento VARCHAR(50) NOT NULL,

    estado VARCHAR(20) NOT NULL,
    dados JSONB NOT NULL,

    criado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    atualizado_em TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    PRIMARY KEY (id_saga, operacao),

    CONSTRAINT chk_saga_operacao_estado CHECK (
        estado IN ('EXECUTADA', 'COMPENSADA')
    )
);

-- Indices para consultas e recuperacao

CREATE INDEX IF NOT EXISTS idx_saga_estado
    ON saga(estado);

CREATE INDEX IF NOT EXISTS idx_saga_cliente
    ON saga(id_cliente);

CREATE INDEX IF NOT EXISTS idx_saga_etapa_saga
    ON saga_etapa(id_saga, id_etapa);

CREATE INDEX IF NOT EXISTS idx_saga_operacao_pedido
    ON saga_operacao(id_pedido);

COMMIT;
