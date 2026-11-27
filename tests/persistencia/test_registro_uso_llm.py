import csv

import pytest
from tenacity import wait_none

from dominio.excepciones import ErrorPersistencia
from dominio.modelos import ModeloLLM
from dominio.uso import Tarifa, UsoLLM
from persistencia.registro_uso_llm import RegistroUsoLLM
from tests.dominio.test_modelo_llm import ClienteFalso, RespuestaFalsa, conversacion


def filas(ruta):
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_crea_el_archivo_con_cabecera_y_una_fila(tmp_path):
    ruta = tmp_path / "datos" / "uso_llm.csv"
    coste = RegistroUsoLLM(ruta).registrar("gpt-4o", "¿hola, qué tal?", UsoLLM(10, 250))
    fila = filas(ruta)[0]
    assert coste == 0.002 and fila["coste"] == "0.002000"
    assert fila["modelo"] == "gpt-4o" and fila["pregunta"] == "¿hola, qué tal?"
    assert fila["tokens_entrada"] == "10" and fila["tokens_salida"] == "250" and fila["estimado"] == "False"
    assert list(fila) == RegistroUsoLLM.COLUMNAS


def test_la_cabecera_se_escribe_una_sola_vez(tmp_path):
    reg = RegistroUsoLLM(tmp_path / "u.csv")
    for _ in range(3):
        reg.registrar("m", "p", UsoLLM(1, 1))
    assert len((tmp_path / "u.csv").read_text(encoding="utf-8").splitlines()) == 4


def test_pregunta_con_saltos_de_linea_y_comas_se_conserva(tmp_path):
    reg = RegistroUsoLLM(tmp_path / "u.csv")
    reg.registrar("m", 'línea 1\nlínea 2, con "comillas"', UsoLLM(1, 1))
    assert filas(tmp_path / "u.csv")[0]["pregunta"] == 'línea 1\nlínea 2, con "comillas"'


def test_preguntas_que_parecen_formulas_se_neutralizan(tmp_path):
    reg = RegistroUsoLLM(tmp_path / "u.csv")
    reg.registrar("m", "=HYPERLINK(\"http://x\")", UsoLLM(1, 1))
    assert filas(tmp_path / "u.csv")[0]["pregunta"].startswith("'=")


def test_tarifa_personalizada(tmp_path):
    reg = RegistroUsoLLM(tmp_path / "u.csv", Tarifa(precio_entrada_1k=0.002, precio_salida_1k=0.01))
    assert reg.registrar("m", "p", UsoLLM(2000, 500)) == 0.009


def test_resumen_suma_todo_y_sin_archivo_es_cero(tmp_path):
    reg = RegistroUsoLLM(tmp_path / "u.csv")
    assert reg.resumen() == {"peticiones": 0, "tokens_entrada": 0, "tokens_salida": 0, "coste": 0.0}
    reg.registrar("m", "a", UsoLLM(10, 100))
    reg.registrar("m", "b", UsoLLM(20, 300))
    assert reg.resumen() == {"peticiones": 2, "tokens_entrada": 30, "tokens_salida": 400, "coste": 0.0032}


def test_error_de_escritura_es_error_de_persistencia(tmp_path):
    bloqueo = tmp_path / "archivo"
    bloqueo.write_text("x")
    with pytest.raises(ErrorPersistencia):
        RegistroUsoLLM(bloqueo / "dentro" / "u.csv").registrar("m", "p", UsoLLM(1, 1))


def test_de_extremo_a_extremo_el_coste_total_sigue_la_formula(tmp_path):
    """10 preguntas al ModeloLLM: coste total del CSV == tokens_salida × 0,008 / 1000."""
    reg = RegistroUsoLLM(tmp_path / "uso_llm.csv")
    for i in range(10):
        resp = RespuestaFalsa(200, {"choices": [{"message": {"content": "ok"}}],
                                    "usage": {"prompt_tokens": 15, "completion_tokens": 40 + i}})
        ModeloLLM("sk-secreta-1234", "https://api.test", cliente=ClienteFalso(resp),
                  espera=wait_none(), registro_uso=reg).responder(conversacion(("usuario", f"pregunta {i}")), [])
    resumen = reg.resumen()
    salida = sum(40 + i for i in range(10))
    assert resumen["peticiones"] == 10 and resumen["tokens_salida"] == salida
    assert resumen["coste"] == round(salida * 0.008 / 1000, 6)
