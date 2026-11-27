import pytest

import configuracion
from configuracion import Configuracion
from dominio.excepciones import ErrorAgente, ErrorConfiguracion, FaltaClave


@pytest.fixture(autouse=True)
def sin_dotenv(monkeypatch):
    # Evita que un .env real del proyecto interfiera con las pruebas.
    monkeypatch.setattr(configuracion, "load_dotenv", lambda *a, **k: None)
    for var in ("LLM_API_KEY", "LLM_API_URL", "LLM_MODELO", "LLM_MAX_TOKENS", "LLM_REASONING_EFFORT",
                "LLM_CAMPO_LIMITE", "LLM_PRECIO_ENTRADA_1K", "LLM_PRECIO_SALIDA_1K", "LLM_MONEDA"):
        monkeypatch.delenv(var, raising=False)


def test_falta_clave_lanza_error():
    with pytest.raises(ErrorConfiguracion):
        Configuracion.cargar()


def test_clave_de_ejemplo_se_rechaza(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "pon_aqui_tu_clave")
    with pytest.raises(ErrorConfiguracion):
        Configuracion.cargar()


def test_carga_correcta_con_valores_por_defecto(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-1234567890abcd")
    c = Configuracion.cargar()
    assert c.modelo == "openai/gpt-oss-120b"
    assert c.url == "https://api.groq.com/openai/v1/chat/completions"
    assert c.max_tokens == 1024 and c.reasoning_effort is None
    assert c.campo_limite == "max_completion_tokens"


def test_clave_enmascarada_no_la_revela(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "sk-1234567890abcd")
    assert "1234567890" not in Configuracion.cargar().clave_enmascarada()


def test_error_configuracion_es_error_agente():
    assert issubclass(ErrorConfiguracion, ErrorAgente)


def test_sin_clave_es_falta_clave_y_clave_corta_no():
    with pytest.raises(FaltaClave):
        Configuracion.cargar()
    import os
    os.environ["LLM_API_KEY"] = "corta"
    try:
        with pytest.raises(ErrorConfiguracion) as info:
            Configuracion.cargar()
        assert not isinstance(info.value, FaltaClave)
    finally:
        del os.environ["LLM_API_KEY"]


def test_ajustes_opcionales_del_env(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_MAX_TOKENS", "2048")
    monkeypatch.setenv("LLM_REASONING_EFFORT", " Medium ")
    monkeypatch.setenv("LLM_PRECIO_ENTRADA_1K", "0,00015")
    monkeypatch.setenv("LLM_PRECIO_SALIDA_1K", "0.0006")
    monkeypatch.setenv("LLM_MONEDA", "usd")
    c = Configuracion.cargar()
    assert c.max_tokens == 2048 and c.reasoning_effort == "medium"
    assert c.opciones_modelo() == {"max_tokens": 2048, "reasoning_effort": "medium",
                                   "campo_limite": "max_completion_tokens", "usar_herramientas": True}
    t = c.tarifa()
    assert (t.precio_entrada_1k, t.precio_salida_1k, t.moneda) == (0.00015, 0.0006, "USD")


def test_sin_precios_la_tarifa_es_la_de_la_guia(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    t = Configuracion.cargar().tarifa()
    assert (t.precio_entrada_1k, t.precio_salida_1k, t.moneda) == (0.0, 0.008, "EUR")


def test_valores_vacios_se_tratan_como_no_indicados(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    for var in ("LLM_MAX_TOKENS", "LLM_REASONING_EFFORT", "LLM_API_URL", "LLM_MODELO"):
        monkeypatch.setenv(var, "  ")
    c = Configuracion.cargar()
    assert c.max_tokens == 1024 and c.reasoning_effort is None and c.modelo == "openai/gpt-oss-120b"


@pytest.mark.parametrize("variable,valor", [
    ("LLM_MAX_TOKENS", "abc"), ("LLM_MAX_TOKENS", "0"), ("LLM_MAX_TOKENS", "-5"), ("LLM_MAX_TOKENS", "10.5"),
    ("LLM_REASONING_EFFORT", "extremo"), ("LLM_CAMPO_LIMITE", "limite"),
    ("LLM_PRECIO_SALIDA_1K", "barato"), ("LLM_PRECIO_ENTRADA_1K", "-1"),
])
def test_valores_invalidos_se_rechazan_con_el_nombre_de_la_variable(monkeypatch, variable, valor):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv(variable, valor)
    with pytest.raises(ErrorConfiguracion) as info:
        Configuracion.cargar()
    assert variable in str(info.value)


def test_llm_herramientas_por_defecto_si(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.delenv("LLM_HERRAMIENTAS", raising=False)
    assert Configuracion.cargar().herramientas is True


@pytest.mark.parametrize("valor,esperado", [("si", True), ("Sí", True), ("true", True), ("1", True), ("", True),
                                            ("no", False), ("NO", False), ("false", False), ("0", False)])
def test_llm_herramientas_acepta_si_o_no(monkeypatch, valor, esperado):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_HERRAMIENTAS", valor)
    assert Configuracion.cargar().herramientas is esperado


def test_llm_herramientas_invalido_da_error_claro(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_HERRAMIENTAS", "quizas")
    with pytest.raises(ErrorConfiguracion, match="LLM_HERRAMIENTAS"):
        Configuracion.cargar()


def test_limite_de_conversacion_por_defecto_y_configurable(monkeypatch):
    monkeypatch.delenv("NEXO_LIMITE_CONVERSACION", raising=False)
    assert configuracion.limite_conversacion() == 2000
    monkeypatch.setenv("NEXO_LIMITE_CONVERSACION", " 800 ")
    assert configuracion.limite_conversacion() == 800
    monkeypatch.setenv("NEXO_LIMITE_CONVERSACION", "")
    assert configuracion.limite_conversacion() == 2000


@pytest.mark.parametrize("valor", ["mucho", "12.5", "99", "-5"])
def test_limite_de_conversacion_invalido(monkeypatch, valor):
    monkeypatch.setenv("NEXO_LIMITE_CONVERSACION", valor)
    with pytest.raises(ErrorConfiguracion, match="NEXO_LIMITE_CONVERSACION"):
        configuracion.limite_conversacion()
