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
                                   "campo_limite": "max_completion_tokens"}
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
