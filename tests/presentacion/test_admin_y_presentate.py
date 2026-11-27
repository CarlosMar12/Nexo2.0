"""Modo admin (ajustes del llm) y /presentate en el servidor web, con peticiones HTTP reales y un cliente falso."""
import json

import pytest
from tenacity import wait_none

from dominio.modelos import ModeloLLM
from presentacion.servidor_web import MAX_TOKENS_MAX, MAX_TOKENS_MIN, validar_ajustes
from servicios.comandos_llm import AVISO_SOLO_LLM, PROMPT_PRESENTACION
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse
from tests.presentacion.test_servidor_web import agente, eventos_de, json_de, servidor


def fabrica_y_cliente(*pasos, **ajustes_modelo):
    cliente = ClienteStream(*pasos)

    def fabrica(al_fragmento, al_reintentar):
        return ModeloLLM("gsk_secreta-1234", "https://api.test", "gpt-test", cliente=cliente, espera=wait_none(),
                         al_fragmento=al_fragmento, al_reintentar=al_reintentar, **ajustes_modelo)
    return fabrica, cliente


# ---------- validar_ajustes ----------
def test_validar_ajustes_normaliza():
    assert validar_ajustes({"temperatura": 1, "max_tokens": 512, "reasoning_effort": "low"}) == \
        {"temperatura": 1.0, "max_tokens": 512, "reasoning_effort": "low"}
    assert validar_ajustes({"reasoning_effort": ""}) == {"reasoning_effort": None}
    assert validar_ajustes({"reasoning_effort": None}) == {"reasoning_effort": None}
    assert validar_ajustes({"temperatura": 0.123})["temperatura"] == 0.12


@pytest.mark.parametrize("datos", [
    {}, {"otra": 1}, {"temperatura": 1.01}, {"temperatura": -0.1}, {"temperatura": "0.5"}, {"temperatura": True},
    {"max_tokens": MAX_TOKENS_MIN - 1}, {"max_tokens": MAX_TOKENS_MAX + 1}, {"max_tokens": 100.5}, {"max_tokens": "200"},
    {"max_tokens": True}, {"reasoning_effort": "extremo"}, {"reasoning_effort": 3},
    {"temperatura": 0.5, "otra": 1},
])
def test_validar_ajustes_rechaza(datos):
    with pytest.raises(ValueError):
        validar_ajustes(datos)


# ---------- /api/ajustes ----------
def test_estado_trae_los_ajustes_iniciales_del_modelo():
    fabrica, _ = fabrica_y_cliente(RespuestaStream(lineas=sse("x")), max_tokens=700, reasoning_effort="low")
    with servidor(agente(), fabrica) as app:
        _, estado = json_de(app, "GET", "/api/estado")
    assert estado["ajustes"] == {"temperatura": 0.7, "max_tokens": 700, "reasoning_effort": "low"}


def test_sin_llm_no_hay_ajustes_y_pedirlos_da_400():
    with servidor(agente(), None) as app:
        assert json_de(app, "GET", "/api/estado")[1]["ajustes"] is None
        estado, datos = json_de(app, "POST", "/api/ajustes", {"temperatura": 0.5})
    assert estado == 400 and "llm" in datos["error"]


def test_los_ajustes_llegan_a_la_peticion_real_del_llm():
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("Hola")))
    with servidor(agente(), fabrica) as app:
        assert json_de(app, "POST", "/api/modelo", {"nombre": "llm"})[1]["ok"]
        estado, datos = json_de(app, "POST", "/api/ajustes",
                                {"temperatura": 0.2, "max_tokens": 2048, "reasoning_effort": "high"})
        assert estado == 200 and datos["ajustes"] == {"temperatura": 0.2, "max_tokens": 2048, "reasoning_effort": "high"}
        eventos_de(app, "hola")
    envio = cliente.llamadas[0]["json"]
    assert envio["temperature"] == 0.2 and envio["max_tokens"] == 2048 and envio["reasoning_effort"] == "high"


def test_los_ajustes_sobreviven_al_cambio_de_modelo_y_se_pueden_quitar():
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("Hola")))
    with servidor(agente(), fabrica) as app:
        json_de(app, "POST", "/api/ajustes", {"temperatura": 0.9, "max_tokens": 300, "reasoning_effort": "medium"})
        json_de(app, "POST", "/api/modelo", {"nombre": "eco"})
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})   # modelo nuevo: debe heredar lo guardado
        modelo = app.agente.modelo
        assert (modelo.temperature, modelo.max_tokens, modelo.reasoning_effort) == (0.9, 300, "medium")
        json_de(app, "POST", "/api/ajustes", {"reasoning_effort": ""})
        eventos_de(app, "hola")
    assert "reasoning_effort" not in cliente.llamadas[0]["json"]


@pytest.mark.parametrize("cuerpo", [{"temperatura": 5}, {"max_tokens": 99999}, {"reasoning_effort": "x"}, {}, {"hack": 1}])
def test_ajustes_invalidos_dan_400_y_no_cambian_nada(cuerpo):
    fabrica, _ = fabrica_y_cliente(RespuestaStream(lineas=sse("x")))
    with servidor(agente(), fabrica) as app:
        antes = json_de(app, "GET", "/api/estado")[1]["ajustes"]
        estado, datos = json_de(app, "POST", "/api/ajustes", cuerpo)
        assert estado == 400 and "error" in datos
        assert json_de(app, "GET", "/api/estado")[1]["ajustes"] == antes


def test_ajustes_exige_json_y_origen_igual_que_el_resto():
    fabrica, _ = fabrica_y_cliente(RespuestaStream(lineas=sse("x")))
    with servidor(agente(), fabrica) as app:
        assert json_de(app, "POST", "/api/ajustes", {"temperatura": 0.5}, {"Content-Type": "text/plain"})[0] == 415
        assert json_de(app, "POST", "/api/ajustes", {"temperatura": 0.5},
                       {"Content-Type": "application/json", "Origin": "http://otra.web"})[0] == 403


# ---------- /presentate ----------
def test_presentate_con_llm_envia_el_prompt_de_tolkien_pero_la_conversacion_empieza_con_el_prompt():
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("Oíd, ", "viajeros.")))
    with servidor(agente(), fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        eventos = eventos_de(app, "/presentate")
    texto = "".join(e["texto"] for e in eventos if e["tipo"] == "trozo")
    assert texto == "Oíd, viajeros." and eventos[-1]["tipo"] == "fin"
    mensajes = cliente.llamadas[0]["json"]["messages"]
    assert mensajes == [{"role": "user", "content": PROMPT_PRESENTACION}]


def test_presentate_acepta_tilde_y_mayusculas():
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("ok")))
    with servidor(agente(), fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        eventos_de(app, "/PRESÉNTATE")
    assert cliente.llamadas[0]["json"]["messages"][0]["content"] == PROMPT_PRESENTACION


@pytest.mark.parametrize("modelo", ["reglas", "eco"])
def test_presentate_sin_llm_avisa_y_no_toca_la_conversacion(modelo):
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("x")))
    with servidor(agente(), fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": modelo})
        eventos = eventos_de(app, "/presentate")
        assert eventos == [{"tipo": "aviso", "texto": AVISO_SOLO_LLM}, {"tipo": "fin"}]
        assert len(app.agente.conversacion) == 0 and cliente.llamadas == []


def test_un_mensaje_normal_no_se_toca_con_el_llm():
    fabrica, cliente = fabrica_y_cliente(RespuestaStream(lineas=sse("ok")))
    with servidor(agente(), fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        eventos_de(app, "hola, presentate tú")
    assert cliente.llamadas[0]["json"]["messages"][0]["content"] == "hola, presentate tú"
