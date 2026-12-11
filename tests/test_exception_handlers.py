import unittest

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel

from gateway.adapters.types import ErrorCode
from gateway.core.exceptions import register_exception_handlers
from gateway.services.crud import CRUDGlobalError


class Corpo(BaseModel):
    valor: int


def criar_app():

    app = FastAPI()
    register_exception_handlers(app)

    @app.get("/crud/{codigo}")
    def erro_crud(codigo: str):
        raise CRUDGlobalError(
            ErrorCode(codigo),
            "Mensagem original do adapter"
        )

    @app.get("/http")
    def erro_http():
        raise HTTPException(status_code=418, detail="Sou um bule")

    @app.get("/generico")
    def erro_generico():
        raise ValueError("detalhe interno")

    @app.post("/validacao")
    def validacao(corpo: Corpo):
        return corpo

    return app


class TestExceptionHandlers(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(
            criar_app(),
            raise_server_exceptions=False
        )

    def consultar_crud(self, codigo):
        return self.client.get(f"/crud/{codigo.value}")

    def test_validation_error_retorna_422(self):
        resposta = self.consultar_crud(ErrorCode.VALIDATION_ERROR)

        self.assertEqual(resposta.status_code, 422)
        corpo = resposta.json()
        self.assertFalse(corpo["success"])
        self.assertEqual(corpo["message"], "Mensagem original do adapter")
        self.assertEqual(corpo["details"]["code"], "VALIDATION_ERROR")

    def test_duplicate_key_retorna_409(self):
        resposta = self.consultar_crud(ErrorCode.DUPLICATE_KEY)

        self.assertEqual(resposta.status_code, 409)
        self.assertEqual(
            resposta.json()["details"]["code"], "DUPLICATE_KEY"
        )

    def test_record_not_found_retorna_404(self):
        resposta = self.consultar_crud(ErrorCode.RECORD_NOT_FOUND)

        self.assertEqual(resposta.status_code, 404)

    def test_connection_error_retorna_503_sem_vazar_mensagem(self):
        resposta = self.consultar_crud(ErrorCode.CONNECTION_ERROR)

        self.assertEqual(resposta.status_code, 503)
        self.assertEqual(
            resposta.json()["message"],
            "Banco de dados indisponivel"
        )

    def test_database_error_retorna_500_generico(self):
        resposta = self.consultar_crud(ErrorCode.DATABASE_ERROR)

        self.assertEqual(resposta.status_code, 500)
        self.assertEqual(
            resposta.json()["message"],
            "Falha interna no CRUD global"
        )

    def test_partial_failure_retorna_500(self):
        resposta = self.consultar_crud(ErrorCode.PARTIAL_FAILURE)

        self.assertEqual(resposta.status_code, 500)
        self.assertEqual(
            resposta.json()["details"]["code"], "PARTIAL_FAILURE"
        )

    def test_fragment_not_found_retorna_500(self):
        resposta = self.consultar_crud(ErrorCode.FRAGMENT_NOT_FOUND)

        self.assertEqual(resposta.status_code, 500)

    def test_http_exception_preserva_status(self):
        resposta = self.client.get("/http")

        self.assertEqual(resposta.status_code, 418)
        self.assertEqual(resposta.json()["message"], "Sou um bule")
        self.assertFalse(resposta.json()["success"])

    def test_rota_inexistente_retorna_envelope_404(self):
        resposta = self.client.get("/nao-existe")

        self.assertEqual(resposta.status_code, 404)
        self.assertFalse(resposta.json()["success"])

    def test_erro_generico_retorna_500_sem_detalhe(self):
        resposta = self.client.get("/generico")

        self.assertEqual(resposta.status_code, 500)
        self.assertEqual(
            resposta.json()["message"],
            "Erro interno do servidor"
        )
        self.assertNotIn("detalhe interno", resposta.text)

    def test_corpo_invalido_retorna_422_com_campos(self):
        resposta = self.client.post(
            "/validacao",
            json={"valor": "abc"}
        )

        self.assertEqual(resposta.status_code, 422)
        corpo = resposta.json()
        self.assertEqual(
            corpo["message"],
            "Dados invalidos na requisicao"
        )
        self.assertEqual(corpo["details"][0]["field"], "body.valor")


if __name__ == "__main__":
    unittest.main()
