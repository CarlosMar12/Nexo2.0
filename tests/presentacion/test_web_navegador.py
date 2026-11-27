"""Pruebas de la interfaz web en un navegador real (Chromium con Playwright).

Son opcionales: si Playwright o su Chromium no están instalados, se omiten (`pip install playwright` y
`playwright install chromium` para activarlas).
"""
import tempfile
import threading
import time
from contextlib import contextmanager

import pytest
from tenacity import wait_none

from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda
from dominio.modelos import Modelo, ModeloLLM, ModeloReglas, Respuesta
from persistencia.registro_uso_llm import RegistroUsoLLM
from presentacion.servidor_web import ServidorWeb
from servicios.agente import Agente
from tests.dominio.test_streaming import ClienteStream, sse
from tests.presentacion.test_servidor_web import ModeloLento, RespuestaCompuerta, fabrica_con

ESPERA = 8000  # ms


def agente(modelo=None):
    return Agente(modelo or ModeloReglas(), [Calculadora(), ConversorMoneda(), BuscadorFAQ()])


@contextmanager
def pagina(ag=None, fabrica=None, registro=None, init_script=None, **opciones_contexto):
    """Servidor + Chromium con una página abierta. Devuelve (page, app, errores_de_consola)."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        pytest.skip("Playwright no está instalado")
    app = ServidorWeb(ag or agente(), fabrica, registro, puerto=0)
    hilo = threading.Thread(target=app.iniciar, daemon=True)
    hilo.start()
    try:
        with sync_playwright() as p:
            try:
                navegador = p.chromium.launch()
            except Exception as e:
                pytest.skip(f"No se pudo abrir Chromium: {str(e)[:80]}")
            try:
                page = navegador.new_context(**opciones_contexto).new_page()
                if init_script:
                    page.add_init_script(init_script)
                errores = []
                page.on("console", lambda m: errores.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: errores.append(str(e)))
                page.goto(app.url)
                page.wait_for_selector("#registro .nota")
                yield page, app, errores
            finally:
                navegador.close()
    finally:
        app.detener()
        hilo.join(3)


def esperar(page, expresion, timeout=ESPERA):
    """Espera a que una expresión JavaScript sea verdadera. Usa evaluate (no wait_for_function) porque la política
    de seguridad de la página (CSP) prohíbe 'unsafe-eval', y eso es justo lo que queremos conservar."""
    limite, ultimo = time.monotonic() + timeout / 1000, None
    while time.monotonic() < limite:
        ultimo = page.evaluate(expresion)
        if ultimo:
            return ultimo
        page.wait_for_timeout(40)
    raise AssertionError(f"Tiempo agotado esperando: {expresion}  (último valor: {ultimo!r})")


def escribir(page, texto):
    page.fill("#entrada", texto)
    page.press("#entrada", "Enter")


def estado_robot(page):
    return page.get_attribute("#avatar", "data-estado")


def test_la_pagina_carga_sin_errores_y_el_robot_esta_en_reposo():
    with pagina() as (page, app, errores):
        assert page.title() == "NEXO · asistente de TechNova"
        assert estado_robot(page) == "reposo" and page.inner_text("#etiqueta") == "Listo"
        assert page.is_visible("#avatar svg") and page.is_enabled("#entrada")
        assert page.input_value("#modelo") == "reglas"
        assert "llm (sin clave)" in page.inner_text("#modelo")
        assert errores == []          # ni errores de JavaScript ni violaciones de la política de seguridad (CSP)


def test_pregunta_con_herramienta_se_escribe_y_muestra_la_herramienta():
    with pagina() as (page, app, errores):
        escribir(page, "2 + 2")
        esperar(page, "document.querySelector('#registro .nota:last-child')?.textContent.includes('calculadora')")
        assert page.inner_text("#registro .msg.usuario .texto") == "2 + 2"
        assert page.inner_text("#registro .msg.bot .texto") == "El resultado es 2 + 2 = 4. ¿Necesitas algo más?"
        assert "🔧 calculadora(a=2, b=2, operacion=\"+\")" in page.inner_text("#registro")
        assert page.is_enabled("#entrada") and page.eval_on_selector("#entrada", "e => e === document.activeElement")
        assert errores == []


def test_el_robot_pasa_por_pensando_hablando_y_reposo():
    modelo = ModeloLento()
    with pagina(agente(modelo)) as (page, app, errores):
        escribir(page, "hola")
        page.wait_for_selector('#avatar[data-estado="pensando"]', timeout=ESPERA)
        assert page.inner_text("#etiqueta").startswith("Pensando")
        assert page.is_disabled("#entrada") and page.is_disabled("#enviar") and page.is_disabled("#modelo") and page.is_disabled("#nueva")
        assert page.is_visible("#registro .msg.usuario") and page.locator("#registro .msg.bot").count() == 0
        modelo.soltar.set()
        page.wait_for_selector('#avatar[data-estado="hablando"]', timeout=ESPERA)
        assert page.inner_text("#etiqueta") == "Hablando"
        page.wait_for_selector('#avatar[data-estado="reposo"]', timeout=ESPERA)
        assert page.inner_text("#registro .msg.bot .texto") == "Hola mundo" and page.is_enabled("#entrada")
        assert errores == []


def test_streaming_del_llm_se_ve_a_medida_que_llega_y_actualiza_los_tokens():
    compuerta = threading.Event()
    respuesta = RespuestaCompuerta(sse("Uno ")[:3], sse("dos")[2:], compuerta)
    with tempfile.TemporaryDirectory() as d:
        registro = RegistroUsoLLM(f"{d}/uso_llm.csv")
        with pagina(fabrica=fabrica_con(respuesta, registro=registro), registro=registro) as (page, app, errores):
            page.select_option("#modelo", "llm")
            esperar(page, "document.querySelector('#registro').textContent.includes('Modelo cambiado a ModeloLLM')")
            escribir(page, "hola")
            esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent.startsWith('Uno')")
            assert page.is_disabled("#entrada") and estado_robot(page) == "hablando"     # llegó el primer trozo y NEXO sigue respondiendo
            compuerta.set()
            esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Uno dos'")
            esperar(page, "document.querySelector('#registro').textContent.includes('🧮 12 tokens de entrada + 3 de salida')")
            assert "1 peticiones" in page.inner_text("#uso") and "12 tokens de entrada" in page.inner_text("#uso")
            assert errores == []


def test_llm_sin_clave_avisa_y_el_selector_vuelve_atras():
    with pagina() as (page, app, errores):
        page.select_option("#modelo", "llm")
        page.wait_for_selector("#registro .error", timeout=ESPERA)
        assert "LLM_API_KEY" in page.inner_text("#registro .error")
        assert page.input_value("#modelo") == "reglas"


def test_error_de_la_api_se_muestra_en_rojo_y_se_puede_seguir():
    from tests.dominio.test_streaming import RespuestaStream
    with pagina(fabrica=fabrica_con(RespuestaStream(status=401, texto="clave mala"))) as (page, app, errores):
        page.select_option("#modelo", "llm")
        esperar(page, "document.querySelector('#registro').textContent.includes('ModeloLLM')")
        escribir(page, "hola")
        page.wait_for_selector("#registro .error", timeout=ESPERA)
        assert "401" in page.inner_text("#registro .error") and "sk-secreta" not in page.inner_text("#registro")
        assert page.is_enabled("#entrada") and estado_robot(page) == "reposo"


def test_el_texto_nunca_se_interpreta_como_html():
    with pagina() as (page, app, errores):
        page.select_option("#modelo", "eco")
        esperar(page, "document.querySelector('#registro').textContent.includes('ModeloEco')")
        peligro = '<img src=x onerror="window.__xss=1"><script>window.__xss=2</script><b>negrita</b>'
        escribir(page, peligro)
        esperar(page, "document.querySelector('#registro .msg.bot') && !document.querySelector('#entrada').disabled")   # ya terminó de escribir
        assert page.evaluate("window.__xss") is None
        assert page.locator("#registro img, #registro script, #registro b").count() == 0
        assert peligro in page.inner_text("#registro .msg.bot .texto")


def test_nueva_conversacion_limpia_la_pantalla_y_el_servidor():
    with pagina() as (page, app, errores):
        escribir(page, "hola")
        page.wait_for_selector("#registro .msg.bot", timeout=ESPERA)
        esperar(page, "!document.querySelector('#entrada').disabled")
        page.click("#nueva")
        esperar(page, "document.querySelector('#registro').textContent.includes('Nueva conversación')")
        assert page.locator("#registro .msg").count() == 0 and len(app.agente.conversacion) == 0


def test_dos_mensajes_seguidos_y_el_boton_enviar():
    with pagina() as (page, app, errores):
        escribir(page, "hola")
        esperar(page, "!document.querySelector('#entrada').disabled && document.querySelectorAll('.msg.bot').length === 1")
        page.fill("#entrada", "12 x 8")
        page.click("#enviar")
        esperar(page, "document.querySelectorAll('.msg.bot').length === 2 && !document.querySelector('#entrada').disabled")
        assert page.locator(".msg.bot .texto").nth(1).inner_text().startswith("El resultado es 12 * 8 = 96")
        assert page.locator("#entrada").input_value() == ""


def test_mensaje_vacio_no_se_envia():
    with pagina() as (page, app, errores):
        escribir(page, "    ")
        page.wait_for_timeout(300)
        assert page.locator("#registro .msg").count() == 0 and len(app.agente.conversacion) == 0


def test_en_un_movil_no_hay_desplazamiento_horizontal():
    with pagina(viewport={"width": 390, "height": 800}) as (page, app, errores):
        escribir(page, "cuánto tarda el envío")
        page.wait_for_selector("#registro .msg.bot", timeout=ESPERA)
        assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
        assert page.is_visible("#entrada") and page.is_visible("#enviar")


def test_modo_oscuro_y_movimiento_reducido_no_rompen_nada():
    with pagina(color_scheme="dark", reduced_motion="reduce") as (page, app, errores):
        fondo = page.evaluate("getComputedStyle(document.body).backgroundColor")
        assert fondo != "rgb(244, 246, 255)"                       # usa la paleta oscura
        assert page.evaluate("getComputedStyle(document.querySelector('.robot')).animationName") == "none"
        escribir(page, "hola")
        page.wait_for_selector("#registro .msg.bot", timeout=ESPERA)
        assert errores == []
