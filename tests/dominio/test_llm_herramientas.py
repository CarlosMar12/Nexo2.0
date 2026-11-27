"""El modelo llm usa herramientas de verdad (function calling). Todo con clientes falsos: sin red."""
import json

import pytest
from tenacity import wait_none

from dominio.excepciones import ErrorProveedor
from dominio.herramientas import BuscadorFAQ, Calculadora, Reloj
from dominio.mensaje import Mensaje
from dominio.modelos import ModeloLLM
from servicios.agente import Agente
from tests.dominio.test_modelo_llm import RespuestaFalsa, conversacion, ok
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, trozo


class ClienteSecuencia:
    """Devuelve una respuesta distinta en cada llamada (la última se repite)."""

    def __init__(self, *respuestas):
        self.respuestas, self.llamadas = list(respuestas), []

    def post(self, url, json=None, headers=None, timeout=None):
        self.llamadas.append(json)
        return self.respuestas[min(len(self.llamadas) - 1, len(self.respuestas) - 1)]


def pide(nombre, argumentos="{}", identificador="call_abc"):
    """Respuesta (sin streaming) en la que el modelo pide una herramienta."""
    llamada = {"id": identificador, "type": "function", "function": {"name": nombre, "arguments": argumentos}}
    return RespuestaFalsa(200, {"choices": [{"message": {"content": None, "tool_calls": [llamada]},
                                             "finish_reason": "tool_calls"}]})


def llm(*respuestas, **kw):
    cliente = ClienteSecuencia(*respuestas)
    kw.setdefault("espera", wait_none())
    return ModeloLLM("sk-secreta-1234", "https://api.test", "m", cliente=cliente, **kw), cliente


# ---------- qué se envía ----------

def test_envia_el_esquema_de_las_herramientas():
    m, c = llm(ok())
    m.responder(conversacion(("usuario", "hola")), [Calculadora(), Reloj()])
    enviado = c.llamadas[0]
    assert enviado["tool_choice"] == "auto"
    assert [t["function"]["name"] for t in enviado["tools"]] == ["calculadora", "reloj"]
    assert enviado["tools"][0]["type"] == "function"
    assert enviado["tools"][0]["function"]["parameters"]["required"] == ["a", "b", "operacion"]


def test_sin_herramientas_no_envia_tools():
    m, c = llm(ok())
    m.responder(conversacion(("usuario", "hola")), [])
    assert "tools" not in c.llamadas[0] and "tool_choice" not in c.llamadas[0]


def test_se_pueden_desactivar_las_herramientas():
    m, c = llm(ok(), usar_herramientas=False)
    m.responder(conversacion(("usuario", "hola")), [Calculadora()])
    assert "tools" not in c.llamadas[0]


def test_el_mensaje_de_sistema_va_primero():
    m, c = llm(ok(), instrucciones="Eres NEXO")
    m.responder(conversacion(("usuario", "hola")), [])
    assert c.llamadas[0]["messages"] == [{"role": "system", "content": "Eres NEXO"},
                                         {"role": "user", "content": "hola"}]


def test_sin_instrucciones_no_hay_mensaje_de_sistema():
    m, c = llm(ok())
    m.responder(conversacion(("usuario", "hola")), [])
    assert c.llamadas[0]["messages"][0]["role"] == "user"


# ---------- qué se entiende ----------

def test_la_llamada_a_una_herramienta_se_convierte_en_respuesta():
    m, _ = llm(pide("calculadora", '{"a": 3, "b": 4, "operacion": "*"}'))
    r = m.responder(conversacion(("usuario", "3 por 4")), [Calculadora()])
    assert r.es_llamada_herramienta() and r.texto is None
    assert (r.herramienta, r.argumentos, r.id_llamada) == ("calculadora", {"a": 3, "b": 4, "operacion": "*"}, "call_abc")


@pytest.mark.parametrize("argumentos", ["", "   ", "esto no es json", "[1, 2]", "3"])
def test_argumentos_vacios_o_ilegibles_se_tratan_como_vacios(argumentos):
    m, _ = llm(pide("reloj", argumentos))
    assert m.responder(conversacion(("usuario", "hora")), [Reloj()]).argumentos == {}


def test_quita_el_prefijo_functions_que_a_veces_escribe_gpt_oss():
    m, _ = llm(pide("functions.reloj"))
    assert m.responder(conversacion(("usuario", "hora")), [Reloj()]).herramienta == "reloj"


def test_llamada_sin_nombre_es_un_error_no_reintentable():
    m, c = llm(pide(""))
    with pytest.raises(ErrorProveedor) as e:
        m.responder(conversacion(("usuario", "hora")), [Reloj()])
    assert not e.value.reintentable and len(c.llamadas) == 1


def test_con_varias_llamadas_atiende_la_primera():
    dos = RespuestaFalsa(200, {"choices": [{"message": {"content": "", "tool_calls": [
        {"id": "a", "type": "function", "function": {"name": "reloj", "arguments": "{}"}},
        {"id": "b", "type": "function", "function": {"name": "calculadora", "arguments": "{}"}}]}}]})
    m, _ = llm(dos)
    assert m.responder(conversacion(("usuario", "hora y cuenta")), [Reloj(), Calculadora()]).herramienta == "reloj"


# ---------- el historial que se reenvía ----------

def test_un_resultado_con_su_llamada_se_envia_como_assistant_mas_tool():
    mensajes = [Mensaje("usuario", "3*4"),
                Mensaje("herramienta", "3 * 4 = 12",
                        llamada={"id": "call_1", "nombre": "calculadora", "argumentos": {"a": 3, "b": 4, "operacion": "*"}})]
    api = ModeloLLM._mensajes_api(mensajes, con_herramientas=True)
    assert api[0] == {"role": "user", "content": "3*4"}
    assert api[1]["role"] == "assistant" and api[1]["content"] is None
    llamada = api[1]["tool_calls"][0]
    assert llamada["id"] == "call_1" and llamada["type"] == "function" and llamada["function"]["name"] == "calculadora"
    assert json.loads(llamada["function"]["arguments"]) == {"a": 3, "b": 4, "operacion": "*"}
    assert api[2] == {"role": "tool", "tool_call_id": "call_1", "name": "calculadora", "content": "3 * 4 = 12"}


def test_sin_id_se_inventa_uno_igual_en_la_llamada_y_en_el_resultado():
    """Pasa si la conversación venía de otro modelo (reglas no tiene ids)."""
    mensajes = [Mensaje("usuario", "hora"),
                Mensaje("herramienta", "Son las 10:00", llamada={"id": None, "nombre": "reloj", "argumentos": {}})]
    api = ModeloLLM._mensajes_api(mensajes, con_herramientas=True)
    assert api[1]["tool_calls"][0]["id"] == api[2]["tool_call_id"] and api[2]["tool_call_id"]


def test_sin_llamada_conocida_o_sin_herramientas_va_como_texto():
    antiguo = Mensaje("herramienta", "4")
    assert ModeloLLM._mensajes_api([antiguo], con_herramientas=True)[0] == {"role": "user", "content": "[Resultado de herramienta] 4"}
    con_llamada = Mensaje("herramienta", "4", llamada={"id": "x", "nombre": "calculadora", "argumentos": {}})
    assert ModeloLLM._mensajes_api([con_llamada], con_herramientas=False)[0]["role"] == "user"


# ---------- el bucle completo con el Agente ----------

def test_el_agente_ejecuta_la_herramienta_y_el_modelo_redacta_la_respuesta():
    m, c = llm(pide("calculadora", '{"a": 3, "b": 4, "operacion": "*"}', "call_9"), ok("Son 12."))
    agente = Agente(m, [Calculadora(), Reloj()])
    assert agente.procesar("¿cuánto es 3 por 4?") == "Son 12."
    assert agente.herramientas_usadas == [("calculadora", {"a": 3, "b": 4, "operacion": "*"})]
    segunda = c.llamadas[1]["messages"]
    assert [x["role"] for x in segunda] == ["user", "assistant", "tool"]
    assert segunda[2] == {"role": "tool", "tool_call_id": "call_9", "name": "calculadora", "content": "3 * 4 = 12"}
    tool_msg = [x for x in agente.conversacion.get_mensajes() if x.rol == "herramienta"][0]
    assert tool_msg.llamada["id"] == "call_9"


def test_un_error_de_la_herramienta_vuelve_al_modelo_para_que_lo_corrija():
    m, c = llm(pide("calculadora", '{"a": 5, "b": 0, "operacion": "/"}', "c1"),
               pide("calculadora", '{"a": 5, "b": 2, "operacion": "/"}', "c2"), ok("Da 2,5."))
    agente = Agente(m, [Calculadora()], max_iteraciones=5)
    assert agente.procesar("5 entre 0, no, entre 2") == "Da 2,5."
    assert "No se puede dividir entre 0" in c.llamadas[1]["messages"][-1]["content"]


def test_encadena_dos_herramientas_en_un_turno():
    m, _ = llm(pide("reloj", "{}", "c1"), pide("buscador_faq", '{"pregunta": "horario"}', "c2"), ok("Listo."))
    agente = Agente(m, [Reloj(), BuscadorFAQ()], max_iteraciones=5)
    assert agente.procesar("hora y horario") == "Listo."
    assert [n for n, _ in agente.herramientas_usadas] == ["reloj", "buscador_faq"]


def test_la_conversacion_con_herramientas_se_guarda_y_se_recupera():
    m, _ = llm(pide("reloj", "{}", "c1"), ok("Es tarde."))
    agente = Agente(m, [Reloj(ahora=lambda: __import__("datetime").datetime(2026, 1, 1, 9, 0))])
    agente.procesar("hora")
    from dominio.mensaje import Conversacion
    copia = Conversacion.from_dict(json.loads(json.dumps(agente.conversacion.to_dict())))
    assert [x.llamada for x in copia.get_mensajes() if x.rol == "herramienta"] == [
        {"id": "c1", "nombre": "reloj", "argumentos": {}}]


# ---------- streaming ----------

def delta_llamada(*trozos, final=None):
    """Líneas SSE de una respuesta que pide una herramienta (nombre primero, argumentos a trozos)."""
    lineas = []
    for t in trozos:
        lineas += ["data: " + json.dumps({"choices": [{"delta": {"tool_calls": [t]}}]}), ""]
    lineas.append("data: " + json.dumps({"choices": [{"delta": {}, "finish_reason": final or "tool_calls"}]}))
    return lineas + ["data: [DONE]"]


def llm_stream(*pasos, **kw):
    cliente, texto = ClienteStream(*pasos), []
    m = ModeloLLM("sk-secreta-1234", "https://api.test", cliente=cliente, espera=wait_none(),
                  al_fragmento=texto.append, **kw)
    return m, cliente, texto


def test_streaming_junta_los_trozos_de_la_llamada():
    lineas = delta_llamada(
        {"index": 0, "id": "call_s", "type": "function", "function": {"name": "calculadora", "arguments": ""}},
        {"index": 0, "function": {"arguments": '{"a": 12, "b"'}},
        {"index": 0, "function": {"arguments": ': 5, "operacion": "-"}'}})
    m, c, texto = llm_stream(RespuestaStream(lineas=lineas))
    r = m.responder(conversacion(("usuario", "12 menos 5")), [Calculadora()])
    assert (r.herramienta, r.argumentos, r.id_llamada) == ("calculadora", {"a": 12, "b": 5, "operacion": "-"}, "call_s")
    assert texto == [] and c.llamadas[0]["json"]["tools"][0]["function"]["name"] == "calculadora"


def test_streaming_con_dos_llamadas_atiende_la_de_menor_indice():
    lineas = delta_llamada(
        {"index": 1, "id": "b", "function": {"name": "calculadora", "arguments": "{}"}},
        {"index": 0, "id": "a", "function": {"name": "reloj", "arguments": "{}"}})
    m, _, _ = llm_stream(RespuestaStream(lineas=lineas))
    assert m.responder(conversacion(("usuario", "x")), [Reloj(), Calculadora()]).id_llamada == "a"


def test_streaming_agente_completo_llamada_y_luego_texto_en_streaming():
    pide_hora = RespuestaStream(lineas=delta_llamada(
        {"index": 0, "id": "h1", "function": {"name": "reloj", "arguments": "{}"}}))
    respuesta = RespuestaStream(lineas=[trozo(rol="assistant", texto=""), trozo("Son "), trozo("las 9."), trozo(),
                                        "data: [DONE]"])
    m, c, texto = llm_stream(pide_hora, respuesta)
    agente = Agente(m, [Reloj(ahora=lambda: __import__("datetime").datetime(2026, 1, 1, 9, 0))])
    assert agente.procesar("¿qué hora es?") == "Son las 9."
    assert texto == ["Son ", "las 9."]  # solo el texto final llega a la pantalla, la llamada no
    assert [x["role"] for x in c.llamadas[1]["json"]["messages"]] == ["user", "assistant", "tool"]


# ---------- tokens y errores ----------

def respuesta_con_uso(base, entrada, salida):
    base._datos["usage"] = {"prompt_tokens": entrada, "completion_tokens": salida}
    return base


class RegistroFalso:
    def __init__(self):
        self.filas = []

    def registrar(self, modelo, pregunta, uso):
        self.filas.append((pregunta, uso.total))


def test_el_uso_de_un_turno_suma_todas_las_vueltas_y_se_registra_cada_una():
    registro = RegistroFalso()
    m, _ = llm(respuesta_con_uso(pide("reloj"), 100, 20), respuesta_con_uso(ok("Listo"), 130, 10), registro_uso=registro)
    agente = Agente(m, [Reloj()])
    agente.procesar("hora")
    assert (m.ultimo_uso.tokens_entrada, m.ultimo_uso.tokens_salida) == (230, 30)
    assert registro.filas == [("hora", 120), ("hora", 140)]


def test_un_turno_nuevo_no_arrastra_los_tokens_del_anterior():
    m, _ = llm(respuesta_con_uso(ok("uno"), 50, 5), respuesta_con_uso(ok("dos"), 60, 6))
    agente = Agente(m, [])
    agente.procesar("a")
    agente.procesar("b")
    assert (m.ultimo_uso.tokens_entrada, m.ultimo_uso.tokens_salida) == (60, 6)


def test_tool_use_failed_se_reintenta():
    fallo = RespuestaFalsa(400, {}, '{"error":{"code":"tool_use_failed","message":"Failed to call a function"}}')
    m, c = llm(fallo, pide("reloj"))
    assert m.responder(conversacion(("usuario", "hora")), [Reloj()]).herramienta == "reloj"
    assert len(c.llamadas) == 2


def test_otro_400_no_se_reintenta():
    m, c = llm(RespuestaFalsa(400, {}, '{"error":{"message":"bad request"}}'))
    with pytest.raises(ErrorProveedor):
        m.responder(conversacion(("usuario", "hola")), [])
    assert len(c.llamadas) == 1
