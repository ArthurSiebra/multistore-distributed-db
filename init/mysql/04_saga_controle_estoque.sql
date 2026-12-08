USE multistore;

CREATE TABLE IF NOT EXISTS saga_controle_estoque (
    id_saga CHAR(36) PRIMARY KEY,
    hash_itens CHAR(64),
    estado VARCHAR(20) NOT NULL,

    criado_em DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    atualizado_em DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    CONSTRAINT chk_saga_controle_estoque_estado
        CHECK (
            estado IN (
                'INICIADA',
                'RESERVADA',
                'COMPENSADA'
            )
        )
) ENGINE=InnoDB;
