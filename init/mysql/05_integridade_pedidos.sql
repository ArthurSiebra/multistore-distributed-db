USE multistore;

ALTER TABLE PED_SE
    ADD CONSTRAINT fk_ped_se_cliente
    FOREIGN KEY (id_cliente)
    REFERENCES CLI_SE(id_cliente)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT;

ALTER TABLE PED_S
    ADD CONSTRAINT fk_ped_s_cliente
    FOREIGN KEY (id_cliente)
    REFERENCES CLI_S(id_cliente)
    ON DELETE RESTRICT
    ON UPDATE RESTRICT;
