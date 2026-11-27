/* NEXO · interfaz web. Parte 1: lógica pura (se prueba con node). Parte 2: la aplicación en el navegador. */
(function (global) {
  'use strict';

  // ---------- Parte 1: lógica pura ----------

  // Devuelve [primeros n caracteres, resto] contando puntos de código Unicode (un emoji cuenta como 1).
  function tomar(texto, n) {
    let i = 0, cuenta = 0;
    while (i < texto.length && cuenta < n) {
      i += texto.codePointAt(i) > 0xFFFF ? 2 : 1;
      cuenta++;
    }
    return [texto.slice(0, i), texto.slice(i)];
  }

  function longitud(texto) {
    let c = 0;
    for (const _ of texto) { c++; }   // eslint-disable-line no-unused-vars
    return c;
  }

  // Estado del robot y efecto «máquina de escribir» (mismo comportamiento que presentacion/maquina_chat.py).
  class MaquinaChat {
    constructor(velocidad = 2) {
      this.velocidad = velocidad;
      this.estado = 'reposo';
      this.pendiente = '';
      this.turnoActivo = false;
      this.haHablado = false;
    }
    get ocupado() { return this.turnoActivo || this.pendiente.length > 0; }
    iniciarTurno() { this.pendiente = ''; this.turnoActivo = true; this.haHablado = false; this.estado = 'pensando'; }
    recibirTexto(texto) { this.pendiente += texto; }
    terminarTurno() { this.turnoActivo = false; }
    vaciar() {
      const resto = this.pendiente;
      this.pendiente = ''; this.turnoActivo = false; this.estado = 'reposo';
      return resto;
    }
    avanzar() {
      if (this.pendiente) {
        const n = Math.max(this.velocidad, Math.floor(longitud(this.pendiente) / 15));
        const [salida, resto] = tomar(this.pendiente, n);
        this.pendiente = resto; this.haHablado = true; this.estado = 'hablando';
        return salida;
      }
      if (!this.turnoActivo) { this.estado = 'reposo'; }
      else if (!this.haHablado) { this.estado = 'pensando'; }
      return '';
    }
  }

  // Separa un texto recibido por trozos en líneas completas (NDJSON) y lo que queda a medias.
  function separarLineas(buffer) {
    const partes = buffer.split('\n');
    const resto = partes.pop();
    return { lineas: partes.filter(function (l) { return l.trim() !== ''; }), resto: resto };
  }

  // --- el mago: blanco con temperatura 0, gris con temperatura 1 ---
  const MAGO_BLANCO = { tunica: [248, 248, 246], barba: [255, 255, 255], sombra: [216, 216, 212] };
  const MAGO_GRIS = { tunica: [128, 132, 140], barba: [201, 204, 210], sombra: [91, 95, 103] };

  function mezclar(a, b, t) {
    return '#' + a.map(function (v, i) {
      return Math.round(v + (b[i] - v) * t).toString(16).padStart(2, '0');
    }).join('');
  }

  // Colores (#rrggbb) del mago para una temperatura; fuera de 0..1 se recorta y un valor no numérico cuenta como 0.
  function colorMago(temperatura) {
    let t = Number(temperatura);
    if (!isFinite(t)) { t = 0; }
    t = Math.min(1, Math.max(0, t));
    return {
      tunica: mezclar(MAGO_BLANCO.tunica, MAGO_GRIS.tunica, t),
      barba: mezclar(MAGO_BLANCO.barba, MAGO_GRIS.barba, t),
      sombra: mezclar(MAGO_BLANCO.sombra, MAGO_GRIS.sombra, t)
    };
  }

  // Detecta N clics seguidos (cada uno a menos de `ventanaMs` del anterior). Con el N-ésimo devuelve true y se reinicia.
  class DetectorClics {
    constructor(n = 3, ventanaMs = 700) { this.n = n; this.ventanaMs = ventanaMs; this.cuenta = 0; this.ultimo = null; }
    registrar(ahoraMs) {
      this.cuenta = (this.ultimo !== null && ahoraMs - this.ultimo <= this.ventanaMs) ? this.cuenta + 1 : 1;
      this.ultimo = ahoraMs;
      if (this.cuenta >= this.n) { this.cuenta = 0; this.ultimo = null; return true; }
      return false;
    }
  }

  // Parte un texto en frases de como mucho `max` caracteres (los navegadores cortan las locuciones largas).
  function dividirFrases(texto, max = 180) {
    const frases = (String(texto).replace(/\s+/g, ' ').trim().match(/[^.!?…;:]+[.!?…;:]*/g) || []).map(function (f) { return f.trim(); });
    const trozos = [];
    frases.forEach(function (frase) {
      while (frase.length > max) {
        let corte = frase.lastIndexOf(' ', max);
        if (corte < max / 2) { corte = max; }
        trozos.push(frase.slice(0, corte).trim());
        frase = frase.slice(corte).trim();
      }
      if (frase) { trozos.push(frase); }
    });
    return trozos.filter(Boolean);
  }

  // Elige la voz más «de mago»: española, masculina si se reconoce por el nombre y, si se puede, local (sin red).
  const VOCES_GRAVES = ['pablo', 'jorge', 'diego', 'juan', 'carlos', 'enrique', 'miguel', 'raul', 'alvaro', 'male', 'hombre', 'david', 'antonio'];
  const VOCES_AGUDAS = ['helena', 'laura', 'sabina', 'monica', 'paulina', 'lucia', 'female', 'mujer', 'elena', 'maria', 'marisol'];
  function elegirVoz(voces) {
    let mejor = null, mejorPuntos = -1;
    (voces || []).forEach(function (v) {
      const idioma = String(v.lang || '').toLowerCase().replace('_', '-');
      if (idioma.indexOf('es') !== 0) { return; }
      const nombre = String(v.name || '').toLowerCase();
      let puntos = 1;
      if (VOCES_GRAVES.some(function (n) { return nombre.indexOf(n) !== -1; })) { puntos += 4; }
      if (VOCES_AGUDAS.some(function (n) { return nombre.indexOf(n) !== -1; })) { puntos -= 2; }
      if (idioma === 'es-es') { puntos += 1; }
      if (v.localService) { puntos += 1; }
      if (puntos > mejorPuntos) { mejor = v; mejorPuntos = puntos; }
    });
    return mejor;
  }

  const API = {
    MaquinaChat: MaquinaChat, separarLineas: separarLineas, tomar: tomar, longitud: longitud,
    colorMago: colorMago, DetectorClics: DetectorClics, dividirFrases: dividirFrases, elegirVoz: elegirVoz
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = API; }
  global.Nexo = API;

  // ---------- Parte 2: aplicación (solo en el navegador) ----------
  if (typeof document === 'undefined') { return; }

  function iniciarApp() {
    const $ = function (id) { return document.getElementById(id); };
    const avatar = $('avatar'), etiqueta = $('etiqueta'), registro = $('registro'), entrada = $('entrada');
    const botonEnviar = $('enviar'), botonNueva = $('nueva'), selector = $('modelo'), usoEl = $('uso');
    const botonVoz = $('voz'), panelAdmin = $('admin'), adminEstado = $('admin-estado');
    const campoTemp = $('temperatura'), campoTempValor = $('temperatura-valor'), campoMax = $('maxtokens'), campoEsfuerzo = $('esfuerzo');
    const maquina = new MaquinaChat();
    let burbujaBot = null, extras = [], terminado = true, cierrePendiente = false, fotograma = 0, estadoMostrado = '';
    let modelo = 'reglas', llmDisponible = false, textoTurno = '';

    // ----- el personaje cambia con el modelo: robot azul (reglas), piedra hueca (eco), mago (llm) -----
    const DESCRIPCION = {
      reglas: 'NEXO, el robot azul del modelo reglas', eco: 'NEXO, la piedra hueca del modelo eco', llm: 'NEXO, el mago del modelo llm'
    };
    function pintarMago(temperatura) {
      const c = colorMago(temperatura);
      avatar.style.setProperty('--mago-tunica', c.tunica);
      avatar.style.setProperty('--mago-barba', c.barba);
      avatar.style.setProperty('--mago-sombra', c.sombra);
    }
    function elegirPersonaje(nombre) {
      modelo = nombre;
      avatar.setAttribute('data-modelo', nombre);
      avatar.setAttribute('aria-label', DESCRIPCION[nombre] || 'NEXO');
      botonVoz.hidden = !(nombre === 'llm' && voz.disponible);
      if (nombre !== 'llm') { voz.callar(); }
    }

    // ----- voz de mago: voz española grave y lenta con la síntesis de voz del navegador -----
    const voz = {
      disponible: typeof window.speechSynthesis !== 'undefined' && typeof window.SpeechSynthesisUtterance !== 'undefined',
      activa: true, pendientes: 0,
      hablando() { return this.pendientes > 0; },
      callar() { this.pendientes = 0; if (this.disponible) { try { window.speechSynthesis.cancel(); } catch (e) { /* sin voz */ } } },
      decir(texto) {
        if (!this.disponible || !this.activa || !texto.trim()) { return; }
        this.callar();
        const elegida = elegirVoz(window.speechSynthesis.getVoices());
        const quedan = function () { voz.pendientes = Math.max(0, voz.pendientes - 1); };
        dividirFrases(texto).forEach(function (frase) {
          const u = new window.SpeechSynthesisUtterance(frase);
          u.lang = 'es-ES'; u.pitch = 0.35; u.rate = 0.82; u.volume = 1;
          if (elegida) { u.voice = elegida; }
          u.onend = quedan; u.onerror = quedan;
          voz.pendientes++;
          window.speechSynthesis.speak(u);
        });
      }
    };
    try { voz.activa = window.localStorage.getItem('nexo.voz') !== 'no'; } catch (e) { /* sin almacenamiento */ }
    function pintarBotonVoz() {
      botonVoz.textContent = '🔊 Voz del mago: ' + (voz.activa ? 'sí' : 'no');
      botonVoz.setAttribute('aria-pressed', String(voz.activa));
    }
    pintarBotonVoz();
    botonVoz.addEventListener('click', function () {
      voz.activa = !voz.activa;
      if (!voz.activa) { voz.callar(); }
      try { window.localStorage.setItem('nexo.voz', voz.activa ? 'si' : 'no'); } catch (e) { /* sin almacenamiento */ }
      pintarBotonVoz();
    });
    window.addEventListener('beforeunload', function () { voz.callar(); });

    // ----- pintar en pantalla (siempre con textContent: el texto del modelo nunca se interpreta como HTML) -----
    function desplazar() { registro.scrollTop = registro.scrollHeight; }
    function anadirMensaje(clase, texto) {
      const caja = document.createElement('div');
      caja.className = 'msg ' + clase;
      const quien = document.createElement('span');
      quien.className = 'quien';
      quien.textContent = clase === 'usuario' ? 'tú' : 'NEXO';
      const cuerpo = document.createElement('span');
      cuerpo.className = 'texto';
      cuerpo.textContent = texto;
      caja.appendChild(quien); caja.appendChild(cuerpo);
      registro.appendChild(caja);
      desplazar();
      return cuerpo;
    }
    function nota(texto, clase) {
      const p = document.createElement('p');
      p.className = clase || 'nota';
      p.textContent = texto;
      registro.appendChild(p);
      desplazar();
    }
    function bloquear(si) {
      entrada.disabled = si; botonEnviar.disabled = si; botonNueva.disabled = si; selector.disabled = si;
      [campoTemp, campoMax, campoEsfuerzo].forEach(function (c) { c.disabled = si || !llmDisponible; });
      if (!si) { entrada.focus(); }
    }
    function mostrarEstado(estado) {
      if (estado === 'reposo' && voz.hablando()) { estado = 'hablando'; }
      let texto = { reposo: 'Listo', pensando: 'Pensando', hablando: 'Hablando' }[estado];
      if (estado === 'pensando') { texto += '.'.repeat(1 + Math.floor(fotograma / 10) % 3); }
      if (avatar.getAttribute('data-estado') !== estado) { avatar.setAttribute('data-estado', estado); }
      if (texto !== estadoMostrado) { etiqueta.textContent = texto; estadoMostrado = texto; }
    }
    function actualizarUso(llm) {
      usoEl.textContent = !llm ? '' :
        'LLM: ' + llm.peticiones + ' peticiones · ' + llm.tokens_entrada + ' tokens de entrada · ' +
        llm.tokens_salida + ' de salida · coste ' + Number(llm.coste).toFixed(6) + ' ' + llm.moneda;
    }

    // ----- final de un turno -----
    function cerrarTurno() {
      cierrePendiente = false;
      extras.forEach(function (t) { nota(t); });
      extras = []; burbujaBot = null;
      bloquear(false);
    }
    function fallar(texto) {
      if (terminado) { return; }
      terminado = true;
      const resto = maquina.vaciar();
      if (resto) {
        if (!burbujaBot) { burbujaBot = anadirMensaje('bot', ''); }
        burbujaBot.textContent += resto;
      }
      nota('⚠ ' + texto, 'error');
      extras = []; burbujaBot = null; cierrePendiente = false;
      bloquear(false);
    }

    // ----- eventos que llegan del servidor -----
    function procesarEvento(ev) {
      switch (ev.tipo) {
        case 'trozo': maquina.recibirTexto(ev.texto); textoTurno += ev.texto; break;
        case 'reintento': nota('⏳ ' + ev.texto); break;
        case 'herramienta': {
          const args = Object.keys(ev.argumentos || {}).map(function (k) { return k + '=' + JSON.stringify(ev.argumentos[k]); });
          extras.push('🔧 ' + ev.nombre + '(' + args.join(', ') + ')');
          break;
        }
        case 'resumen': extras.push('🗜 He resumido los mensajes antiguos para no superar el límite de tokens'); break;
        case 'uso':
          extras.push('🧮 ' + ev.entrada + ' tokens de entrada + ' + ev.salida + ' de salida' + (ev.estimado ? ' (estimados)' : ''));
          break;
        case 'aviso': extras.push('⚠ ' + ev.texto); break;
        case 'estadisticas': actualizarUso(ev.llm); break;
        case 'error': fallar(ev.texto); break;
        case 'fin':
          terminado = true; maquina.terminarTurno(); cierrePendiente = true;
          if (modelo === 'llm') { voz.decir(textoTurno); }
          break;
        default: break;
      }
    }

    async function enviar(texto) {
      anadirMensaje('usuario', texto);
      bloquear(true);
      extras = []; burbujaBot = null; terminado = false; cierrePendiente = false; textoTurno = '';
      voz.callar();
      maquina.iniciarTurno();
      try {
        const resp = await fetch('/api/chat', {
          method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ mensaje: texto })
        });
        if (!resp.ok) {
          let mensaje = 'Error ' + resp.status;
          try { mensaje = (await resp.json()).error || mensaje; } catch (e) { /* sin cuerpo JSON */ }
          fallar(mensaje);
          return;
        }
        const lector = resp.body.getReader(), decodificador = new TextDecoder('utf-8');
        let buffer = '';
        for (;;) {
          const trozo = await lector.read();
          if (trozo.done) { break; }
          buffer += decodificador.decode(trozo.value, { stream: true });
          const partes = separarLineas(buffer);
          buffer = partes.resto;
          partes.lineas.forEach(function (l) { procesarEvento(JSON.parse(l)); });
        }
        buffer += decodificador.decode();
        if (buffer.trim()) { procesarEvento(JSON.parse(buffer)); }
        fallar('La conexión se cerró antes de terminar la respuesta.');   // no hace nada si ya llegó «fin» o «error»
      } catch (e) {
        fallar('No se pudo conectar con NEXO: ' + e.message);
      }
    }

    // ----- llamadas auxiliares -----
    async function post(ruta, cuerpo) {
      const resp = await fetch(ruta, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(cuerpo || {}) });
      let datos = {};
      try { datos = await resp.json(); } catch (e) { /* sin cuerpo */ }
      return { ok: resp.ok, estado: resp.status, datos: datos };
    }

    $('formulario').addEventListener('submit', function (e) {
      e.preventDefault();
      const texto = entrada.value.trim();
      if (!texto || maquina.ocupado) { return; }
      entrada.value = '';
      enviar(texto);
    });

    selector.addEventListener('change', async function () {
      const pedido = selector.value;
      try {
        const r = await post('/api/modelo', { nombre: pedido });
        nota(r.datos.mensaje || r.datos.error || 'No se pudo cambiar de modelo', r.datos.ok ? 'nota' : 'error');
        if (r.datos.modelo) { selector.value = r.datos.modelo; elegirPersonaje(r.datos.modelo); }
      } catch (e) {
        nota('⚠ No se pudo conectar con NEXO: ' + e.message, 'error');
      }
    });

    botonNueva.addEventListener('click', async function () {
      try {
        const r = await post('/api/nueva');
        if (r.ok) { voz.callar(); registro.textContent = ''; nota('✨ Nueva conversación ' + r.datos.id); }
        else { nota('⚠ ' + (r.datos.error || 'No se pudo empezar otra conversación'), 'error'); }
      } catch (e) {
        nota('⚠ No se pudo conectar con NEXO: ' + e.message, 'error');
      }
    });

    // ----- modo admin: 3 clics seguidos sobre el personaje lo abren o lo cierran -----
    // OJO: no es seguridad (cualquiera puede hacer los 3 clics); solo oculta los controles. El servidor valida los valores.
    function mostrarAjustes(a) {
      panelAdmin.querySelectorAll('input, select').forEach(function (c) { c.disabled = !llmDisponible; });
      if (!llmDisponible) { adminEstado.textContent = 'Sin clave: el modelo llm no está disponible, así que no hay nada que ajustar.'; return; }
      if (!a) { return; }
      campoTemp.value = a.temperatura; campoTempValor.textContent = Number(a.temperatura).toFixed(2);
      campoMax.value = a.max_tokens; campoEsfuerzo.value = a.reasoning_effort || '';
      pintarMago(a.temperatura);
    }
    function alternarAdmin() {
      panelAdmin.hidden = !panelAdmin.hidden;
      nota(panelAdmin.hidden ? '🔒 Modo admin desactivado' : '🔓 Modo admin activado: ajustes del modelo llm en el lateral');
    }
    const clics = new DetectorClics(3, 700);
    avatar.classList.add('admin-posible');
    avatar.addEventListener('click', function () { if (clics.registrar(Date.now())) { alternarAdmin(); } });
    $('admin-cerrar').addEventListener('click', function () { panelAdmin.hidden = true; nota('🔒 Modo admin desactivado'); });

    // El color del mago sigue a la barra mientras se arrastra; el valor se envía al soltar.
    campoTemp.addEventListener('input', function () {
      campoTempValor.textContent = Number(campoTemp.value).toFixed(2);
      pintarMago(campoTemp.value);
    });
    async function enviarAjustes() {
      const cuerpo = {
        temperatura: Number(campoTemp.value), max_tokens: parseInt(campoMax.value, 10), reasoning_effort: campoEsfuerzo.value
      };
      try {
        const r = await post('/api/ajustes', cuerpo);
        if (r.ok) {
          adminEstado.textContent = '✔ Aplicado: temperatura ' + r.datos.ajustes.temperatura + ', máx. ' + r.datos.ajustes.max_tokens +
            ' tokens, razonamiento ' + (r.datos.ajustes.reasoning_effort || 'sin enviar');
          mostrarAjustes(r.datos.ajustes);
        } else {
          adminEstado.textContent = '⚠ ' + (r.datos.error || 'No se pudieron aplicar los ajustes');
        }
      } catch (e) {
        adminEstado.textContent = '⚠ No se pudo conectar con NEXO: ' + e.message;
      }
    }
    [campoTemp, campoMax, campoEsfuerzo].forEach(function (c) { c.addEventListener('change', enviarAjustes); });

    // ----- animación: un fotograma cada ~33 ms -----
    setInterval(function () {
      fotograma++;
      const trozo = maquina.avanzar();
      if (trozo) {
        if (!burbujaBot) { burbujaBot = anadirMensaje('bot', ''); }
        burbujaBot.textContent += trozo;
        desplazar();
      }
      if (cierrePendiente && !maquina.ocupado) { cerrarTurno(); }
      mostrarEstado(maquina.estado);
    }, 33);

    // ----- arranque -----
    nota('Escribe un mensaje y pulsa Enter. Prueba «2 + 2» o «cuánto tarda el envío?». Con el modelo «llm» la respuesta se escribe a medida que llega.');
    fetch('/api/estado').then(function (r) { return r.json(); }).then(function (d) {
      selector.value = d.modelo;
      llmDisponible = !!d.llm_disponible;
      elegirPersonaje(d.modelo);
      mostrarAjustes(d.ajustes);
      if (!d.llm_disponible) { selector.querySelector('option[value="llm"]').textContent = 'llm (sin clave)'; }
      actualizarUso(d.llm);
      if (d.mensajes > 0) {
        nota('La conversación anterior sigue en memoria (' + d.mensajes + ' mensajes). Pulsa «Nueva conversación» para empezar de cero.');
      }
    }).catch(function () { nota('⚠ No se pudo leer el estado del servidor.', 'error'); });
    entrada.focus();
  }

  if (document.readyState === 'loading') { document.addEventListener('DOMContentLoaded', iniciarApp); }
  else { iniciarApp(); }
})(typeof window !== 'undefined' ? window : globalThis);
