import pytest
from tenacity import wait_none

from dominio.excepciones import ErrorAgente, ErrorConfiguracion, ErrorProveedor, PeticionInvalida
from dominio.mensaje import Conversacion, Mensaje
from dominio.modelos import Modelo, ModeloLLM, Respuesta


class RespuestaFalsa:
    def __init__(self, status=200, datos=None, texto=""):
        self.status_code, self._datos, self.text = status, datos, texto

    def json(self):
        if isinstance(self._datos, Exception):
            raise self._datos
        return self._datos


class ClienteFalso:
    def __init__(self, respuesta):
        self.respuesta, self.llamadas = respuesta, []

    def post(self, url, json=None, headers=None, timeout=None):
        self.llamadas.append({"url": url, "json": json, "headers": headers})
        return self.respuesta


def ok(texto="Hola, soy el LLM"):
    return RespuestaFalsa(200, {"choices": [{"message": {"content": texto}}]})


def conversacion(*pares):
    c = Conversacion(limite_tokens=5000)
    for rol, texto in pares:
        c.agregar(Mensaje(rol, texto))
    return c


def modelo(respuesta, **kw):
    cliente = ClienteFalso(respuesta)
    kw.setdefault("espera", wait_none())  # las pruebas no deben esperar de verdad
    return ModeloLLM("sk-secreta-1234", "https://api.test/v1/chat", "gpt-test", cliente=cliente, **kw), cliente


def test_es_un_modelo_y_devuelve_respuesta_de_texto():
    m, _ = modelo(ok())
    r = m.responder(conversacion(("usuario", "hola")), [])
    assert isinstance(m, Modelo) and m.nombre == "llm"
    assert isinstance(r, Respuesta) and r.texto == "Hola, soy el LLM" and not r.es_llamada_herramienta()


def test_payload_y_cabecera():
    m, c = modelo(ok(), max_tokens=99, temperature=0.2)
    m.responder(conversacion(("usuario", "hola")), [])
    envio = c.llamadas[0]
    assert envio["url"] == "https://api.test/v1/chat"
    assert envio["headers"]["Authorization"] == "Bearer sk-secreta-1234"
    assert envio["json"] == {"model": "gpt-test", "messages": [{"role": "user", "content": "hola"}],
                             "max_tokens": 99, "temperature": 0.2}
    assert "stream" not in envio["json"]


def test_traduce_roles_de_nexo_a_la_api():
    m, c = modelo(ok())
    m.responder(conversacion(("usuario", "a"), ("asistente", "b"), ("herramienta", "3 + 4 = 7"),
                             ("usuario", "c")), [])
    roles = [x["role"] for x in c.llamadas[0]["json"]["messages"]]
    assert roles == ["user", "assistant", "user", "user"]
    assert c.llamadas[0]["json"]["messages"][2]["content"].endswith("3 + 4 = 7")


def test_peticion_invalida_no_llega_a_la_red():
    m, c = modelo(ok())
    with pytest.raises(PeticionInvalida):
        m.responder(Conversacion(), [])
    m2, c2 = modelo(ok(), max_tokens=0)
    with pytest.raises(PeticionInvalida):
        m2.responder(conversacion(("usuario", "hola")), [])
    assert c.llamadas == [] and c2.llamadas == []


def test_codigos_de_error_de_la_api():
    for codigo in (400, 401, 429, 500):
        m, _ = modelo(RespuestaFalsa(codigo, {}, "fallo"))
        with pytest.raises(ErrorProveedor) as info:
            m.responder(conversacion(("usuario", "hola")), [])
        assert info.value.status_code == codigo
        assert "sk-secreta" not in str(info.value)


def test_respuesta_con_formato_inesperado():
    for datos in ({}, {"choices": []}, ValueError("no es json")):
        m, _ = modelo(RespuestaFalsa(200, datos))
        with pytest.raises(ErrorProveedor):
            m.responder(conversacion(("usuario", "hola")), [])


def test_sin_api_key():
    for clave in ("", "   ", None):
        with pytest.raises(ErrorConfiguracion):
            ModeloLLM(clave, "https://api.test")


def test_errores_son_error_agente():
    assert issubclass(ErrorProveedor, ErrorAgente)


# ---------- Groq / modelos de razonamiento ----------

def con_motivo(texto, motivo, usage=None):
    cuerpo = {"choices": [{"message": {"content": texto}, "finish_reason": motivo}]}
    if usage:
        cuerpo["usage"] = usage
    return RespuestaFalsa(200, cuerpo)


def test_por_defecto_no_se_envian_ajustes_de_razonamiento():
    m, c = modelo(ok())
    m.responder(conversacion(("usuario", "hola")), [])
    assert "reasoning_effort" not in c.llamadas[0]["json"] and "include_reasoning" not in c.llamadas[0]["json"]
    assert "max_tokens" in c.llamadas[0]["json"]


def test_reasoning_effort_se_envia_y_se_pide_no_recibir_el_pensamiento():
    m, c = modelo(ok(), reasoning_effort="low", campo_limite="max_completion_tokens", max_tokens=700)
    m.responder(conversacion(("usuario", "hola")), [])
    envio = c.llamadas[0]["json"]
    assert envio["reasoning_effort"] == "low" and envio["include_reasoning"] is False
    assert envio["max_completion_tokens"] == 700 and "max_tokens" not in envio


def test_parametros_de_razonamiento_invalidos():
    with pytest.raises(ErrorConfiguracion):
        modelo(ok(), reasoning_effort="extremo")
    with pytest.raises(ErrorConfiguracion):
        modelo(ok(), campo_limite="otro")


def test_respuesta_vacia_por_limite_explica_el_remedio_y_no_se_reintenta():
    m, c = modelo(con_motivo("", "length"), max_tokens=50)
    with pytest.raises(ErrorProveedor) as info:
        m.responder(conversacion(("usuario", "hola")), [])
    assert "LLM_MAX_TOKENS" in str(info.value) and "50" in str(info.value)
    assert len(c.llamadas) == 1 and m.ultimo_uso is None


def test_respuesta_cortada_pero_con_texto_se_entrega():
    m, _ = modelo(con_motivo("Respuesta a medias", "length"))
    assert m.responder(conversacion(("usuario", "hola")), []).texto == "Respuesta a medias"


def test_respuesta_vacia_con_stop_no_es_error_de_limite():
    m, _ = modelo(con_motivo("", "stop"))
    assert m.responder(conversacion(("usuario", "hola")), []).texto == ""


def test_uso_en_x_groq_se_reconoce():
    datos = {"choices": [{"message": {"content": "hola"}}], "x_groq": {"usage": {"prompt_tokens": 7, "completion_tokens": 9}}}
    m, _ = modelo(RespuestaFalsa(200, datos))
    m.responder(conversacion(("usuario", "hola")), [])
    assert (m.ultimo_uso.tokens_entrada, m.ultimo_uso.tokens_salida, m.ultimo_uso.estimado) == (7, 9, False)
