# Manual de uso

**La Casa del Arroz Jesús · De la chacra a la olla**

Esta guía sirve para la capacitación del personal (RNF-03). Está pensada para unos **45 minutos** de práctica con los datos de ejemplo (`flask --app run seed --demo`). Al terminar, el trabajador debe poder registrar 3 pedidos sin ayuda.

---

## 1. Entrar al sistema (5 min)

1. Abra el navegador (Chrome o Edge) en la dirección que le dio el propietario. Por ejemplo, `http://192.168.1.10:8000`.
2. Escriba su **usuario** y su **contraseña** y pulse **Ingresar**.
3. Si se equivoca 5 veces, la cuenta se bloquea 15 minutos. En ese caso, pida al propietario que la desbloquee.
4. Al terminar el turno, pulse **Cerrar sesión**, arriba a la derecha.

> Cada acción queda registrada con su usuario. No comparta su contraseña.

## 2. Atender a un cliente que ya compró antes (10 min)

1. En el buscador de arriba, escriba **3 letras** del nombre, la referencia o el teléfono. Por ejemplo, `Mar`.
2. Los resultados aparecen solos. Pulse **Nuevo pedido** junto al cliente.
   - Si el cliente lleva lo mismo de siempre, pulse **Ver ficha** y luego **Repetir este pedido**. El pedido se carga completo.
3. Agregue o quite productos:
   - **Agregar** suma 1.
   - En el pedido de la derecha, use **−** y **+**, o escriba la cantidad.
   - Para buscar un producto, escriba su nombre o código y pulse **Enter**.
4. Revise el recuadro de **Mayorista** o **Minorista**:
   - El sistema aplica el precio por mayor cuando hay **un saco completo** o **10 productos distintos o más**.
5. Pulse **Confirmar pedido**. El sistema guarda el número, la fecha y la hora.

## 3. Cliente nuevo (5 min)

1. Si el cliente no aparece en la búsqueda, pulse **Registrar cliente**.
2. Escriba el **nombre** y el **teléfono**, que son obligatorios. La referencia y el DNI son opcionales.
3. **Pregunte al cliente si autoriza** el uso de sus datos y marque la casilla. Sin esa autorización no se guarda.
4. Pulse **Guardar y registrar pedido**.
   - Si el teléfono ya existe, el sistema muestra al cliente registrado y no crea uno repetido.

> Si el cliente no quiere dar sus datos, use **Venta rápida (cliente general)**.

## 4. Reunir, verificar y entregar (15 min)

1. Entre a **Pedidos en curso** y pulse **Consolidar** en el pedido.
2. Pulse **Iniciar consolidación** cuando empiece a reunir los productos.
   - La lista está separada en **Almacén** (sacos) y **Mostrador**.
   - Puede imprimirla con **Imprimir lista de recojo**.
3. Pulse **Ir a verificar** y marque cada producto a medida que lo revisa.
4. Pulse **Registrar entrega**.
   - Si falta marcar algo, el sistema avisa «Faltan N producto(s)» y pide confirmar.
   - Si el cliente vendrá después, use **Solo verificar (entregar después)**.

## 5. Si se corta el internet (5 min)

- Si la pantalla del pedido ya estaba abierta, confirme normalmente. Aparecerá el aviso «Sin conexión: el pedido se guardó en este equipo».
- **No lo registre otra vez.** Se enviará solo cuando vuelva la conexión, y no se duplicará.
- Si el equipo se apagó o no puede abrir el sistema, anote el pedido en papel. Ese es el procedimiento de contingencia. Luego regístrelo.

## 6. Solo para el propietario (5 min)

| Opción | Para qué sirve |
|---|---|
| **Productos y precios** | Registrar productos, cambiar precios y retirar productos agotados. Cada cambio queda en la bitácora. |
| **Bitácora y exportación** | Ver lo que pasó en el día, los indicadores del estudio y descargar CSV o Excel sin datos personales. |
| **Ventas del día** | Ver el total por cliente y descargarlo en Excel. |
| **Usuarios** | Crear usuarios, cambiar contraseñas, desbloquear cuentas y registrar capacitaciones. |
| **Anular pedido** | Solo antes de la entrega. Se hace desde el resumen del pedido. |
| **Eliminar datos de un cliente** | Solo si el cliente lo pide. Se hace desde **Editar datos**; sus pedidos se conservan sin nombre. |

---

**Práctica final.** Registre estos 3 pedidos sin ayuda:

1. Repita el pedido habitual de un cliente mayorista.
2. Registre a un cliente nuevo con 2 productos.
3. Haga una venta rápida a «Cliente general».

Luego entregue uno de ellos. Al terminar, el propietario registra la capacitación en **Usuarios**.
