import verificar
from verificar import AVISO, ERROR, OK


def test_python_nuevo_y_viejo():
    assert verificar.comprobar_python((3, 12, 1))[0] == OK
    assert verificar.comprobar_python((3, 10, 0))[0] == OK
    estado, texto = verificar.comprobar_python((3, 9, 7))
    assert estado == ERROR and "3.10" in texto


def test_paquete_presente_y_ausente():
    assert verificar.comprobar_paquete("os", "os")[0] == OK
    estado, texto = verificar.comprobar_paquete("paquete_que_no_existe_xyz", "paquete-xyz")
    assert estado == ERROR and "pip install paquete-xyz" in texto
    assert verificar.comprobar_paquete("paquete_que_no_existe_xyz", "paquete-xyz", obligatorio=False)[0] == AVISO


def test_gitignore(tmp_path):
    assert verificar.comprobar_gitignore(tmp_path)[0] == ERROR           # no existe
    (tmp_path / ".gitignore").write_text("__pycache__/\n.env\n", encoding="utf-8")
    assert verificar.comprobar_gitignore(tmp_path)[0] == OK
    (tmp_path / ".gitignore").write_text(".env.example\n", encoding="utf-8")
    assert verificar.comprobar_gitignore(tmp_path)[0] == ERROR           # ".env.example" no cuenta


def test_el_gitignore_real_del_proyecto_es_correcto():
    assert verificar.comprobar_gitignore()[0] == OK


def test_main_devuelve_0_sin_errores_y_1_con_errores(monkeypatch, capsys):
    bien = (OK, "bien")
    for nombre in ("comprobar_python", "comprobar_tkinter", "comprobar_gitignore", "comprobar_clave"):
        monkeypatch.setattr(verificar, nombre, lambda *a, **k: bien)
    monkeypatch.setattr(verificar, "comprobar_paquete", lambda *a, **k: bien)
    assert verificar.main([]) == 0
    assert "Todo listo" in capsys.readouterr().out
    monkeypatch.setattr(verificar, "comprobar_tkinter", lambda *a, **k: (ERROR, "mal"))
    assert verificar.main([]) == 1


def test_pistas_segun_el_codigo_http():
    from dominio.excepciones import ErrorProveedor
    assert "console.groq.com/keys" in verificar.pista_para(ErrorProveedor("x", 401))
    assert "openai/gpt-oss-120b" in verificar.pista_para(ErrorProveedor("x", 404))
    assert "LLM_MAX_TOKENS" in verificar.pista_para(ErrorProveedor("x", 413))
    assert "Límite" in verificar.pista_para(ErrorProveedor("x", 429))
    assert "temporal" in verificar.pista_para(ErrorProveedor("x", 503))
    assert "conexión" in verificar.pista_para(ErrorProveedor("x"))
    assert verificar.pista_para(ErrorProveedor("x", 418)) == ""


def test_comprobar_clave_distingue_falta_de_valor_invalido(monkeypatch):
    import configuracion
    monkeypatch.setattr(configuracion, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    assert verificar.comprobar_clave()[0] == AVISO
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_MAX_TOKENS", "abc")
    estado, texto = verificar.comprobar_clave()
    assert estado == ERROR and "LLM_MAX_TOKENS" in texto
    monkeypatch.setenv("LLM_MAX_TOKENS", "800")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    estado, texto = verificar.comprobar_clave()
    assert estado == OK and "800" in texto and "gsk_1234567890abcd" not in texto


def test_comprobar_llm_usa_los_ajustes_y_da_pista(monkeypatch):
    import configuracion
    from dominio import modelos
    from dominio.excepciones import ErrorProveedor
    monkeypatch.setattr(configuracion, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    monkeypatch.setenv("LLM_MAX_TOKENS", "300")
    monkeypatch.setenv("LLM_REASONING_EFFORT", "low")
    vistos = {}

    def responder_falso(self, conversacion, herramientas):
        vistos["max"], vistos["esfuerzo"] = self.max_tokens, self.reasoning_effort
        raise ErrorProveedor("La API respondió con el código 401: clave", 401)

    monkeypatch.setattr(modelos.ModeloLLM, "responder", responder_falso)
    estado, texto = verificar.comprobar_llm()
    assert estado == ERROR and "console.groq.com/keys" in texto
    assert vistos == {"max": 300, "esfuerzo": "low"}


def test_comprobar_skills_del_proyecto_y_casos_raros(tmp_path):
    estado, texto = verificar.comprobar_skills()
    assert estado == OK and "explicar_facil" in texto
    assert verificar.comprobar_skills(tmp_path)[0] == AVISO            # carpeta sin skills
    (tmp_path / "rota.md").write_text("sin cabecera", encoding="utf-8")
    estado, texto = verificar.comprobar_skills(tmp_path)
    assert estado == AVISO and "rota.md" in texto


def _preparar_llm(monkeypatch, **env):
    import configuracion
    monkeypatch.setattr(configuracion, "load_dotenv", lambda *a, **k: None)
    monkeypatch.setenv("LLM_API_KEY", "gsk_1234567890abcd")
    for clave, valor in env.items():
        monkeypatch.setenv(clave, valor)


def test_prueba_de_herramientas_ok_si_el_modelo_pide_la_calculadora(monkeypatch):
    from dominio import modelos
    _preparar_llm(monkeypatch)
    enviado = {}

    def responder_falso(self, conversacion, herramientas):
        enviado["herramientas"] = [h.nombre for h in herramientas]
        enviado["sistema"] = self.instrucciones
        return modelos.Respuesta(herramienta="calculadora", argumentos={"a": 123, "b": 45, "operacion": "*"})

    monkeypatch.setattr(modelos.ModeloLLM, "responder", responder_falso)
    estado, texto = verificar.comprobar_herramientas_llm()
    assert estado == OK and "calculadora" in texto
    assert enviado["herramientas"] == ["calculadora"] and "NEXO" in enviado["sistema"]


def test_prueba_de_herramientas_avisa_si_responde_sin_usarlas(monkeypatch):
    from dominio import modelos
    _preparar_llm(monkeypatch)
    monkeypatch.setattr(modelos.ModeloLLM, "responder", lambda self, c, h: modelos.Respuesta(texto="5535"))
    estado, texto = verificar.comprobar_herramientas_llm()
    assert estado == AVISO and "LLM_HERRAMIENTAS=no" in texto


def test_prueba_de_herramientas_da_pista_si_falla_la_api(monkeypatch):
    from dominio import modelos
    from dominio.excepciones import ErrorProveedor
    _preparar_llm(monkeypatch)

    def falla(self, c, h):
        raise ErrorProveedor("La API respondió con el código 401: clave", 401)

    monkeypatch.setattr(modelos.ModeloLLM, "responder", falla)
    estado, texto = verificar.comprobar_herramientas_llm()
    assert estado == ERROR and "console.groq.com/keys" in texto


def test_prueba_de_herramientas_se_salta_si_estan_desactivadas(monkeypatch):
    _preparar_llm(monkeypatch, LLM_HERRAMIENTAS="no")
    estado, texto = verificar.comprobar_herramientas_llm()
    assert estado == AVISO and "no se prueba" in texto
