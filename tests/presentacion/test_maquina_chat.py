from presentacion.maquina_chat import HABLANDO, PENSANDO, REPOSO, MaquinaChat


def test_empieza_en_reposo_y_sin_nada_que_hacer():
    m = MaquinaChat()
    assert m.estado == REPOSO and not m.ocupado and m.avanzar() == "" and m.estado == REPOSO


def test_pensando_hasta_que_llega_el_primer_texto():
    m = MaquinaChat()
    m.iniciar_turno()
    assert m.estado == PENSANDO and m.ocupado
    for _ in range(5):
        assert m.avanzar() == "" and m.estado == PENSANDO
    m.recibir_texto("Hola")
    assert m.avanzar() == "Ho" and m.estado == HABLANDO


def test_efecto_maquina_de_escribir_dos_caracteres_por_fotograma():
    m = MaquinaChat()
    m.iniciar_turno()
    m.recibir_texto("Hola mundo")
    m.terminar_turno()
    partes = []
    while m.ocupado:
        partes.append(m.avanzar())
    assert partes == ["Ho", "la", " m", "un", "do"] and "".join(partes) == "Hola mundo"
    assert m.avanzar() == "" and m.estado == REPOSO


def test_si_el_streaming_se_pausa_sigue_hablando_y_no_vuelve_a_pensar():
    m = MaquinaChat()
    m.iniciar_turno()
    m.recibir_texto("Hi")
    m.avanzar()
    assert m.avanzar() == "" and m.estado == HABLANDO and m.ocupado   # el turno sigue abierto
    m.recibir_texto("!!")
    m.terminar_turno()
    assert m.avanzar() == "!!" and m.avanzar() == "" and m.estado == REPOSO


def test_con_mucho_texto_acelera_para_no_quedarse_atras():
    m = MaquinaChat()
    m.iniciar_turno()
    m.recibir_texto("x" * 3000)
    assert len(m.avanzar()) == 200
    m.terminar_turno()
    fotogramas = 1
    while m.ocupado:
        m.avanzar()
        fotogramas += 1
    assert fotogramas < 150


def test_no_se_pierde_ni_duplica_texto_con_trozos_irregulares():
    m = MaquinaChat()
    m.iniciar_turno()
    original = "".join(f"palabra{i} ¿qué tal? 😀 " for i in range(60))
    salida, i = [], 0
    while i < len(original):
        m.recibir_texto(original[i:i + 7])
        i += 7
        salida.append(m.avanzar())
    m.terminar_turno()
    while m.ocupado:
        salida.append(m.avanzar())
    assert "".join(salida) == original


def test_vaciar_devuelve_lo_pendiente_y_vuelve_a_reposo():
    m = MaquinaChat()
    m.iniciar_turno()
    m.recibir_texto("abcdef")
    m.avanzar()
    assert m.vaciar() == "cdef" and m.estado == REPOSO and not m.ocupado


def test_un_turno_nuevo_descarta_lo_anterior():
    m = MaquinaChat()
    m.iniciar_turno()
    m.recibir_texto("viejo")
    m.iniciar_turno()
    assert m.avanzar() == "" and m.estado == PENSANDO
