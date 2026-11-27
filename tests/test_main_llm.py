import configuracion
import main
from dominio.modelos import ModeloLLM
from persistencia.registro_uso_llm import RegistroUsoLLM


def sin_dotenv(monkeypatch):
    monkeypatch.setattr(configuracion, "load_dotenv", lambda *a, **k: None)


def test_sin_clave_no_hay_fabrica(monkeypatch):
    sin_dotenv(monkeypatch)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert main.crear_fabrica_llm(None) is None
    assert main.crear_registro_llm("x.csv").moneda == "EUR"  # sin .env: tarifa por defecto


def test_con_clave_la_fabrica_crea_un_modelo_llm_con_streaming_y_registro(monkeypatch, tmp_path):
    sin_dotenv(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "sk-1234567890abcd")
    registro = RegistroUsoLLM(tmp_path / "u.csv")
    fabrica = main.crear_fabrica_llm(registro)
    modelo = fabrica(lambda t: None, lambda n, e: None)
    assert isinstance(modelo, ModeloLLM) and modelo.nombre == "llm"
    assert modelo._registro_uso is registro and modelo._al_fragmento is not None


def test_la_fabrica_aplica_los_ajustes_del_env(monkeypatch, tmp_path):
    sin_dotenv(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_MAX_TOKENS", "512")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    monkeypatch.setenv("LLM_MONEDA", "USD")
    monkeypatch.setenv("LLM_PRECIO_SALIDA_1K", "0.0006")
    modelo = main.crear_fabrica_llm(main.crear_registro_llm(tmp_path / "u.csv"))(None, None)
    assert modelo.modelo_api == "openai/gpt-oss-120b" and modelo.max_tokens == 512
    assert modelo.reasoning_effort == "low" and modelo.campo_limite == "max_completion_tokens"
    assert main.crear_registro_llm(tmp_path / "u.csv").moneda == "USD"


def test_un_valor_invalido_en_env_no_se_silencia(monkeypatch):
    import pytest
    from dominio.excepciones import ErrorConfiguracion
    sin_dotenv(monkeypatch)
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_MAX_TOKENS", "muchos")
    with pytest.raises(ErrorConfiguracion):
        main.crear_fabrica_llm(None)
