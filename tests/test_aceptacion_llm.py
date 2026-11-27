"""Comprobaciones de entrega del Tema 2 (las 3 de la guía + coste + secretos).

Se pueden lanzar con `python -m unittest tests.test_aceptacion_llm` o con `pytest`.
"""
import csv
import re
import tempfile
import unittest
from pathlib import Path

from tenacity import wait_none

from dominio.excepciones import ErrorProveedor, PeticionInvalida
from dominio.mensaje import Conversacion, Mensaje
from dominio.modelos import ModeloLLM
from persistencia.registro_uso_llm import RegistroUsoLLM
from tests.ayudantes import RAIZ
from tests.dominio.test_modelo_llm import ClienteFalso, RespuestaFalsa, conversacion


def respuesta_ok(salida=40):
    return RespuestaFalsa(200, {"choices": [{"message": {"content": "ok"}}],
                                "usage": {"prompt_tokens": 15, "completion_tokens": salida}})


def modelo(cliente, **kw):
    return ModeloLLM("sk-secreta-1234", "https://api.test", cliente=cliente, espera=wait_none(), **kw)


class TestAceptacionLLM(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ruta_csv = Path(self._tmp.name) / "uso_llm.csv"

    def test_a_mensaje_vacio_lanza_excepcion_y_no_llama_a_la_red(self):
        cliente = ClienteFalso(respuesta_ok())
        for conv in (Conversacion(), conversacion(("usuario", "   "))):
            with self.assertRaises(PeticionInvalida):
                modelo(cliente).responder(conv, [])
        self.assertEqual(cliente.llamadas, [])

    def test_b_cada_pregunta_queda_registrada_en_el_csv(self):
        registro = RegistroUsoLLM(self.ruta_csv)
        for i in range(3):
            modelo(ClienteFalso(respuesta_ok()), registro_uso=registro).responder(
                conversacion(("usuario", f"pregunta {i}")), [])
        with open(self.ruta_csv, newline="", encoding="utf-8") as f:
            filas = list(csv.DictReader(f))
        self.assertEqual([f["pregunta"] for f in filas], ["pregunta 0", "pregunta 1", "pregunta 2"])
        self.assertTrue(all(f["tokens_salida"] == "40" and f["coste"] == "0.000320" for f in filas))

    def test_c_un_429_permanente_hace_exactamente_5_intentos(self):
        cliente = ClienteFalso(RespuestaFalsa(429, {}, "límite"))
        with self.assertRaises(ErrorProveedor) as cm:
            modelo(cliente).responder(conversacion(("usuario", "hola")), [])
        self.assertEqual(len(cliente.llamadas), 5)
        self.assertEqual(cm.exception.status_code, 429)

    def test_d_el_coste_total_coincide_con_la_formula(self):
        registro = RegistroUsoLLM(self.ruta_csv)
        for i in range(10):
            modelo(ClienteFalso(respuesta_ok(40 + i)), registro_uso=registro).responder(
                conversacion(("usuario", f"p{i}")), [])
        salida = sum(40 + i for i in range(10))
        self.assertAlmostEqual(registro.resumen()["coste"], salida * 0.008 / 1000, places=6)

    def test_e_la_clave_no_se_sube_al_repositorio(self):
        lineas = (RAIZ / ".gitignore").read_text(encoding="utf-8").splitlines()
        self.assertIn(".env", [l.strip() for l in lineas])
        ejemplo = (RAIZ / ".env.example").read_text(encoding="utf-8")
        self.assertIn("pon_aqui_tu_clave", ejemplo)
        patron = re.compile(r"g?sk[-_][A-Za-z0-9_\-]{20,}")  # claves tipo sk-... (OpenAI) y gsk_... (Groq)
        for ruta in RAIZ.rglob("*"):
            if ruta.is_file() and ruta.suffix in {".py", ".md", ".txt", ".csv", ".example", ".json"} \
                    and not {".git", ".venv", "__pycache__"} & set(ruta.parts):
                self.assertIsNone(patron.search(ruta.read_text(encoding="utf-8", errors="ignore")), ruta)


if __name__ == "__main__":
    unittest.main()
