"""Pruebas del servidor web con peticiones HTTP reales a 127.0.0.1 (puerto libre). No usan internet."""
import http.client
import json
import threading
from contextlib import contextmanager

import pytest
from tenacity import wait_none

from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda
from dominio.modelos import Modelo, ModeloLLM, ModeloReglas, Respuesta
from persistencia.registro_uso_llm import RegistroUsoLLM
from presentacion.servidor_web import MAX_MENSAJE, ServidorWeb
from servicios.agente import Agente
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse

JSON = {"Content-Type": "application/json"}


def agente(modelo=None):
    return Agente(modelo or ModeloReglas(), [Calculadora(), ConversorMoneda(), BuscadorFAQ()])


def fabrica_con(*pasos, registro=None):
    cliente = ClienteStream(*pasos)

    def fabrica(al_fragmento, al_reintentar):
        return ModeloLLM("sk-secreta-1234", "https://api.test", "gpt-test", cliente=cliente, espera=wait_none(),
                         al_fragmento=al_fragmento, al_reintentar=al_reintentar, registro_uso=registro)
    return fabrica


@contextmanager
def servidor(ag=None, fabrica=None, registro=None):
    app = ServidorWeb(ag or agente(), fabrica, registro, puerto=0)
    hilo = threading.Thread(target=app.iniciar, daemon=True)
    hilo.start()
    try:
        yield app
    finally:
        app.detener()
        hilo.join(3)


def pedir(app, metodo, ruta, cuerpo=None, cabeceras=None):
    """Una petición; devuelve (estado, cabeceras, bytes)."""
    conn = http.client.HTTPConnection("127.0.0.1", app.puerto, timeout=10)
    datos = json.dumps(cuerpo).encode() if cuerpo is not None and not isinstance(cuerpo, (bytes, str)) else cuerpo
    if isinstance(datos, str):
        datos = datos.encode()
    conn.request(metodo, ruta, body=datos, headers=cabeceras if cabeceras is not None else (JSON if datos is not None else {}))
    r = conn.getresponse()
    cuerpo_resp = r.read()
    conn.close()
    return r.status, {k.lower(): v for k, v in r.getheaders()}, cuerpo_resp


def json_de(app, metodo, ruta, cuerpo=None, cabeceras=None):
    estado, _, datos = pedir(app, metodo, ruta, cuerpo, cabeceras)
    return estado, json.loads(datos)


def eventos_de(app, mensaje):
    estado, cab, datos = pedir(app, "POST", "/api/chat", {"mensaje": mensaje})
    assert estado == 200, datos
    return [json.loads(l) for l in datos.decode().splitlines() if l.strip()]


class ModeloLento(Modelo):
    def __init__(self):
        super().__init__("lento")
        self.soltar = threading.Event()

    def responder(self, conversacion, herramientas):
        self.soltar.wait(10)
        return Respuesta(texto="Hola mundo")


class RespuestaCompuerta(RespuestaStream):
    """Entrega el primer trozo, espera a que el test dé permiso y entrega el resto."""

    def __init__(self, antes, despues, compuerta):
        super().__init__(lineas=antes)
        self.despues, self.compuerta = despues, compuerta

    def iter_lines(self):
        yield from self.lineas
        self.compuerta.wait(10)
        yield from self.despues


# ---------- página y archivos estáticos ----------
def test_la_pagina_principal_y_sus_cabeceras_de_seguridad():
    with servidor() as app:
        estado, cab, cuerpo = pedir(app, "GET", "/")
        html = cuerpo.decode()
        assert estado == 200 and cab["content-type"].startswith("text/html")
        assert "NEXO" in html and "/static/nexo.js" in html and 'id="avatar"' in html
        assert "default-src 'self'" in cab["content-security-policy"] and cab["x-content-type-options"] == "nosniff"
        assert "<script>" not in html.replace('<script src="/static/nexo.js"></script>', "")   # sin scripts en línea (lo prohíbe la CSP)


def test_estaticos_con_su_tipo_y_nada_mas():
    with servidor() as app:
        assert pedir(app, "GET", "/static/estilo.css")[1]["content-type"].startswith("text/css")
        assert pedir(app, "GET", "/static/nexo.js")[1]["content-type"].startswith("application/javascript")
        for ruta in ("/static/otro.txt", "/static/../servidor_web.py", "/static/%2e%2e/servidor_web.py",
                     "/etc/passwd", "/web/index.html", "/api/nada"):
            assert pedir(app, "GET", ruta)[0] == 404, ruta


def test_el_estado_inicial():
    with servidor() as app:
        estado, datos = json_de(app, "GET", "/api/estado")
        assert estado == 200 and datos["modelo"] == "reglas" and datos["disponibles"] == ["reglas", "eco"]
        assert datos["llm_disponible"] is False and datos["mensajes"] == 0
    with servidor(fabrica=fabrica_con()) as app:
        assert json_de(app, "GET", "/api/estado")[1]["disponibles"] == ["reglas", "eco", "llm"]


# ---------- seguridad ----------
def test_host_ajeno_se_rechaza():
    with servidor() as app:
        for host in ("evil.com", "evil.com:8000", "127.0.0.1.evil.com"):
            assert pedir(app, "GET", "/api/estado", cabeceras={"Host": host})[0] == 403, host
            assert pedir(app, "POST", "/api/nueva", {}, {**JSON, "Host": host})[0] == 403, host
        assert pedir(app, "GET", "/api/estado", cabeceras={"Host": f"localhost:{app.puerto}"})[0] == 200


def test_origen_de_otro_sitio_se_rechaza_en_post():
    with servidor() as app:
        mismo = f"http://127.0.0.1:{app.puerto}"
        assert pedir(app, "POST", "/api/nueva", {}, {**JSON, "Origin": "http://evil.com"})[0] == 403
        assert pedir(app, "POST", "/api/nueva", {}, {**JSON, "Sec-Fetch-Site": "cross-site"})[0] == 403
        assert pedir(app, "POST", "/api/nueva", {}, {**JSON, "Origin": mismo, "Sec-Fetch-Site": "same-origin"})[0] == 200


def test_los_post_exigen_json_y_tamano_razonable():
    with servidor() as app:
        assert pedir(app, "POST", "/api/chat", '{"mensaje":"hola"}', {"Content-Type": "text/plain"})[0] == 415
        assert pedir(app, "POST", "/api/chat", "{no es json", JSON)[0] == 400
        assert pedir(app, "POST", "/api/chat", "[1, 2]", JSON)[0] == 400
        assert pedir(app, "POST", "/api/chat", {"mensaje": "x" * 30_000})[0] == 413
        assert pedir(app, "POST", "/api/chat", {"mensaje": "   "})[0] == 400
        assert pedir(app, "POST", "/api/chat", {"mensaje": "x" * (MAX_MENSAJE + 1)})[0] == 400
        assert pedir(app, "POST", "/api/chat", {})[0] == 400
        conn = http.client.HTTPConnection("127.0.0.1", app.puerto, timeout=5)       # sin Content-Length
        conn.putrequest("POST", "/api/chat")
        conn.putheader("Content-Type", "application/json")
        conn.endheaders()
        assert conn.getresponse().status == 411
        conn.close()


def test_metodos_y_rutas_no_permitidos():
    with servidor() as app:
        assert pedir(app, "PUT", "/api/estado", {})[0] == 405
        assert pedir(app, "DELETE", "/")[0] == 405
        assert pedir(app, "POST", "/api/otra", {})[0] == 404


def test_solo_se_permite_escuchar_en_local():
    for host in ("0.0.0.0", "192.168.1.5", ""):
        with pytest.raises(ValueError):
            ServidorWeb(agente(), host=host, puerto=0)


# ---------- chat ----------
def test_pregunta_con_herramienta_en_ndjson():
    with servidor() as app:
        estado, cab, cuerpo = pedir(app, "POST", "/api/chat", {"mensaje": "2 + 2"})
        assert estado == 200 and cab["content-type"].startswith("application/x-ndjson")
        ev = [json.loads(l) for l in cuerpo.decode().splitlines()]
        assert ev[0] == {"tipo": "trozo", "texto": "El resultado es 2 + 2 = 4. ¿Necesitas algo más?"}
        assert {"tipo": "herramienta", "nombre": "calculadora", "argumentos": {"a": 2, "b": 2, "operacion": "+"}} in ev
        assert ev[-1] == {"tipo": "fin"} and not any(e["tipo"] == "error" for e in ev)


def test_la_conversacion_se_conserva_entre_turnos_y_se_puede_reiniciar():
    with servidor() as app:
        eventos_de(app, "hola")
        tras_uno = json_de(app, "GET", "/api/estado")[1]["mensajes"]
        eventos_de(app, "3 * 4")
        assert tras_uno >= 2 and json_de(app, "GET", "/api/estado")[1]["mensajes"] > tras_uno
        antes = json_de(app, "GET", "/api/estado")[1]["conversacion_id"]
        estado, datos = json_de(app, "POST", "/api/nueva", {})
        assert estado == 200 and datos["ok"] and datos["id"] != antes
        assert json_de(app, "GET", "/api/estado")[1]["mensajes"] == 0


def test_streaming_del_llm_trozo_a_trozo_con_tokens_y_estadisticas(tmp_path=None):
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        registro = RegistroUsoLLM(f"{d}/uso_llm.csv")
        with servidor(fabrica=fabrica_con(RespuestaStream(lineas=sse("Hola, ", "soy ", "NEXO")), registro=registro),
                      registro=registro) as app:
            assert json_de(app, "POST", "/api/modelo", {"nombre": "llm"})[1]["ok"] is True
            ev = eventos_de(app, "hola")
            assert [e["texto"] for e in ev if e["tipo"] == "trozo"] == ["Hola, ", "soy ", "NEXO"]
            assert {"tipo": "uso", "entrada": 12, "salida": 3, "estimado": False} in ev
            est = next(e for e in ev if e["tipo"] == "estadisticas")["llm"]
            assert est["peticiones"] == 1 and est["tokens_entrada"] == 12 and est["moneda"] == "EUR"
            assert ev[-1] == {"tipo": "fin"}


def test_el_streaming_es_de_verdad_el_primer_trozo_llega_antes_del_final():
    compuerta = threading.Event()
    respuesta = RespuestaCompuerta(sse("Uno")[:3], sse("Dos")[3:], compuerta)   # rol, vacío y «Uno» | resto y [DONE]
    with servidor(fabrica=fabrica_con(respuesta)) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        conn = http.client.HTTPConnection("127.0.0.1", app.puerto, timeout=10)
        conn.request("POST", "/api/chat", json.dumps({"mensaje": "hola"}), JSON)
        r = conn.getresponse()
        primero = json.loads(r.fp.readline())
        assert primero == {"tipo": "trozo", "texto": "Uno"}        # llegó con el servidor aún esperando la compuerta
        assert not compuerta.is_set()
        compuerta.set()
        resto = [json.loads(l) for l in r.read().decode().splitlines() if l.strip()]
        assert resto[-1] == {"tipo": "fin"}
        conn.close()


def test_error_de_la_api_se_envia_como_evento_y_el_servidor_sigue_vivo():
    with servidor(fabrica=fabrica_con(RespuestaStream(status=401, texto="clave mala"))) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        ev = eventos_de(app, "hola")
        assert ev[-1]["tipo"] == "error" and "401" in ev[-1]["texto"] and "sk-secreta" not in ev[-1]["texto"]
        assert not any(e["tipo"] == "fin" for e in ev)
        assert json_de(app, "GET", "/api/estado")[0] == 200
        assert pedir(app, "POST", "/api/nueva", {})[0] == 200        # el candado se liberó


def test_reintento_se_avisa_y_luego_llega_la_respuesta():
    with servidor(fabrica=fabrica_con(RespuestaStream(status=429, texto="límite"), RespuestaStream(lineas=sse("listo")))) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        ev = eventos_de(app, "hola")
        tipos = [e["tipo"] for e in ev]
        assert tipos.index("reintento") < tipos.index("trozo") and "429" in ev[tipos.index("reintento")]["texto"]
        assert ev[-1] == {"tipo": "fin"}


def test_error_inesperado_del_modelo_no_tumba_el_servidor():
    class Roto(Modelo):
        def __init__(self):
            super().__init__("roto")

        def responder(self, conversacion, herramientas):
            raise RuntimeError("fallo interno")

    with servidor(agente(Roto())) as app:
        ev = eventos_de(app, "hola")
        assert ev[-1]["tipo"] == "error" and "RuntimeError" in ev[-1]["texto"] and "fallo interno" in ev[-1]["texto"]
        assert json_de(app, "GET", "/api/estado")[0] == 200


def test_mientras_responde_todo_lo_demas_devuelve_409():
    modelo = ModeloLento()
    with servidor(agente(modelo)) as app:
        resultado = {}
        hilo = threading.Thread(target=lambda: resultado.update(ev=eventos_de(app, "uno")))
        hilo.start()
        while not app._ocupado.locked():
            pass
        assert pedir(app, "POST", "/api/chat", {"mensaje": "dos"})[0] == 409
        assert pedir(app, "POST", "/api/modelo", {"nombre": "eco"})[0] == 409
        assert pedir(app, "POST", "/api/nueva", {})[0] == 409
        assert json_de(app, "GET", "/api/estado")[0] == 200          # consultar el estado sí se puede
        modelo.soltar.set()
        hilo.join(10)
        assert resultado["ev"][-1] == {"tipo": "fin"} and app.agente.conversacion is not None
        assert pedir(app, "POST", "/api/nueva", {})[0] == 200


def test_si_el_navegador_se_va_a_mitad_el_candado_se_libera():
    compuerta = threading.Event()
    respuesta = RespuestaCompuerta(sse("Uno")[:3], sse("Dos")[3:], compuerta)
    with servidor(fabrica=fabrica_con(respuesta)) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        conn = http.client.HTTPConnection("127.0.0.1", app.puerto, timeout=10)
        conn.request("POST", "/api/chat", json.dumps({"mensaje": "hola"}), JSON)
        r = conn.getresponse()
        r.fp.readline()
        conn.close()                       # el navegador cierra la pestaña
        compuerta.set()
        for _ in range(200):
            if not app._ocupado.locked():
                break
            threading.Event().wait(0.05)
        assert not app._ocupado.locked()
        assert pedir(app, "POST", "/api/nueva", {})[0] == 200


# ---------- modelos ----------
def test_cambiar_de_modelo():
    with servidor() as app:
        estado, d = json_de(app, "POST", "/api/modelo", {"nombre": "eco"})
        assert estado == 200 and d["ok"] and d["modelo"] == "eco" and "ModeloEco" in d["mensaje"]
        assert [e["texto"] for e in eventos_de(app, "hola") if e["tipo"] == "trozo"] == ["Has dicho: hola"]
        assert json_de(app, "GET", "/api/estado")[1]["modelo"] == "eco"
        assert json_de(app, "POST", "/api/modelo", {"nombre": "reglas"})[1]["modelo"] == "reglas"


def test_llm_sin_clave_no_cambia_el_modelo_y_explica_por_que():
    with servidor() as app:
        estado, d = json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        assert estado == 200 and d["ok"] is False and d["modelo"] == "reglas" and "LLM_API_KEY" in d["mensaje"]


def test_modelo_desconocido():
    with servidor() as app:
        assert pedir(app, "POST", "/api/modelo", {"nombre": "gpt"})[0] == 400
        assert pedir(app, "POST", "/api/modelo", {})[0] == 400
