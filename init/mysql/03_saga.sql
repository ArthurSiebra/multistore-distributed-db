-- Controle persistente das reservas de estoque

CREATE TABLE IF NOT EXISTS saga_reserva_estoque (
    id_saga CHAR(36) NOT NULL,
    id_produto BIGINT NOT NULL,
    quantidade INT NOT NULL,

    estado VARCHAR(20) NOT NULL,

    reservado_em DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    compensado_em DATETIME(6),

    PRIMARY KEY (id_saga, id_produto),

    CONSTRAINT chk_saga_reserva_produto
        CHECK (id_produto > 0),

    CONSTRAINT chk_saga_reserva_quantidade
        CHECK (quantidade > 0),

    CONSTRAINT chk_saga_reserva_estado
        CHECK (
            estado IN ('RESERVADA', 'COMPENSADA')
        ),

    INDEX idx_saga_reserva_produto (id_produto),
    INDEX idx_saga_reserva_estado (estado)

) ENGINE=InnoDB;


-- Controle idempotente das escritas regionais

CREATE TABLE IF NOT EXISTS saga_operacao (
    id_saga CHAR(36) NOT NULL,
    operacao VARCHAR(50) NOT NULL,

    id_pedido BIGINT NOT NULL,
    fragmento VARCHAR(50) NOT NULL,

    estado VARCHAR(20) NOT NULL,
    dados JSON NOT NULL,

    criado_em DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6),

    atualizado_em DATETIME(6) NOT NULL
        DEFAULT CURRENT_TIMESTAMP(6)
        ON UPDATE CURRENT_TIMESTAMP(6),

    PRIMARY KEY (id_saga, operacao),

    CONSTRAINT chk_saga_operacao_pedido
        CHECK (id_pedido > 0),

    CONSTRAINT chk_saga_operacao_estado
        CHECK (
            estado IN ('EXECUTADA', 'COMPENSADA')
        ),

    INDEX idx_saga_operacao_pedido (id_pedido)

) ENGINE=InnoDB;
