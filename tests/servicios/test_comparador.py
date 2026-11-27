from dominio.excepciones import ErrorProveedor
from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda
from dominio.modelos import Modelo, ModeloEco, ModeloReglas, Respuesta
from dominio.uso import UsoLLM
from servicios.agente import Agente
from servicios.comparador import Comparador

HERRAMIENTAS = [Calculadora(), ConversorMoneda(), BuscadorFAQ()]


class ModeloFalso(Modelo):
    """Falla en la pregunta 2 (índice 1) y en el resto informa de tokens."""

    def __init__(self):
        super().__init__("falso")
        self.llamadas, self.ultimo_uso = 0, None

    def responder(self, conversacion, herramientas):
        self.llamadas += 1
        self.ultimo_uso = None
        if self.llamadas == 2:
            raise ErrorProveedor("API caída", 500)
        self.ultimo_uso = UsoLLM(10 + self.llamadas, 5)
        return Respuesta(texto=f"respuesta {self.llamadas}")


def test_hay_10_preguntas_por_defecto():
    assert len(Comparador.PREGUNTAS) == 10 and len(set(Comparador.PREGUNTAS)) == 10


def test_guarda_una_respuesta_por_pregunta_y_modelo_en_listas():
    comp = Comparador({"reglas": Agente(ModeloReglas(), HERRAMIENTAS), "eco": Agente(ModeloEco(), HERRAMIENTAS)})
    preguntas, res = comp.ejecutar()
    for nombre in ("reglas", "eco"):
        for clave in ("respuestas", "milisegundos", "errores", "tokens_entrada", "tokens_salida"):
            assert isinstance(res[nombre][clave], list) and len(res[nombre][clave]) == 10
    assert res["reglas"]["respuestas"][1].startswith("El resultado es 12 * 8 = 96")
    assert res["eco"]["respuestas"][0] == "Has dicho: Hola, ¿quién eres?"
    assert all(t is None for t in res["reglas"]["tokens_salida"])      # las reglas no gastan tokens


def test_un_error_de_un_modelo_no_corta_la_comparacion():
    _, res = Comparador({"falso": Agente(ModeloFalso(), HERRAMIENTAS)}).ejecutar(["a", "b", "c"])
    d = res["falso"]
    assert d["errores"] == [False, True, False]
    assert d["respuestas"][1].startswith("ERROR: API caída") and d["respuestas"][2] == "respuesta 3"
    assert d["tokens_entrada"] == [11, None, 13]                       # no hereda el uso de la anterior


def test_cada_pregunta_empieza_en_conversacion_nueva():
    agente = Agente(ModeloEco(), HERRAMIENTAS)
    Comparador({"eco": agente}).ejecutar(["uno", "dos"])
    assert len(agente.conversacion) == 2                                # solo la última pregunta y su respuesta


def test_preguntas_personalizadas_y_tiempos_validos():
    preguntas, res = Comparador({"eco": Agente(ModeloEco(), HERRAMIENTAS)}).ejecutar(["x"])
    assert preguntas == ["x"] and res["eco"]["milisegundos"][0] >= 0
