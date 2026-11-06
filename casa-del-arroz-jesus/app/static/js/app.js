/* La Casa del Arroz Jesús · funciones comunes de las pantallas.
   - Búsqueda de clientes mientras se escribe (RF-02)
   - Mostrar/ocultar contraseña, confirmaciones e impresión
   - Marcado de productos verificados (RF-08)
   - Cola de pedidos sin conexión (RNF-07): se reenvían al reconectar, sin duplicarse (uuid). */
(function () {
  'use strict';

  var CLAVE_COLA = 'casaArroz.pedidosPendientes';

  function csrf() {
    var meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute('content') : '';
  }

  function enviarJSON(url, cuerpo) {
    return fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf(), 'Accept': 'application/json' },
      body: JSON.stringify(cuerpo)
    }).then(function (r) {
      return r.json().catch(function () { return {}; }).then(function (datos) {
        return { estado: r.status, datos: datos };
      });
    });
  }

  function crear(etiqueta, clase, texto) {
    var el = document.createElement(etiqueta);
    if (clase) el.className = clase;
    if (texto !== undefined && texto !== null) el.textContent = texto;
    return el;
  }

  function avisar(contenedor, tipo, texto) {
    if (!contenedor) return;
    contenedor.innerHTML = '';
    var div = crear('div', 'aviso aviso-' + tipo, texto);
    div.setAttribute('role', tipo === 'error' ? 'alert' : 'status');
    contenedor.appendChild(div);
  }

  /* ---------- Cola sin conexión (RNF-07) ---------- */
  function leerCola() {
    try { return JSON.parse(localStorage.getItem(CLAVE_COLA) || '[]'); } catch (e) { return []; }
  }
  function guardarCola(cola) {
    try { localStorage.setItem(CLAVE_COLA, JSON.stringify(cola)); return true; } catch (e) { return false; }
  }
  function encolar(pedido) {
    var cola = leerCola();
    if (!cola.some(function (p) { return p.uuid === pedido.uuid; })) cola.push(pedido);
    return guardarCola(cola);
  }
  var enviando = false;
  function enviarCola() {
    var cola = leerCola();
    if (!cola.length || enviando || !navigator.onLine) return Promise.resolve(0);
    enviando = true;
    var enviados = 0;
    var pendientes = [];
    var cadena = Promise.resolve();
    cola.forEach(function (pedido) {
      cadena = cadena.then(function () {
        return enviarJSON('/api/pedidos', pedido).then(function (r) {
          // Solo se borra del equipo si el servidor confirma que lo guardó
          if ((r.estado === 200 || r.estado === 201) && r.datos.ok === true) { enviados++; }
          else { pedido.error = r.datos.error || ('Error ' + r.estado); pendientes.push(pedido); }
        }).catch(function () { pendientes.push(pedido); });
      });
    });
    return cadena.then(function () {
      guardarCola(pendientes);
      enviando = false;
      var conError = pendientes.filter(function (p) { return p.error; });
      if (conError.length) {
        var z = document.querySelector('.mensajes') || document.getElementById('aviso-pedido');
        if (z) z.appendChild(crear('div', 'aviso aviso-alerta', conError.length + ' pedido(s) guardados en este equipo aún no se enviaron: ' + conError[0].error));
      }
      if (enviados) {
        var zona = document.querySelector('.mensajes') || document.getElementById('aviso-pedido');
        if (zona) {
          var div = crear('div', 'aviso aviso-ok', enviados + ' pedido(s) registrados sin conexión se enviaron al servidor.');
          zona.appendChild(div);
        }
      }
      return enviados;
    });
  }
  window.addEventListener('online', enviarCola);
  document.addEventListener('DOMContentLoaded', enviarCola);

  window.CasaArroz = { csrf: csrf, enviarJSON: enviarJSON, encolar: encolar, enviarCola: enviarCola, crear: crear, avisar: avisar };

  /* ---------- Mostrar contraseña ---------- */
  document.querySelectorAll('[data-mostrar-clave]').forEach(function (boton) {
    boton.addEventListener('click', function () {
      var campo = document.getElementById(boton.getAttribute('data-mostrar-clave'));
      var ver = campo.type === 'password';
      campo.type = ver ? 'text' : 'password';
      boton.textContent = ver ? 'Ocultar' : 'Mostrar';
    });
  });

  /* ---------- Confirmaciones e impresión ---------- */
  document.querySelectorAll('form[data-confirmar]').forEach(function (form) {
    form.addEventListener('submit', function (e) {
      if (!window.confirm(form.getAttribute('data-confirmar'))) e.preventDefault();
    });
  });
  document.querySelectorAll('[data-imprimir]').forEach(function (b) {
    b.addEventListener('click', function () { window.print(); });
  });

  /* ---------- Búsqueda de clientes mientras se escribe (RF-02) ---------- */
  var entrada = document.querySelector('[data-busqueda-clientes]');
  var zona = document.getElementById('resultados');
  if (entrada && zona) {
    var minimo = parseInt(entrada.getAttribute('data-minimo') || '3', 10);
    var temporizador = null;
    var ultimo = '';
    var pintar = function (texto, lista) {
      zona.innerHTML = '';
      if (!lista.length) {
        var caja = crear('div', 'tarjeta relleno pila');
        caja.appendChild(crear('h2', '', 'Cliente no encontrado'));
        caja.appendChild(crear('p', 'suave', 'No hay clientes que coincidan con «' + texto + '».'));
        var a = crear('a', 'btn btn-primario', 'Registrar cliente');
        a.href = zona.getAttribute('data-url-nuevo') + '?q=' + encodeURIComponent(texto);
        caja.appendChild(a);
        zona.appendChild(caja);
        return;
      }
      zona.appendChild(crear('h2', '', lista.length + ' cliente(s) encontrado(s)'));
      lista.forEach(function (c) {
        var art = crear('article', 'tarjeta resultado');
        var av = crear('span', 'avatar medio', c.nombre.split(/\s+/).slice(0, 2).map(function (p) { return p.charAt(0); }).join('').toUpperCase());
        av.setAttribute('aria-hidden', 'true');
        art.appendChild(av);
        var datos = crear('div', 'datos');
        var linea = crear('div', 'en-linea');
        linea.appendChild(crear('span', 'nombre', c.nombre));
        linea.appendChild(crear('span', 'chip chip-' + c.tipo, c.tipo === 'mayorista' ? 'Mayorista' : 'Minorista'));
        linea.appendChild(crear('span', 'mini suave', c.codigo));
        datos.appendChild(linea);
        datos.appendChild(crear('span', 'suave', 'Tel. ' + (c.telefono || '—') + (c.referencia ? ' · ' + c.referencia : '')));
        art.appendChild(datos);
        var acciones = crear('div', 'en-linea');
        var ficha = crear('a', 'btn btn-secundario', 'Ver ficha'); ficha.href = c.ficha;
        var pedido = crear('a', 'btn btn-primario', 'Nuevo pedido'); pedido.href = c.pedido;
        acciones.appendChild(ficha); acciones.appendChild(pedido);
        art.appendChild(acciones);
        zona.appendChild(art);
      });
    };
    entrada.addEventListener('input', function () {
      clearTimeout(temporizador);
      var texto = entrada.value.trim();
      if (texto.length < minimo) {
        if (texto.length === 0) zona.innerHTML = '';
        return;
      }
      temporizador = setTimeout(function () {
        if (texto === ultimo) return;
        ultimo = texto;
        fetch('/api/clientes?q=' + encodeURIComponent(texto), { credentials: 'same-origin', headers: { 'Accept': 'application/json' } })
          .then(function (r) { return r.json(); })
          .then(function (lista) { if (entrada.value.trim() === texto) pintar(texto, lista); })
          .catch(function () { /* sin conexión: queda el botón Buscar */ });
      }, 220);
    });
  }

  /* ---------- Verificación de productos (RF-08) ---------- */
  var listaVerificar = document.querySelector('[data-verificacion]');
  if (listaVerificar) {
    var casillas = listaVerificar.querySelectorAll('input[type="checkbox"][data-url]');
    var progreso = document.getElementById('progreso-texto');
    var barra = document.getElementById('progreso-barra');
    var alerta = document.getElementById('alerta-faltantes');
    var completo = document.getElementById('aviso-completo');
    var botonEntregar = document.getElementById('boton-entregar');
    var actualizar = function () {
      var total = casillas.length, hechos = 0, faltan = [];
      casillas.forEach(function (c) { if (c.checked) hechos++; else faltan.push(c.getAttribute('data-nombre')); });
      if (progreso) progreso.textContent = hechos + ' de ' + total + ' verificados';
      if (barra) { barra.value = hechos; barra.max = total; }
      if (alerta) {
        alerta.classList.toggle('oculto', faltan.length === 0);
        var t = alerta.querySelector('[data-texto]');
        var l = alerta.querySelector('[data-lista]');
        if (t) t.textContent = 'Faltan ' + faltan.length + ' producto(s) por verificar';
        if (l) l.textContent = faltan.join(', ');
      }
      if (completo) completo.classList.toggle('oculto', faltan.length !== 0);
      if (botonEntregar) botonEntregar.textContent = faltan.length ? 'Entregar con faltantes' : 'Registrar entrega';
    };
    casillas.forEach(function (c) {
      c.addEventListener('change', function () {
        actualizar();
        enviarJSON(c.getAttribute('data-url'), { verificado: c.checked }).catch(function () { /* se guarda al enviar el formulario */ });
      });
    });
    actualizar();
  }

  /* Entregar o verificar con faltantes exige confirmación (RF-08) */
  var formVerificar = document.querySelector('form[data-faltan-confirmar]');
  if (formVerificar) {
    formVerificar.addEventListener('submit', function (e) {
      var campo = document.getElementById('campo-confirmar');
      var faltan = formVerificar.querySelectorAll('input[name="verificado"]:not(:checked):not(:disabled)').length;
      if (faltan && campo && campo.value !== '1') {
        if (window.confirm('Faltan ' + faltan + ' producto(s) por verificar. ¿Continuar de todos modos?')) campo.value = '1';
        else e.preventDefault();
      }
    });
  }
})();
