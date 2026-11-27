import json

import pytest
from tenacity import wait_none

from dominio.excepciones import ErrorProveedor
from dominio.modelos import ModeloLLM
from tests.dominio.test_modelo_llm import ClienteFalso, conversacion, ok

PREGUNTA = conversacion(("usuario", "hola"))


def trozo(texto=None, rol=None, choices=True):
    delta = {}
    if rol:
        delta["role"] = rol
    if texto is not None:
        delta["content"] = texto
    cuerpo = {"choices": [{"delta": delta}]} if choices else {"choices": [], "usage": {"prompt_tokens": 12, "completion_tokens": 3}}
    return "data: " + json.dumps(cuerpo, ensure_ascii=False)


def sse(*fragmentos):
    """Una respuesta SSE típica: trozo de rol, contenido, cierre, trozo de uso y [DONE]."""
    return ([trozo(rol="assistant", texto=""), ""] + [trozo(f) + "\n" for f in fragmentos]
            + [trozo(), trozo(choices=False), "data: [DONE]"])


class RespuestaStream:
    def __init__(self, status=200, lineas=(), error_al_final=None, texto=""):
        self.status_code, self.lineas, self.error, self.text = status, list(lineas), error_al_final, texto
        self.cerrada = False

    def read(self):
        pass

    def iter_lines(self):
        yield from self.lineas
        if self.error:
            raise self.error


class Contexto:
    def __init__(self, resp):
        self.resp = resp

    def __enter__(self):
        return self.resp

    def __exit__(self, *args):
        self.resp.cerrada = True
        return False


class ClienteStream:
    def __init__(self, *pasos):
        self.pasos, self.llamadas = list(pasos), []

    def stream(self, metodo, url, json=None, headers=None, timeout=None):
        self.llamadas.append({"metodo": metodo, "url": url, "json": json, "headers": headers})
        paso = self.pasos[min(len(self.llamadas) - 1, len(self.pasos) - 1)]
        if isinstance(paso, Exception):
            raise paso
        return Contexto(paso)


def modelo(*pasos, **kw):
    cliente, trozos = ClienteStream(*pasos), []
    m = ModeloLLM("sk-secreta-1234", "https://api.test", cliente=cliente, espera=wait_none(),
                  al_fragmento=trozos.append, **kw)
    return m, cliente, trozos


def test_entrega_cada_fragmento_en_orden_y_devuelve_el_texto_completo():
    resp = RespuestaStream(lineas=sse("Hola", ", ", "mundo"))
    m, c, trozos = modelo(resp)
    r = m.responder(PREGUNTA, [])
    assert trozos == ["Hola", ", ", "mundo"] and r.texto == "Hola, mundo"
    assert resp.cerrada


def test_peticion_en_modo_stream():
    m, c, _ = modelo(RespuestaStream(lineas=sse("x")))
    m.responder(PREGUNTA, [])
    envio = c.llamadas[0]
    assert envio["metodo"] == "POST" and envio["json"]["stream"] is True
    assert envio["headers"]["Authorization"] == "Bearer sk-secreta-1234"


def test_ignora_comentarios_lineas_vacias_y_trozos_sin_texto():
    lineas = [": keep-alive", "", "event: algo", trozo(rol="assistant"), trozo(choices=False),
              trozo("A"), "   ", trozo("B"), "data: [DONE]", trozo("NO DEBE SALIR")]
    m, _, trozos = modelo(RespuestaStream(lineas=lineas))
    assert m.responder(PREGUNTA, []).texto == "AB" and trozos == ["A", "B"]


def test_acepta_lineas_en_bytes_tildes_y_emojis():
    lineas = [trozo("¿Qué tal? 😀").encode("utf-8"), b"data: [DONE]"]
    m, _, trozos = modelo(RespuestaStream(lineas=lineas))
    assert m.responder(PREGUNTA, []).texto == "¿Qué tal? 😀"


def test_sin_al_fragmento_no_hace_streaming():
    cliente = ClienteFalso(ok("respuesta normal"))
    m = ModeloLLM("sk-secreta-1234", "https://api.test", cliente=cliente, espera=wait_none())
    assert m.responder(PREGUNTA, []).texto == "respuesta normal"
    assert "stream" not in cliente.llamadas[0]["json"]


def test_429_al_abrir_se_reintenta_sin_entregar_nada_del_intento_fallido():
    m, c, trozos = modelo(RespuestaStream(status=429, texto="límite"), RespuestaStream(lineas=sse("bien")))
    assert m.responder(PREGUNTA, []).texto == "bien"
    assert len(c.llamadas) == 2 and trozos == ["bien"]


def test_401_no_se_reintenta():
    m, c, trozos = modelo(RespuestaStream(status=401, texto="clave mala"))
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert len(c.llamadas) == 1 and info.value.status_code == 401 and trozos == []


def test_corte_antes_de_recibir_texto_se_reintenta():
    m, c, trozos = modelo(ConnectionError("caída"), RespuestaStream(lineas=sse("ya")))
    assert m.responder(PREGUNTA, []).texto == "ya"
    assert len(c.llamadas) == 2 and trozos == ["ya"]


def test_corte_a_mitad_no_se_reintenta_para_no_duplicar_texto():
    corte = RespuestaStream(lineas=[trozo("Hola"), trozo(" mun")], error_al_final=TimeoutError("lento"))
    m, c, trozos = modelo(corte, RespuestaStream(lineas=sse("OTRA")))
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert len(c.llamadas) == 1 and trozos == ["Hola", " mun"] and not info.value.reintentable


def test_fragmento_ilegible_o_error_en_el_stream():
    for linea in ("data: {esto no es json", 'data: {"error": {"message": "sobrecarga"}}'):
        m, c, _ = modelo(RespuestaStream(lineas=[linea]))
        with pytest.raises(ErrorProveedor) as info:
            m.responder(PREGUNTA, [])
        assert len(c.llamadas) == 1 and not info.value.reintentable


def test_429_permanente_agota_los_intentos():
    m, c, _ = modelo(RespuestaStream(status=429))
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert len(c.llamadas) == 5 and info.value.status_code == 429


def test_reintentable_forzado():
    assert not ErrorProveedor("x", 500, reintentable=False).reintentable
    assert ErrorProveedor("x", 400, reintentable=True).reintentable


# ---------- Groq / modelos de razonamiento ----------

def trozo_razonamiento(texto):
    return "data: " + json.dumps({"choices": [{"delta": {"reasoning": texto}}]})


def trozo_fin(motivo, **extra):
    return "data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": motivo}], **extra})


def test_el_pensamiento_no_se_entrega_solo_la_respuesta():
    lineas = [trozo_razonamiento("Pienso..."), trozo_razonamiento("más"), trozo("Hola"), trozo_fin("stop"), "data: [DONE]"]
    m, _, trozos = modelo(RespuestaStream(lineas=lineas))
    assert m.responder(PREGUNTA, []).texto == "Hola" and trozos == ["Hola"]


def test_streaming_envia_ajustes_de_razonamiento():
    m, c, _ = modelo(RespuestaStream(lineas=sse("ok")), reasoning_effort="high", campo_limite="max_completion_tokens")
    m.responder(PREGUNTA, [])
    envio = c.llamadas[0]["json"]
    assert envio["reasoning_effort"] == "high" and envio["include_reasoning"] is False
    assert envio["max_completion_tokens"] == 150 and envio["stream"] is True


def test_stream_vacio_por_limite_lanza_error_claro_y_no_reintenta():
    lineas = [trozo_razonamiento("pensando"), trozo_fin("length"), "data: [DONE]"]
    m, c, trozos = modelo(RespuestaStream(lineas=lineas), RespuestaStream(lineas=sse("NO")))
    with pytest.raises(ErrorProveedor) as info:
        m.responder(PREGUNTA, [])
    assert "LLM_MAX_TOKENS" in str(info.value) and len(c.llamadas) == 1 and trozos == []


def test_stream_cortado_con_texto_se_entrega():
    lineas = [trozo("Medio"), trozo_fin("length"), "data: [DONE]"]
    m, _, trozos = modelo(RespuestaStream(lineas=lineas))
    assert m.responder(PREGUNTA, []).texto == "Medio"


def test_uso_en_x_groq_durante_el_stream():
    lineas = [trozo("hola"), trozo_fin("stop", x_groq={"usage": {"prompt_tokens": 20, "completion_tokens": 30}}), "data: [DONE]"]
    m, _, _ = modelo(RespuestaStream(lineas=lineas))
    m.responder(PREGUNTA, [])
    assert (m.ultimo_uso.tokens_entrada, m.ultimo_uso.tokens_salida, m.ultimo_uso.estimado) == (20, 30, False)
