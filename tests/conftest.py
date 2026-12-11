import pytest


MODULOS_INTEGRACAO = {
    "test_postgresql_adapter",
}


def _eh_integracao(item):
    modulo = item.module.__name__.rsplit(".", 1)[-1]

    return (
        modulo.endswith("_http")
        or modulo.startswith("test_e2e")
        or modulo in MODULOS_INTEGRACAO
    )


def pytest_collection_modifyitems(config, items):
    for item in items:
        if _eh_integracao(item):
            item.add_marker(pytest.mark.integration)
        else:
            item.add_marker(pytest.mark.unit)
