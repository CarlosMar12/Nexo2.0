import json

from tenacity import wait_none

from dominio.excepciones import ErrorPersistencia
from dominio.modelos import ModeloLLM
from dominio.uso import UsoLLM
from tests.dominio.test_modelo_llm import ClienteFalso, RespuestaFalsa, conversacion
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse


class RegistroFalso:
    def __init__(self, falla=False):
        self.filas, self.falla = [], falla

    def registrar(self, modelo, pregunta, uso):
        if self.falla:
            raise ErrorPersistencia("disco lleno")
        self.filas.append((modelo, pregunta, uso))


def con_uso(texto="Hola", usage=None):
    datos = {"choices": [{"message": {"content": texto}}]}
    if usage is not None:
        datos["usage"] = usage
    return RespuestaFalsa(200, datos)


def modelo(cliente, registro, **kw):
    return ModeloLLM("sk-secreta-1234", "https://api.test", "gpt-test", cliente=cliente,
                     espera=wait_none(), registro_uso=registro, **kw)


def test_sin_streaming_usa_los_tokens_que_informa_la_api():
    reg = RegistroFalso()
    m = modelo(ClienteFalso(con_uso(usage={"prompt_tokens": 20, "completion_tokens": 7})), reg)
    m.responder(conversacion(("usuario", "¿qué tal?")), [])
    assert reg.filas == [("gpt-test", "¿qué tal?", UsoLLM(20, 7))]
    assert m.ultimo_uso == UsoLLM(20, 7)


def test_con_streaming_pide_el_uso_y_lo_registra():
    reg, cliente = RegistroFalso(), ClienteStream(RespuestaStream(lineas=sse("a", "b")))
    m = modelo(cliente, reg, al_fragmento=lambda t: None)
    m.responder(conversacion(("usuario", "hola")), [])
    assert cliente.llamadas[0]["json"]["stream_options"] == {"include_usage": True}
    assert reg.filas[0][2] == UsoLLM(12, 3) and not reg.filas[0][2].estimado


def test_pedir_uso_desactivado_no_envia_stream_options():
    cliente = ClienteStream(RespuestaStream(lineas=sse("a")))
    modelo(cliente, None, al_fragmento=lambda t: None, pedir_uso=False).responder(conversacion(("usuario", "hola")), [])
    assert "stream_options" not in cliente.llamadas[0]["json"]


def test_sin_streaming_no_envia_stream_options():
    cliente = ClienteFalso(con_uso())
    modelo(cliente, None).responder(conversacion(("usuario", "hola")), [])
    assert "stream_options" not in cliente.llamadas[0]["json"]


def test_si_la_api_no_informa_se_estima_y_se_marca():
    reg = RegistroFalso()
    m = modelo(ClienteFalso(con_uso("uno dos tres cuatro cinco")), reg)
    m.responder(conversacion(("usuario", "hola amigo")), [])
    uso = reg.filas[0][2]
    assert uso.estimado and uso.tokens_entrada == 3 and uso.tokens_salida == 7


def test_streaming_sin_uso_tambien_se_estima():
    lineas = [l for l in sse("hola mundo") if "usage" not in l]
    reg = RegistroFalso()
    modelo(ClienteStream(RespuestaStream(lineas=lineas)), reg, al_fragmento=lambda t: None) \
        .responder(conversacion(("usuario", "hola")), [])
    assert reg.filas[0][2].estimado


def test_la_pregunta_registrada_es_la_ultima_del_usuario():
    reg = RegistroFalso()
    m = modelo(ClienteFalso(con_uso()), reg)
    m.responder(conversacion(("usuario", "primera"), ("asistente", "r"), ("usuario", "segunda")), [])
    assert reg.filas[0][1] == "segunda"


def test_si_falla_el_registro_la_respuesta_no_se_pierde():
    m = modelo(ClienteFalso(con_uso("texto")), RegistroFalso(falla=True))
    assert m.responder(conversacion(("usuario", "hola")), []).texto == "texto"
    assert isinstance(m.ultimo_error_registro, ErrorPersistencia)


def test_sin_registro_solo_guarda_ultimo_uso():
    m = modelo(ClienteFalso(con_uso(usage={"prompt_tokens": 1, "completion_tokens": 2})), None)
    m.responder(conversacion(("usuario", "hola")), [])
    assert m.ultimo_uso == UsoLLM(1, 2) and m.ultimo_error_registro is None


def test_peticion_fallida_no_registra_nada():
    reg = RegistroFalso()
    m = modelo(ClienteFalso(RespuestaFalsa(401, {}, "no")), reg)
    try:
        m.responder(conversacion(("usuario", "hola")), [])
    except Exception:
        pass
    assert reg.filas == []
