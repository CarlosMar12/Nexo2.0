"""Personajes por modelo, voz del mago, modo admin y /presentate en un Chromium real (opcionales, como test_web_navegador)."""
from servicios.comandos_llm import PROMPT_PRESENTACION
from tests.dominio.test_streaming import RespuestaStream, sse
from tests.presentacion.test_admin_y_presentate import fabrica_y_cliente
from tests.presentacion.test_web_navegador import ESPERA, escribir, esperar, estado_robot, pagina

# Voz falsa: apunta lo que se «diría» y tarda un poco en terminar de hablar (en un servidor sin audio no hay voces).
VOZ_FALSA = """
window.__voz = [];
window.__cancelaciones = 0;
const falsa = { speaking: false,
  getVoices() { return [{ name: 'Microsoft Helena', lang: 'es-ES', localService: true }, { name: 'Microsoft Pablo', lang: 'es-ES', localService: true }]; },
  cancel() { window.__cancelaciones++; },
  speak(u) { window.__voz.push({ texto: u.text, pitch: u.pitch, rate: u.rate, lang: u.lang, voz: u.voice && u.voice.name });
             setTimeout(() => { if (u.onend) { u.onend(); } }, 1500); } };
Object.defineProperty(window, 'speechSynthesis', { value: falsa, configurable: true });
window.SpeechSynthesisUtterance = function (t) { this.text = t; };
"""


def con_llm(*pasos):
    return fabrica_y_cliente(*pasos)


def visible(page, selector):
    return page.eval_on_selector(selector, "e => getComputedStyle(e).display !== 'none'")


def clic_triple(page):
    for _ in range(3):
        page.click("#avatar svg", position={"x": 110, "y": 110}, delay=10)


def poner(page, selector, valor):
    """Cambia un campo como lo haría una persona (input y change)."""
    page.evaluate("([s, v]) => { const e = document.querySelector(s); e.value = v;"
                  " e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); }",
                  [selector, str(valor)])


# ---------- personajes ----------
def test_cada_modelo_tiene_su_personaje():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("x")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        assert page.get_attribute("#avatar", "data-modelo") == "reglas"
        assert visible(page, ".robot") and not visible(page, ".piedra") and not visible(page, ".mago")
        assert page.eval_on_selector(".robot .cabeza", "e => getComputedStyle(e).fill") == "rgb(47, 125, 246)"   # azul
        page.select_option("#modelo", "eco")
        page.wait_for_selector('#avatar[data-modelo="eco"]', timeout=ESPERA)
        assert visible(page, ".piedra") and not visible(page, ".robot") and not visible(page, ".mago")
        assert "piedra hueca" in page.get_attribute("#avatar", "aria-label")
        page.select_option("#modelo", "llm")
        page.wait_for_selector('#avatar[data-modelo="llm"]', timeout=ESPERA)
        assert visible(page, ".mago") and not visible(page, ".piedra")
        assert "mago" in page.get_attribute("#avatar", "aria-label")
        page.select_option("#modelo", "reglas")
        page.wait_for_selector('#avatar[data-modelo="reglas"]', timeout=ESPERA)
        assert errores == []


def test_la_piedra_hace_eco_al_hablar_y_la_pagina_arranca_con_el_modelo_del_servidor():
    from presentacion.servidor_web import ServidorWeb  # noqa: F401  (solo para dejar claro de dónde sale el estado)
    from dominio.modelos import ModeloEco
    from tests.presentacion.test_web_navegador import agente
    with pagina(agente(ModeloEco())) as (page, app, errores):
        assert page.get_attribute("#avatar", "data-modelo") == "eco" and visible(page, ".piedra")
        escribir(page, "hola eco")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Has dicho: hola eco'")
        assert errores == []


# ---------- modo admin ----------
def test_tres_clics_abren_el_modo_admin_y_otros_tres_lo_cierran():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("x")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        assert page.is_hidden("#admin")
        for _ in range(2):
            page.click("#avatar svg", position={"x": 110, "y": 110}, delay=10)
        assert page.is_hidden("#admin")                      # dos clics no bastan
        page.click("#avatar svg", position={"x": 110, "y": 110}, delay=10)
        page.wait_for_selector("#admin", state="visible", timeout=ESPERA)
        assert "Modo admin activado" in page.inner_text("#registro")
        # valores iniciales = los del modelo configurado
        assert page.input_value("#temperatura") == "0.7" and page.input_value("#maxtokens") == "150"
        assert page.input_value("#esfuerzo") == ""
        clic_triple(page)
        page.wait_for_selector("#admin", state="hidden", timeout=ESPERA)
        page.click("#avatar svg", position={"x": 110, "y": 110}, delay=10)   # un clic suelto no hace nada
        assert page.is_hidden("#admin") and errores == []


def test_clics_lentos_no_abren_el_admin():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("x")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        for _ in range(3):
            page.click("#avatar svg", position={"x": 110, "y": 110})
            page.wait_for_timeout(900)
        assert page.is_hidden("#admin")


def test_la_temperatura_pinta_el_mago_de_blanco_a_gris_y_se_envia_al_modelo():
    fabrica, cliente = con_llm(RespuestaStream(lineas=sse("Hola")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        page.select_option("#modelo", "llm")
        page.wait_for_selector('#avatar[data-modelo="llm"]', timeout=ESPERA)
        clic_triple(page)
        page.wait_for_selector("#admin", state="visible", timeout=ESPERA)
        colores = lambda: page.eval_on_selector("#avatar", "e => e.style.getPropertyValue('--mago-tunica')")
        relleno = lambda: page.eval_on_selector(".mago .tunica", "e => getComputedStyle(e).fill")
        poner(page, "#temperatura", 0)
        esperar(page, "document.getElementById('admin-estado').textContent.includes('Aplicado')")
        assert colores() == "#f8f8f6" and relleno() == "rgb(248, 248, 246)"           # temperatura 0 → blanco
        assert page.inner_text("#temperatura-valor") == "0.00"
        poner(page, "#temperatura", 1)
        esperar(page, "document.getElementById('admin-estado').textContent.includes('temperatura 1')")
        assert colores() == "#80848c" and relleno() == "rgb(128, 132, 140)"           # temperatura 1 → gris
        assert app._ajustes["temperatura"] == 1.0
        escribir(page, "hola")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Hola'")
        assert cliente.llamadas[0]["json"]["temperature"] == 1.0
        assert errores == []


def test_el_admin_cambia_max_tokens_y_reasoning_effort_y_llegan_a_la_api():
    fabrica, cliente = con_llm(RespuestaStream(lineas=sse("Hola")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        page.select_option("#modelo", "llm")
        esperar(page, "document.querySelector('#registro').textContent.includes('Modelo cambiado a ModeloLLM')")
        clic_triple(page)
        poner(page, "#maxtokens", 640)
        esperar(page, "document.getElementById('admin-estado').textContent.includes('640 tokens')")
        poner(page, "#esfuerzo", "low")
        esperar(page, "document.getElementById('admin-estado').textContent.includes('razonamiento low')")
        escribir(page, "hola")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Hola'")
        envio = cliente.llamadas[0]["json"]
        assert envio["max_tokens"] == 640 and envio["reasoning_effort"] == "low" and envio["include_reasoning"] is False
        poner(page, "#esfuerzo", "")
        esperar(page, "document.getElementById('admin-estado').textContent.includes('sin enviar')")
        assert errores == []


def test_valor_invalido_en_admin_muestra_el_error_del_servidor():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("x")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        clic_triple(page)
        poner(page, "#maxtokens", 5)
        esperar(page, "document.getElementById('admin-estado').textContent.includes('max_tokens debe ser')")
        assert app._ajustes["max_tokens"] == 150


def test_sin_clave_el_admin_se_abre_pero_esta_deshabilitado():
    with pagina() as (page, app, errores):
        clic_triple(page)
        page.wait_for_selector("#admin", state="visible", timeout=ESPERA)
        assert page.is_disabled("#temperatura") and page.is_disabled("#maxtokens") and page.is_disabled("#esfuerzo")
        assert "Sin clave" in page.inner_text("#admin-estado") and errores == []


# ---------- /presentate ----------
def test_presentate_en_la_web_envia_el_prompt_pero_muestra_el_comando():
    fabrica, cliente = con_llm(RespuestaStream(lineas=sse("Oíd, ", "viajeros de la tarde.")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        page.select_option("#modelo", "llm")
        esperar(page, "document.querySelector('#registro').textContent.includes('Modelo cambiado a ModeloLLM')")
        escribir(page, "/presentate")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Oíd, viajeros de la tarde.'")
        assert page.inner_text("#registro .msg.usuario .texto") == "/presentate"
        assert cliente.llamadas[0]["json"]["messages"] == [{"role": "user", "content": PROMPT_PRESENTACION}]
        assert errores == []


def test_presentate_con_reglas_avisa_que_es_del_mago():
    fabrica, cliente = con_llm(RespuestaStream(lineas=sse("x")))
    with pagina(fabrica=fabrica) as (page, app, errores):
        escribir(page, "/presentate")
        esperar(page, "document.querySelector('#registro').textContent.includes('/presentate es del mago')")
        assert cliente.llamadas == [] and page.is_enabled("#entrada") and errores == []


# ---------- voz del mago ----------
def test_el_mago_habla_con_voz_grave_y_lenta_por_frases_y_el_avatar_habla_mientras_suena():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("Salve, viajero. ", "Soy NEXO.")))
    with pagina(fabrica=fabrica, init_script=VOZ_FALSA) as (page, app, errores):
        assert page.is_hidden("#voz")                                    # con el robot no hay botón de voz
        page.select_option("#modelo", "llm")
        page.wait_for_selector("#voz", state="visible", timeout=ESPERA)
        escribir(page, "hola")
        esperar(page, "window.__voz.length === 2")
        dichas = page.evaluate("window.__voz")
        assert [d["texto"] for d in dichas] == ["Salve, viajero.", "Soy NEXO."]
        assert all(d["pitch"] < 0.5 and d["rate"] < 1 and d["lang"] == "es-ES" and d["voz"] == "Microsoft Pablo" for d in dichas)
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Salve, viajero. Soy NEXO.'")
        assert estado_robot(page) == "hablando"                          # el texto ya está escrito pero la voz sigue sonando
        page.wait_for_selector('#avatar[data-estado="reposo"]', timeout=ESPERA)
        assert errores == []


def test_el_boton_silencia_la_voz_y_se_recuerda():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("Uno.")), RespuestaStream(lineas=sse("Dos.")))
    with pagina(fabrica=fabrica, init_script=VOZ_FALSA) as (page, app, errores):
        page.select_option("#modelo", "llm")
        page.wait_for_selector("#voz", state="visible", timeout=ESPERA)
        assert page.inner_text("#voz") == "🔊 Voz del mago: sí"
        page.click("#voz")
        assert page.inner_text("#voz") == "🔊 Voz del mago: no" and page.get_attribute("#voz", "aria-pressed") == "false"
        escribir(page, "hola")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Uno.'")
        page.wait_for_timeout(300)
        assert page.evaluate("window.__voz.length") == 0
        assert page.evaluate("localStorage.getItem('nexo.voz')") == "no"
        assert errores == []


def test_con_reglas_o_eco_no_se_habla_y_cambiar_de_modelo_calla_la_voz():
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("Largo discurso.")))
    with pagina(fabrica=fabrica, init_script=VOZ_FALSA) as (page, app, errores):
        escribir(page, "hola")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent.length > 0")
        page.wait_for_timeout(200)
        assert page.evaluate("window.__voz.length") == 0                 # reglas: sin voz
        page.select_option("#modelo", "llm")
        page.wait_for_selector("#voz", state="visible", timeout=ESPERA)
        escribir(page, "otra")
        esperar(page, "window.__voz.length === 1")
        antes = page.evaluate("window.__cancelaciones")
        page.select_option("#modelo", "eco")
        page.wait_for_selector('#avatar[data-modelo="eco"]', timeout=ESPERA)
        assert page.evaluate("window.__cancelaciones") > antes and page.is_hidden("#voz")
        assert errores == []


def test_sin_sintesis_de_voz_el_boton_no_aparece_y_nada_falla():
    sin_voz = "delete window.SpeechSynthesisUtterance; Object.defineProperty(window, 'speechSynthesis', {value: undefined, configurable: true});"
    fabrica, _ = con_llm(RespuestaStream(lineas=sse("Hola.")))
    with pagina(fabrica=fabrica, init_script=sin_voz) as (page, app, errores):
        page.select_option("#modelo", "llm")
        page.wait_for_selector('#avatar[data-modelo="llm"]', timeout=ESPERA)
        escribir(page, "hola")
        esperar(page, "document.querySelector('#registro .msg.bot .texto')?.textContent === 'Hola.'")
        assert page.is_hidden("#voz") and errores == []
