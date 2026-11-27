from tenacity import wait_none

from dominio.excepciones import ErrorPersistencia
from dominio.herramientas import BuscadorFAQ, Calculadora, ConversorMoneda
from dominio.modelos import ModeloLLM, ModeloReglas
from persistencia.registro_uso_llm import RegistroUsoLLM
from presentacion.chat_consola import ChatConsola
from servicios.agente import Agente
from tests.dominio.test_streaming import ClienteStream, RespuestaStream, sse


def chat(entradas, *pasos, registro_llm=None, con_llm=True, registro_modelo=None):
    """Chat con un ModeloLLM falso por dentro. Devuelve (transcripción, cliente)."""
    cola, trozos, cliente = iter(entradas), [], ClienteStream(*pasos)

    def entrada(_):
        try:
            return next(cola)
        except StopIteration:
            raise EOFError

    def fabrica(al_fragmento, al_reintentar):
        return ModeloLLM("sk-secreta-1234", "https://api.test", "gpt-test", cliente=cliente,
                         espera=wait_none(), al_fragmento=al_fragmento, al_reintentar=al_reintentar,
                         registro_uso=registro_modelo)

    agente = Agente(ModeloReglas(), [Calculadora(), ConversorMoneda(), BuscadorFAQ()])
    ChatConsola(agente, entrada=entrada, salida=lambda t: trozos.append(t + "\n"), escribir=trozos.append,
                modelo_llm=fabrica if con_llm else None, registro_llm=registro_llm).iniciar()
    return "".join(trozos), cliente


def test_respuesta_en_streaming_sin_duplicar_el_texto():
    texto, _ = chat(["/modelo llm", "hola", "/salir"], RespuestaStream(lineas=sse("Hola, ", "soy ", "NEXO")))
    assert "✔ Modelo cambiado a ModeloLLM" in texto
    assert "NEXO > Hola, soy NEXO\n" in texto
    assert texto.count("Hola, soy NEXO") == 1           # no se repite la respuesta final
    assert "🧮 12 tokens de entrada + 3 de salida" in texto


def test_sin_clave_el_comando_explica_que_falta():
    texto, cliente = chat(["/modelo llm", "hola", "/salir"], con_llm=False)
    assert "⚠ El modelo llm no está disponible" in texto and "LLM_API_KEY" in texto
    assert "NEXO > ¡Hola!" in texto and cliente.llamadas == []   # sigue con ModeloReglas


def test_los_otros_modelos_siguen_funcionando_y_se_puede_volver():
    texto, _ = chat(["/modelo llm", "/modelo reglas", "hola", "/salir"], RespuestaStream(lineas=sse("x")))
    assert "✔ Modelo cambiado a ModeloReglas" in texto and "NEXO > ¡Hola!" in texto
    assert "🧮" not in texto


def test_reintento_se_avisa_antes_de_escribir_la_respuesta():
    texto, cliente = chat(["/modelo llm", "hola", "/salir"],
                          RespuestaStream(status=429, texto="límite"), RespuestaStream(lineas=sse("listo")))
    assert "⏳ Fallo temporal" in texto and "429" in texto
    assert texto.index("⏳") < texto.index("NEXO > listo") and len(cliente.llamadas) == 2


def test_corte_a_mitad_deja_la_linea_cerrada_y_muestra_el_error():
    corte = RespuestaStream(lineas=['data: {"choices":[{"delta":{"content":"Hola mun"}}]}'],
                            error_al_final=TimeoutError("lento"))
    texto, _ = chat(["/modelo llm", "hola", "otra", "/salir"], corte)
    assert "NEXO > Hola mun\n⚠ " in texto             # el aviso empieza en línea nueva
    assert "👋" in texto                               # el chat sigue vivo


def test_error_401_se_muestra_sin_cerrar_el_chat():
    texto, _ = chat(["/modelo llm", "hola", "/salir"], RespuestaStream(status=401, texto="clave mala"))
    assert "⚠ La API respondió con el código 401" in texto and "sk-secreta" not in texto and "👋" in texto


def test_stats_incluye_el_resumen_del_llm(tmp_path):
    registro = RegistroUsoLLM(tmp_path / "uso_llm.csv")
    texto, _ = chat(["/modelo llm", "hola", "/stats", "/salir"], RespuestaStream(lineas=sse("a b")),
                    registro_llm=registro, registro_modelo=registro)
    assert "🧠 LLM: 1 peticiones · 12 tokens de entrada · 3 de salida · coste 0.000024 EUR" in texto


def test_aviso_si_no_se_pudo_registrar_el_uso():
    class RegistroRoto:
        def registrar(self, *a):
            raise ErrorPersistencia("disco lleno")
    texto, _ = chat(["/modelo llm", "hola", "/salir"], RespuestaStream(lineas=sse("ok")),
                    registro_modelo=RegistroRoto())
    assert "NEXO > ok" in texto and "⚠ No se pudo registrar el uso: disco lleno" in texto


# ---------- /presentate ----------
def test_presentate_con_llm_pide_la_presentacion_al_estilo_tolkien():
    from servicios.comandos_llm import PROMPT_PRESENTACION
    texto, cliente = chat(["/modelo llm", "/presentate", "/salir"], RespuestaStream(lineas=sse("Oíd, ", "viajeros")))
    assert "NEXO > Oíd, viajeros\n" in texto
    assert cliente.llamadas[0]["json"]["messages"] == [{"role": "user", "content": PROMPT_PRESENTACION}]


def test_presentate_tambien_con_tilde():
    texto, cliente = chat(["/modelo llm", "/preséntate", "/salir"], RespuestaStream(lineas=sse("ok")))
    assert len(cliente.llamadas) == 1


def test_presentate_sin_llm_avisa_sin_llamar_a_nadie():
    from servicios.comandos_llm import AVISO_SOLO_LLM
    texto, cliente = chat(["/presentate", "/salir"], RespuestaStream(lineas=sse("no debe usarse")))
    assert AVISO_SOLO_LLM in texto and cliente.llamadas == []


# ---------- /skills ----------

def _consola_con_skills(skills):
    salida = []
    from presentacion.chat_consola import ChatConsola
    from tests.ayudantes import crear_agente
    consola = ChatConsola(crear_agente(), entrada=iter(["/skills"]).__next__, salida=salida.append, skills=skills)
    consola._ejecutar_comando("/skills")
    return "\n".join(salida)


def test_comando_skills_lista_las_skills():
    from dominio.skills import CatalogoSkills, Skill
    texto = _consola_con_skills(CatalogoSkills([Skill("explicar_facil", "Explica fácil", "x")]))
    assert "explicar_facil" in texto and "Explica fácil" in texto


def test_comando_skills_sin_skills_explica_que_hacer():
    assert "skills/" in _consola_con_skills(None)
