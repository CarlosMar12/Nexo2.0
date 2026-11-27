"""El modelo llm usa herramientas y skills a través del servidor web (HTTP real, LLM simulado, sin internet)."""
from datetime import datetime

from tenacity import wait_none

from dominio.herramientas import Calculadora, Reloj
from dominio.modelos import ModeloLLM
from dominio.skills import CatalogoSkills, Skill, UsarSkill
from servicios.agente import Agente
from servicios.instrucciones import construir_instrucciones
from tests.dominio.test_llm_herramientas import delta_llamada
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse
from tests.presentacion.test_servidor_web import eventos_de, json_de, servidor

CATALOGO = CatalogoSkills([Skill("explicar_facil", "Explica fácil", "Usa una analogía.")])
HORA = datetime(2026, 11, 27, 20, 45)


def montar(*pasos):
    cliente = ClienteStream(*pasos)

    def fabrica(al_fragmento, al_reintentar):
        return ModeloLLM("gsk_secreta-1234", "https://api.test", "gpt-test", cliente=cliente, espera=wait_none(),
                         al_fragmento=al_fragmento, al_reintentar=al_reintentar,
                         instrucciones=construir_instrucciones(CATALOGO))
    from dominio.modelos import ModeloReglas
    agente = Agente(ModeloReglas(), [Calculadora(), Reloj(ahora=lambda: HORA), UsarSkill(CATALOGO)], max_iteraciones=6)
    return agente, fabrica, cliente


def pide(nombre, argumentos, identificador):
    return RespuestaStream(lineas=delta_llamada(
        {"index": 0, "id": identificador, "type": "function", "function": {"name": nombre, "arguments": argumentos}}))


def test_el_llm_pregunta_la_hora_al_reloj_y_la_web_muestra_la_herramienta():
    agente, fabrica, cliente = montar(pide("reloj", "{}", "c1"), RespuestaStream(lineas=sse("Son las 20:45, viernes.")))
    with servidor(agente, fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        eventos = eventos_de(app, "¿qué hora es?")
    assert "".join(e["texto"] for e in eventos if e["tipo"] == "trozo") == "Son las 20:45, viernes."
    assert {"tipo": "herramienta", "nombre": "reloj", "argumentos": {}} in eventos
    assert any(e["tipo"] == "fin" for e in eventos)
    # el resultado real del reloj llegó al modelo en la segunda petición
    segunda = cliente.llamadas[1]["json"]["messages"]
    assert segunda[-1]["role"] == "tool" and "Son las 20:45 del viernes 27 de noviembre de 2026" in segunda[-1]["content"]


def test_el_llm_carga_una_skill_y_la_conversacion_sigue_funcionando():
    agente, fabrica, cliente = montar(pide("usar_skill", '{"nombre": "explicar_facil"}', "s1"),
                                      RespuestaStream(lineas=sse("Imagina un cartero...")))
    with servidor(agente, fabrica) as app:
        json_de(app, "POST", "/api/modelo", {"nombre": "llm"})
        eventos = eventos_de(app, "explícame qué es una API")
    assert any(e["tipo"] == "herramienta" and e["nombre"] == "usar_skill" for e in eventos)
    primera, segunda = cliente.llamadas[0]["json"], cliente.llamadas[1]["json"]
    assert "explicar_facil: Explica fácil" in primera["messages"][0]["content"]   # catálogo en el mensaje de sistema
    assert "Usa una analogía." in segunda["messages"][-1]["content"]              # instrucciones cargadas bajo demanda
    assert "Usa una analogía." not in primera["messages"][0]["content"]
    assert [t["function"]["name"] for t in primera["tools"]] == ["calculadora", "reloj", "usar_skill"]


def test_el_modelo_reglas_sigue_atendiendo_la_hora_sin_llm():
    agente, fabrica, _ = montar(RespuestaStream(lineas=sse("x")))
    with servidor(agente, fabrica) as app:
        eventos = eventos_de(app, "qué hora es")
    assert "".join(e.get("texto", "") for e in eventos if e["tipo"] == "trozo") == "Son las 20:45 del viernes 27 de noviembre de 2026."
