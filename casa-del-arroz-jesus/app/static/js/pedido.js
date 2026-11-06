/* Registro del pedido (RF-05, RF-06, RF-04) con vista previa de RN-03 y RN-05.
   El servidor vuelve a clasificar y calcular al confirmar: es la fuente de verdad. */
(function () {
  'use strict';
  var C = window.CasaArroz;
  var datos = JSON.parse(document.getElementById('datos-pedido').textContent);
  var productos = {};
  datos.productos.forEach(function (p) { productos[p.id] = p; });

  var carrito = {};           // id_producto -> cantidad
  var orden = [];             // orden en que se agregaron
  datos.items.forEach(function (it) {
    if (productos[it.id_producto]) { carrito[it.id_producto] = Number(it.cantidad); orden.push(String(it.id_producto)); }
  });
  var uuid = datos.uuid;
  var categoria = '';
  var texto = '';

  var $catalogo = document.getElementById('catalogo');
  var $sin = document.getElementById('sin-productos');
  var $lineas = document.getElementById('lineas');
  var $vacio = document.getElementById('carrito-vacio');
  var $tipo = document.getElementById('tipo-pedido');
  var $total = document.getElementById('total');
  var $resumen = document.getElementById('resumen-carrito');
  var $confirmar = document.getElementById('confirmar');
  var $aviso = document.getElementById('aviso-pedido');
  var iconos = document.getElementById('iconos-producto').content;

  function normalizar(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '');
  }
  function soles(n) {
    return 'S/ ' + n.toLocaleString('es-PE', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  }
  function redondear2(n) { return Math.round(n * 100) / 100; }
  function nuevoUuid() {  // UUID v4; funciona también sin HTTPS (red local de la tienda)
    var b = new Uint8Array(16);
    crypto.getRandomValues(b);
    b[6] = (b[6] & 0x0f) | 0x40; b[8] = (b[8] & 0x3f) | 0x80;
    var h = Array.prototype.map.call(b, function (x) { return ('0' + x.toString(16)).slice(-2); }).join('');
    return h.slice(0, 8) + '-' + h.slice(8, 12) + '-' + h.slice(12, 16) + '-' + h.slice(16, 20) + '-' + h.slice(20);
  }

  /* RN-03: mayorista si hay un saco completo o 10 productos distintos o más */
  function clasificar() {
    var ids = Object.keys(carrito);
    var saco = ids.some(function (id) { return productos[id].es_saco && carrito[id] >= 1; });
    if (saco) return { tipo: 'mayorista', motivo: 'incluye saco completo' };
    if (ids.length >= datos.umbral) return { tipo: 'mayorista', motivo: ids.length + ' productos distintos' };
    return { tipo: 'minorista', motivo: 'precio regular' };
  }
  function precio(p, tipo) { return tipo === 'mayorista' ? p.precio_mayorista : p.precio_minorista; }

  function fijar(id, cantidad) {
    id = String(id);
    cantidad = redondear2(Number(cantidad));
    if (!isFinite(cantidad) || cantidad <= 0) {
      delete carrito[id];
      orden = orden.filter(function (x) { return x !== id; });
    } else {
      if (!(id in carrito)) orden.push(id);
      carrito[id] = Math.min(cantidad, 9999);
    }
    pintar();
  }

  function icono(nombre) {
    var nodo = iconos.querySelector('[data-icono="' + nombre + '"] svg');
    return nodo ? nodo.cloneNode(true) : document.createElement('span');
  }

  function pintarCatalogo(tipo) {
    var t = normalizar(texto);
    var lista = datos.productos.filter(function (p) {
      return (!categoria || p.categoria === categoria) &&
        (!t || normalizar(p.nombre).indexOf(t) >= 0 || normalizar(p.codigo).indexOf(t) >= 0);
    });
    $catalogo.innerHTML = '';
    $sin.classList.toggle('oculto', lista.length > 0);
    lista.forEach(function (p) {
      var art = C.crear('article', 'producto' + (carrito[p.id] ? ' en-pedido' : ''));
      var img = C.crear('div', 'producto-imagen');
      img.appendChild(icono(p.icono));
      img.appendChild(C.crear('span', 'chip izq chip-' + (p.ubicacion === 'Almacén' ? 'almacen' : 'mostrador'), p.ubicacion));
      if (carrito[p.id]) img.appendChild(C.crear('span', 'chip der', 'En pedido: ' + carrito[p.id]));
      art.appendChild(img);
      art.appendChild(C.crear('span', 'producto-nombre', p.nombre));
      var fila = C.crear('div', 'entre');
      fila.appendChild(C.crear('span', 'precio num', soles(precio(p, tipo))));
      fila.appendChild(C.crear('span', 'mini suave', (tipo === 'mayorista' ? 'Minorista ' + soles(p.precio_minorista) : 'Mayorista ' + soles(p.precio_mayorista))));
      art.appendChild(fila);
      art.appendChild(C.crear('span', 'mini suave', p.codigo + ' · ' + p.unidad));
      var boton = C.crear('button', 'btn btn-primario btn-chico', 'Agregar');
      boton.type = 'button';
      boton.setAttribute('aria-label', 'Agregar ' + p.nombre);
      boton.addEventListener('click', function () { fijar(p.id, (carrito[p.id] || 0) + 1); });
      art.appendChild(boton);
      $catalogo.appendChild(art);
    });
    return lista;
  }

  function pintarCarrito(clase) {
    $lineas.innerHTML = '';
    var total = 0, unidades = 0;
    orden.forEach(function (id) {
      var p = productos[id], q = carrito[id];
      var pu = precio(p, clase.tipo);
      var sub = redondear2(pu * q);
      total += sub; unidades += q;
      var linea = C.crear('div', 'carrito-linea');
      var arriba = C.crear('div', 'entre');
      arriba.appendChild(C.crear('span', 'negrita', p.nombre));
      arriba.appendChild(C.crear('span', 'negrita num', soles(sub)));
      linea.appendChild(arriba);
      var abajo = C.crear('div', 'entre');
      abajo.appendChild(C.crear('span', 'mini suave', soles(pu) + ' c/u'));
      var cont = C.crear('div', 'contador');
      var menos = C.crear('button', '', '−'); menos.type = 'button'; menos.setAttribute('aria-label', 'Quitar uno de ' + p.nombre);
      var mas = C.crear('button', '', '+'); mas.type = 'button'; mas.setAttribute('aria-label', 'Agregar uno de ' + p.nombre);
      var campo = document.createElement('input');
      campo.type = 'number'; campo.min = '0'; campo.step = p.unidad === 'kg' ? '0.25' : '1'; campo.value = q;
      campo.inputMode = 'decimal';
      campo.setAttribute('aria-label', 'Cantidad de ' + p.nombre);
      menos.addEventListener('click', function () { fijar(id, q - 1); });
      mas.addEventListener('click', function () { fijar(id, q + 1); });
      campo.addEventListener('change', function () { fijar(id, campo.value); });
      cont.appendChild(menos); cont.appendChild(campo); cont.appendChild(mas);
      abajo.appendChild(cont);
      linea.appendChild(abajo);
      $lineas.appendChild(linea);
    });
    total = redondear2(total);
    $vacio.classList.toggle('oculto', orden.length > 0);
    $lineas.classList.toggle('oculto', orden.length === 0);
    $tipo.className = 'tipo-pedido ' + clase.tipo;
    $tipo.innerHTML = '';
    $tipo.appendChild(C.crear('strong', '', clase.tipo === 'mayorista' ? 'Mayorista' : 'Minorista'));
    $tipo.appendChild(C.crear('span', '', clase.motivo));
    $total.textContent = soles(total);
    $resumen.textContent = orden.length + ' productos · ' + redondear2(unidades) + ' unid.';
    $confirmar.disabled = orden.length === 0;
    var tm = document.getElementById('total-movil'), rm = document.getElementById('resumen-movil');
    if (tm) tm.textContent = soles(total);
    if (rm) rm.textContent = $resumen.textContent;
  }

  function pintar() {
    var clase = clasificar();
    pintarCatalogo(clase.tipo);
    pintarCarrito(clase);
  }

  /* Filtros y búsqueda (RF-06) */
  document.querySelectorAll('#categorias [data-categoria]').forEach(function (b) {
    b.addEventListener('click', function () {
      categoria = b.getAttribute('data-categoria');
      document.querySelectorAll('#categorias [data-categoria]').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
      pintar();
    });
  });
  var $buscar = document.getElementById('buscar-producto');
  $buscar.addEventListener('input', function () { texto = $buscar.value; pintar(); });
  $buscar.addEventListener('keydown', function (e) {
    if (e.key !== 'Enter') return;
    e.preventDefault();
    var lista = pintarCatalogo(clasificar().tipo);
    if (lista.length === 1) { fijar(lista[0].id, (carrito[lista[0].id] || 0) + 1); $buscar.select(); }
  });

  document.getElementById('vaciar').addEventListener('click', function () {
    if (!orden.length || window.confirm('¿Quitar todos los productos del pedido?')) { carrito = {}; orden = []; pintar(); }
  });

  /* Confirmar (RF-05). Si no hay conexión, se guarda en este equipo y se envía al reconectar (RNF-07). */
  $confirmar.addEventListener('click', function () {
    if (!orden.length) return;
    var pedido = {
      uuid: uuid, cliente: datos.cliente, origen: datos.origen,
      items: orden.map(function (id) { return { id_producto: Number(id), cantidad: carrito[id] }; })
    };
    $confirmar.disabled = true;
    $confirmar.textContent = 'Guardando…';
    C.enviarJSON('/api/pedidos', pedido).then(function (r) {
      if ((r.estado === 200 || r.estado === 201) && r.datos.ok) {
        window.location.href = r.datos.resumen;
        return;
      }
      if (r.estado === 401 && C.encolar(pedido)) {
        C.avisar($aviso, 'alerta', 'La sesión venció: el pedido se guardó en este equipo. Inicie sesión de nuevo y se enviará solo.');
        $confirmar.textContent = 'Confirmar pedido';
        return;
      }
      C.avisar($aviso, 'error', r.datos.error || 'No se pudo registrar el pedido.');
      $confirmar.disabled = false;
      $confirmar.textContent = 'Confirmar pedido';
    }).catch(function () {
      if (C.encolar(pedido)) {
        C.avisar($aviso, 'alerta', 'Sin conexión: el pedido se guardó en este equipo y se enviará solo al volver la conexión. No lo registre de nuevo.');
        carrito = {}; orden = []; pintar();
        uuid = nuevoUuid();
      } else {
        C.avisar($aviso, 'error', 'Sin conexión y sin espacio para guardarlo. Anote el pedido en papel (procedimiento de contingencia).');
      }
      $confirmar.textContent = 'Confirmar pedido';
    });
  });

  pintar();
})();
