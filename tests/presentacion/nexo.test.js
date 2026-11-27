// Pruebas de la lógica pura de presentacion/web/nexo.js (se ejecutan con: node tests/presentacion/nexo.test.js)
const assert = require('node:assert/strict');
const { MaquinaChat, separarLineas, tomar, longitud, colorMago, DetectorClics, dividirFrases, elegirVoz } = require('../../presentacion/web/nexo.js');

const pruebas = [];
const prueba = (nombre, f) => pruebas.push([nombre, f]);

prueba('empieza en reposo y sin nada que hacer', () => {
  const m = new MaquinaChat();
  assert.equal(m.estado, 'reposo'); assert.equal(m.ocupado, false); assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'reposo');
});
prueba('pensando hasta que llega el primer texto', () => {
  const m = new MaquinaChat(); m.iniciarTurno();
  assert.equal(m.estado, 'pensando'); assert.equal(m.ocupado, true);
  for (let i = 0; i < 5; i++) { assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'pensando'); }
  m.recibirTexto('Hola'); assert.equal(m.avanzar(), 'Ho'); assert.equal(m.estado, 'hablando');
});
prueba('máquina de escribir: 2 caracteres por fotograma y vuelve a reposo', () => {
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('Hola mundo'); m.terminarTurno();
  const partes = []; while (m.ocupado) { partes.push(m.avanzar()); }
  assert.deepEqual(partes, ['Ho', 'la', ' m', 'un', 'do']);
  assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'reposo');
});
prueba('si el streaming se pausa sigue hablando', () => {
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('Hi'); m.avanzar();
  assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'hablando'); assert.equal(m.ocupado, true);
  m.recibirTexto('!!'); m.terminarTurno();
  assert.equal(m.avanzar(), '!!'); assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'reposo');
});
prueba('con mucho texto acelera', () => {
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('x'.repeat(3000));
  assert.equal(longitud(m.avanzar()), 200); m.terminarTurno();
  let fotogramas = 1; while (m.ocupado) { m.avanzar(); fotogramas++; }
  assert.ok(fotogramas < 150);
});
prueba('no se pierde ni duplica texto con trozos irregulares y emojis', () => {
  const m = new MaquinaChat(); m.iniciarTurno();
  let original = ''; for (let i = 0; i < 60; i++) { original += `palabra${i} ¿qué tal? 😀 `; }
  const salida = []; let i = 0;
  while (i < original.length) { m.recibirTexto(original.slice(i, i + 7)); i += 7; salida.push(m.avanzar()); }
  m.terminarTurno(); while (m.ocupado) { salida.push(m.avanzar()); }
  assert.equal(salida.join(''), original);
});
prueba('un emoji nunca se parte por la mitad', () => {
  const [a, b] = tomar('😀😀😀', 2); assert.equal(a, '😀😀'); assert.equal(b, '😀');
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('😀😀😀😀');
  for (let k = 0; k < 4; k++) { const t = m.avanzar(); assert.ok(!/[\ud800-\udbff]$/.test(t) && !/^[\udc00-\udfff]/.test(t)); }
});
prueba('vaciar devuelve lo pendiente y vuelve a reposo', () => {
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('abcdef'); m.avanzar();
  assert.equal(m.vaciar(), 'cdef'); assert.equal(m.estado, 'reposo'); assert.equal(m.ocupado, false);
});
prueba('un turno nuevo descarta lo anterior', () => {
  const m = new MaquinaChat(); m.iniciarTurno(); m.recibirTexto('viejo'); m.iniciarTurno();
  assert.equal(m.avanzar(), ''); assert.equal(m.estado, 'pensando');
});
prueba('separarLineas: líneas completas y resto a medias', () => {
  let r = separarLineas('{"a":1}\n{"b":2}\n{"c"');
  assert.deepEqual(r.lineas, ['{"a":1}', '{"b":2}']); assert.equal(r.resto, '{"c"');
  r = separarLineas(r.resto + ':3}\n');
  assert.deepEqual(r.lineas, ['{"c":3}']); assert.equal(r.resto, '');
  assert.deepEqual(separarLineas('\n\n').lineas, []);
});

// ----- el mago, el modo admin y la voz -----
const luz = (hex) => { const n = parseInt(hex.slice(1), 16); return ((n >> 16) + ((n >> 8) & 255) + (n & 255)) / 3; };
prueba('colorMago: temperatura 0 es blanco y 1 es gris', () => {
  const blanco = colorMago(0), gris = colorMago(1);
  assert.equal(blanco.tunica, '#f8f8f6'); assert.equal(gris.tunica, '#80848c');
  assert.ok(luz(blanco.tunica) > 240 && luz(gris.tunica) < 140);
});
prueba('colorMago: oscurece de forma continua con la temperatura', () => {
  let anterior = Infinity;
  for (let t = 0; t <= 1.0001; t += 0.1) { const l = luz(colorMago(t).tunica); assert.ok(l < anterior); anterior = l; }
  assert.match(colorMago(0.37).barba, /^#[0-9a-f]{6}$/);
});
prueba('colorMago: recorta fuera de rango y tolera basura', () => {
  assert.deepEqual(colorMago(-3), colorMago(0)); assert.deepEqual(colorMago(9), colorMago(1));
  assert.deepEqual(colorMago('abc'), colorMago(0)); assert.deepEqual(colorMago(undefined), colorMago(0));
  assert.deepEqual(colorMago('1'), colorMago(1));
});
prueba('DetectorClics: tres clics rápidos activan y se reinicia', () => {
  const d = new DetectorClics(3, 700);
  assert.equal(d.registrar(0), false); assert.equal(d.registrar(300), false); assert.equal(d.registrar(650), true);
  assert.equal(d.registrar(700), false); assert.equal(d.registrar(900), false); assert.equal(d.registrar(1100), true);
});
prueba('DetectorClics: clics lentos o solo dos no activan', () => {
  const d = new DetectorClics(3, 700);
  assert.equal(d.registrar(0), false); assert.equal(d.registrar(300), false);
  assert.equal(d.registrar(1200), false);            // demasiado tarde: vuelve a contar desde 1
  assert.equal(d.registrar(1500), false); assert.equal(d.registrar(1800), true);
});
prueba('dividirFrases: separa por puntuación y respeta el máximo', () => {
  assert.deepEqual(dividirFrases('Hola. ¿Qué tal? Bien'), ['Hola.', '¿Qué tal?', 'Bien']);
  assert.deepEqual(dividirFrases('   '), []); assert.deepEqual(dividirFrases(''), []);
  const larga = ('palabra '.repeat(80)).trim();
  const trozos = dividirFrases(larga, 100);
  assert.ok(trozos.length > 4 && trozos.every((t) => t.length <= 100));
  assert.equal(trozos.join(' '), larga);              // no se pierde nada
  assert.deepEqual(dividirFrases('x'.repeat(250), 100).map((t) => t.length), [100, 100, 50]);
});
prueba('elegirVoz: prefiere español masculino y local, y devuelve null sin español', () => {
  const voces = [
    { name: 'Samantha', lang: 'en-US', localService: true },
    { name: 'Microsoft Helena - Spanish (Spain)', lang: 'es-ES', localService: true },
    { name: 'Microsoft Pablo - Spanish (Spain)', lang: 'es-ES', localService: true },
    { name: 'Jorge', lang: 'es_MX', localService: false },
  ];
  assert.equal(elegirVoz(voces).name, 'Microsoft Pablo - Spanish (Spain)');
  assert.equal(elegirVoz([voces[0]]), null); assert.equal(elegirVoz([]), null); assert.equal(elegirVoz(undefined), null);
  assert.equal(elegirVoz([voces[1]]).name, 'Microsoft Helena - Spanish (Spain)');   // mejor una voz española que ninguna
});

let fallos = 0;
for (const [nombre, f] of pruebas) {
  try { f(); console.log('ok   ', nombre); } catch (e) { fallos++; console.log('FALLA', nombre, '\n     ', e.message); }
}
console.log(fallos ? `${fallos} fallos` : `OK (${pruebas.length} pruebas)`);
process.exit(fallos ? 1 : 0);
