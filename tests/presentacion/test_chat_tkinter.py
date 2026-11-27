"""Pruebas de VentanaChat con un tkinter falso (no abren ventanas ni necesitan pantalla)."""
import importlib
import sys
import threading
from unittest.mock import MagicMock, patch

from tenacity import wait_none

from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda
from dominio.modelos import Modelo, ModeloEco, ModeloLLM, ModeloReglas, Respuesta
from persistencia.registro_uso_llm import RegistroUsoLLM
from servicios.agente import Agente
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse


def cargar_modulo():
    """Importa presentacion.chat_tkinter con tkinter sustituido por mocks (cada widget es un mock distinto)."""
    falso = MagicMock()
    for nombre in ("Frame", "Canvas", "Label", "Button", "Text", "Entry"):
        getattr(falso, nombre).side_effect = lambda *a, **k: MagicMock()
    falso.ttk.Combobox.side_effect = lambda *a, **k: MagicMock()
    falso.ttk.Scrollbar.side_effect = lambda *a, **k: MagicMock()
    with patch.dict(sys.modules, {"tkinter": falso, "tkinter.ttk": falso.ttk}):
        sys.modules.pop("presentacion.chat_tkinter", None)
        modulo = importlib.import_module("presentacion.chat_tkinter")
    sys.modules.pop("presentacion.chat_tkinter", None)
    return modulo


def agente(modelo=None):
    return Agente(modelo or ModeloReglas(), [Calculadora(), ConversorMoneda(), BuscadorFAQ()])


def ventana(ag=None, fabrica=None, registro=None):
    return cargar_modulo().VentanaChat(ag or agente(), modelo_llm=fabrica, registro_llm=registro, raiz=MagicMock())


def escribir_en(v, texto):
    v._entrada.get.return_value = texto
    v._enviar()


def bombear(v, maximo=2000):
    """Hace girar la ventana a mano (cola + fotogramas) hasta que se acaba el turno; devuelve los estados vistos."""
    estados = []
    for _ in range(maximo):
        v._atender_cola()
        v._fotograma()
        estados.append(v._maquina.estado)
        hilo_vivo = v._hilo is not None and v._hilo.is_alive()
        if not (v._maquina.ocupado or v._cierre_pendiente or not v._cola.empty() or hilo_vivo):
            break
    if v._hilo is not None:
        v._hilo.join(2)
    v._fotograma()                      # un fotograma más: el avatar nota que ya no hay nada que decir
    estados.append(v._maquina.estado)
    return estados


def pantalla(v):
    return "".join(c.args[1] for c in v._texto.insert.call_args_list)


def fabrica_con(*pasos, **kw):
    cliente = ClienteStream(*pasos)

    def fabrica(al_fragmento, al_reintentar):
        return ModeloLLM("sk-secreta-1234", "https://api.test", "gpt-test", cliente=cliente, espera=wait_none(),
                         al_fragmento=al_fragmento, al_reintentar=al_reintentar, **kw)
    return fabrica


class ModeloLento(Modelo):
    def __init__(self):
        super().__init__("lento")
        self.soltar = threading.Event()

    def responder(self, conversacion, herramientas):
        self.soltar.wait(5)
        return Respuesta(texto="Hola mundo")


def test_pregunta_con_herramienta_se_teclea_y_muestra_la_herramienta():
    v = ventana()
    escribir_en(v, "2 + 2")
    bombear(v)
    texto = pantalla(v)
    assert "tú: 2 + 2\n" in texto and "NEXO: El resultado es 2 + 2 = 4" in texto
    assert "🔧 calculadora(a=2, b=2, operacion='+')" in texto
    assert texto.index("tú: ") < texto.index("NEXO: ") < texto.index("🔧")
    v._entrada.configure.assert_called_with(state="normal")        # vuelve a poder escribir


def test_el_avatar_piensa_mientras_espera_habla_al_escribir_y_descansa_al_acabar():
    modelo = ModeloLento()
    v = ventana(agente(modelo))
    escribir_en(v, "hola")
    assert v._maquina.estado == "pensando"
    for _ in range(15):
        v._atender_cola()
        v._fotograma()
        assert v._maquina.estado == "pensando"
    assert v._lienzo.create_text.call_args.kwargs["text"].startswith("Pensando")   # lo que se ve en el avatar
    modelo.soltar.set()
    estados = bombear(v)
    assert "hablando" in estados and estados[-1] == "reposo"
    assert v._lienzo.create_text.call_args.kwargs["text"] == "Listo"
    assert estados.index("hablando") < len(estados) - 1
    assert "NEXO: Hola mundo" in pantalla(v)


def test_el_texto_sale_poco_a_poco_no_de_golpe():
    v = ventana()
    escribir_en(v, "hola")
    bombear(v)
    trozos = [c.args[1] for c in v._texto.insert.call_args_list if len(c.args) < 3 or c.args[2] is None]
    respuesta = [t for t in trozos if t not in ("\n",) and not t.startswith("hola")]
    assert len(respuesta) >= 10 and all(len(t) <= 2 for t in respuesta[:5])


def test_streaming_del_llm_con_tokens_y_sin_duplicar():
    ag = agente()
    v = ventana(ag, fabrica_con(RespuestaStream(lineas=sse("Hola, ", "soy ", "NEXO"))))
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    escribir_en(v, "hola")
    bombear(v)
    texto = pantalla(v)
    assert "✔ Modelo cambiado a ModeloLLM" in texto
    assert "NEXO: Hola, soy NEXO" in texto and texto.count("Hola, soy NEXO") == 1
    assert "🧮 12 tokens de entrada + 3 de salida" in texto


def test_el_resumen_del_llm_se_actualiza_en_el_lateral(tmp_path):
    registro = RegistroUsoLLM(tmp_path / "u.csv")
    v = ventana(agente(), fabrica_con(RespuestaStream(lineas=sse("ok")), registro_uso=registro), registro)
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    escribir_en(v, "hola")
    bombear(v)
    texto = v._lbl_uso.configure.call_args.kwargs["text"]
    assert "1 peticiones" in texto and "12 tokens de entrada" in texto and "EUR" in texto


def test_reintento_se_avisa_en_pantalla():
    v = ventana(agente(), fabrica_con(RespuestaStream(status=429, texto="límite"), RespuestaStream(lineas=sse("listo"))))
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    escribir_en(v, "hola")
    bombear(v)
    assert "⏳ Fallo temporal" in pantalla(v) and "NEXO: listo" in pantalla(v)


def test_error_de_la_api_se_muestra_y_desbloquea_sin_linea_de_nexo():
    v = ventana(agente(), fabrica_con(RespuestaStream(status=401, texto="clave mala")))
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    escribir_en(v, "hola")
    bombear(v)
    texto = pantalla(v)
    assert "⚠ La API respondió con el código 401" in texto and "NEXO: " not in texto and "sk-secreta" not in texto
    v._entrada.configure.assert_called_with(state="normal")
    assert not v._maquina.ocupado


def test_corte_a_mitad_enseña_lo_recibido_y_luego_el_error():
    corte = RespuestaStream(lineas=['data: {"choices":[{"delta":{"content":"Hola mun"}}]}'],
                            error_al_final=TimeoutError("lento"))
    v = ventana(agente(), fabrica_con(corte))
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    escribir_en(v, "hola")
    bombear(v)
    texto = pantalla(v)
    assert "NEXO: Hola mun\n" in texto and texto.index("Hola mun") < texto.index("⚠")
    assert not v._maquina.ocupado


def test_llm_sin_clave_avisa_y_deja_el_modelo_como_estaba():
    v = ventana(fabrica=None)
    v._selector.get.return_value = "llm"
    v._cambiar_modelo()
    assert "⚠ El modelo llm no está disponible" in pantalla(v)
    v._selector.set.assert_called_with("reglas")
    assert isinstance(v._agente.modelo, ModeloReglas)


def test_cambiar_a_eco():
    v = ventana()
    v._selector.get.return_value = "eco"
    v._cambiar_modelo()
    assert isinstance(v._agente.modelo, ModeloEco)


def test_mensaje_vacio_no_hace_nada():
    v = ventana()
    escribir_en(v, "   ")
    assert v._hilo is None and len(v._agente.conversacion) == 0 and pantalla(v).count("tú:") == 0


def test_no_se_puede_enviar_otra_pregunta_mientras_responde():
    modelo = ModeloLento()
    v = ventana(agente(modelo))
    escribir_en(v, "uno")
    primer_hilo = v._hilo
    escribir_en(v, "dos")
    assert v._hilo is primer_hilo and pantalla(v).count("tú:") == 1
    modelo.soltar.set()
    bombear(v)


def test_se_puede_hacer_una_segunda_pregunta_al_acabar():
    v = ventana()
    escribir_en(v, "hola")
    bombear(v)
    escribir_en(v, "3 * 4")
    bombear(v)
    assert "El resultado es 3 * 4 = 12" in pantalla(v) and pantalla(v).count("NEXO: ") == 2


def test_nueva_conversacion_limpia_pantalla_y_agente():
    v = ventana()
    escribir_en(v, "hola")
    bombear(v)
    v._nueva()
    v._texto.delete.assert_called_with("1.0", "end")
    assert len(v._agente.conversacion) == 0 and "✨ Nueva conversación" in pantalla(v)
