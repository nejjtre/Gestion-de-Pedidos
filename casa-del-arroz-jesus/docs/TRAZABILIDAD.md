# Matriz de trazabilidad: requerimiento → código → prueba

Sistema de gestión de clientes · La Casa del Arroz Jesús · versión 1.1.0

Los códigos (RF, RNF, RN, RM, HU, CU) son los de la Sesión 5 y los de la matriz de trazabilidad de la Sesión 6.

Cada criterio de aceptación tiene al menos una prueba automática en `tests/` con el código en su nombre. Las pruebas se ejecutan con:

```
python -m pytest
```

## Estado al cerrar la versión 1.1.0

| Elemento | Estado |
|---|---|
| Requerimientos | 28 de 29 implementados. RF-13 tiene prioridad *Won't*: queda como trabajo futuro, tal como se acordó. |
| Pruebas automáticas | 58 pruebas. Todas pasan en SQLite y en MariaDB 10.11. |
| Prueba en navegador | `tests/e2e_navegador.py` recorre CU-01 completo y el modo sin conexión. Pasa en Chromium contra MariaDB. |
| Respaldo y restauración | Verificados con `scripts/respaldo.py` y `scripts/restaurar.py --verificar`. |

## Requerimientos funcionales

| ID | Requerimiento | Prioridad | Implementación | Prueba | Estado |
|---|---|---|---|---|---|
| RF-01 | Registrar cliente con campos obligatorios | M | `services/clientes.py` (`registrar_cliente`, `validar_datos`) · `routes/clientes.py` (`/clientes/nuevo`) · `clientes/formulario.html` | `test_RF01_*` (3) | ✔ |
| RF-02 | Buscar desde el 3.er carácter por nombre, referencia o teléfono | M | `services/clientes.py` (`buscar`) · `/api/clientes` · búsqueda en vivo en `static/js/app.js` | `test_RF02_*`, `test_HU02_*` | ✔ |
| RF-03 | Historial del cliente, del más reciente al más antiguo | M | `/clientes/<id>` (últimos 10) · `clientes/ficha.html` | `test_RF03_*` (2) | ✔ |
| RF-04 | Repetir un pedido anterior, editable antes de confirmar | M | `services/pedidos.py` (`datos_para_repetir`) · `/pedidos/nuevo?repetir=` · `pedido.id_pedido_origen` | `test_RF04_*` (2) | ✔ |
| RF-05 | Registrar pedido con cliente, productos, tipo y total | M | `services/pedidos.py` (`crear_pedido`) · `POST /api/pedidos` · `pedidos/nuevo.html` + `static/js/pedido.js` | `test_RF05_*` | ✔ |
| RF-06 | Buscar productos por nombre o código mientras se escribe | M | `services/productos.py` (`buscar`) · `/api/productos` · filtro en vivo en `pedido.js` (Enter agrega si hay un solo resultado) | `test_RF06_*` | ✔ |
| RF-07 | Resumen de consolidación agrupado por almacén y mostrador | M | `services/pedidos.py` (`agrupar_por_ubicacion`, `iniciar_consolidacion`) · `/pedidos/<id>` · `pedidos/consolidacion.html` (imprimible) | `test_RF07_*`, `test_HU06_*` | ✔ |
| RF-08 | Marcar productos verificados y señalar faltantes | S | `services/pedidos.py` (`marcar_item`, `fijar_marcas`, `verificar`) · `/pedidos/<id>/verificar` · `/api/pedidos/<id>/items/<p>` | `test_RF08_*` (2) | ✔ |
| RF-09 | Registrar la entrega y pasar a «Entregado» | M | `services/pedidos.py` (`entregar`) | `test_RF09_RM01_*`, `test_solo_verificar_*` | ✔ |
| RF-10 | Pedidos en curso con su estado | S | `/pedidos/en-curso` (filtros por estado) · `pedidos/en_curso.html` | `test_RF10_*` | ✔ |
| RF-11 | Productos con código, unidad, ubicación y dos precios | M | `services/productos.py` (`guardar`, `validar`) · `/productos/nuevo`, `/productos/<id>/editar` | `test_RF11_*`, `test_HU09_*`, `test_mayorista_no_puede_*` | ✔ |
| RF-12 | Reporte de ventas por día y cliente, exportable a Excel | C | `services/exportacion.py` (`ventas_por_cliente`, `ventas_xlsx`) · `/reportes/ventas`, `/reportes/ventas.xlsx` | `test_RF12_*` (2) | ✔ |
| RF-13 | Proveedores | W | No se implementa (fuera del alcance de la tesis; trabajo futuro) | — | Trabajo futuro |
| RF-14 | Autenticación con usuario, contraseña y rol | M | `services/usuarios.py` (`autenticar`, con bloqueo tras 5 intentos) · `routes/auth.py` (`solo_propietario`) · `login.html` | `test_RF14_*` (4) | ✔ |

## Requerimientos no funcionales

| ID | Requerimiento | Implementación | Comprobación | Estado |
|---|---|---|---|---|
| RNF-01 | Búsquedas en 2 s o menos con 1 000 clientes y 500 productos | Índices `ix_cliente_nombre`, `ix_cliente_referencia`, `ix_producto_nombre`. Búsqueda limitada a 20 resultados. Catálogo precargado en la pantalla de pedido. | `test_RNF01_*` carga 1 000 clientes y 500 productos y exige p95 ≤ 2 s; pasa en SQLite y en MariaDB. En el navegador, la búsqueda en vivo respondió en 0,43 s. | ✔ |
| RNF-02 | Pedido de 3 productos en 8 interacciones o menos | Pedido nuevo: «Nuevo pedido» en el resultado (1), «Agregar» ×3 (2–4) y «Confirmar» (5), es decir, **5 interacciones**. Pedido habitual: «Ver ficha» (1), «Repetir este pedido» (2) y «Confirmar» (3). | Diseño de pantallas. La prueba de tarea con el propietario se hace en campo. | ✔ (validar en campo) |
| RNF-03 | Trabajador nuevo autónomo con 60 min de capacitación | `docs/MANUAL_USUARIO.md` (guion de 45 min). Registro de capacitación en `/usuarios` (tabla `capacitacion`). | `test_capacitacion_registrada`. La prueba con el trabajador se hace en campo. | ✔ (validar en campo) |
| RNF-04 | Respaldo diario y restauración | `scripts/respaldo.py` usa mysqldump con un usuario de solo respaldo, comprime y guarda 30 días. `scripts/restaurar.py --verificar` restaura en una base temporal y compara los conteos. | Probado en MariaDB: los 7 conteos coinciden. | ✔ |
| RNF-05 | Chrome, Edge y Android de 5" o más | CSS adaptable con cortes en 1100 px y 720 px. En el celular, barra inferior con el total del pedido. Tipografías incluidas en el proyecto, así que funcionan sin internet. | Capturas en Chromium a 1440 px y 390 px. Falta probar en un Android real. | ✔ (validar en campo) |
| RNF-06 | Contraseñas cifradas; el personal no elimina clientes ni pedidos | bcrypt (costo 12). `solo_propietario` en rutas y servicios. CSRF en todos los formularios. Cabeceras CSP, X-Frame-Options y cookies HttpOnly. Usuario de MySQL con privilegios mínimos. | `test_RNF06_*` (2), `test_csrf_*`, `test_cabeceras_*`, `test_redireccion_*` | ✔ |
| RNF-07 | Sin conexión, el pedido no se pierde y no se duplica al sincronizar | Cola en `localStorage` (`app.js`) que se reenvía al reconectar. El servidor ignora el `uuid_cliente` repetido. | `test_RNF07_*`. En el navegador, `e2e_navegador.py` dejó 0 pendientes y 1 solo pedido. | ✔ (con límite: la página debe estar abierta antes de perder la conexión) |

## Reglas del negocio

| ID | Regla | Implementación | Prueba |
|---|---|---|---|
| RN-01 | Un solo registro por teléfono o documento | `UNIQUE(telefono)` y `UNIQUE(documento)` en la base de datos. `validar_datos` muestra el cliente existente. | `test_RN01_*` (2) |
| RN-02 | Todo pedido tiene un cliente o «Cliente general» | `crear_pedido` responde «Seleccione un cliente.». Registro único con `es_cliente_general`. | `test_RN02_*` (2) |
| RN-03 | 10 o más productos distintos, o un saco completo, es mayorista | `services/reglas.py` (`clasificar`). El umbral se configura en `.env`. El servidor recalcula siempre; el navegador solo muestra una vista previa. | `test_RN03_*` (2) |
| RN-04 | Solo el propietario anula pedidos o cambia precios | `anular`, `productos.guardar` y el decorador `solo_propietario` | `test_RN04_*` (2) |
| RN-05 | Total = Σ (cantidad × precio unitario según el tipo) | `reglas.total`, `Pedido.total` y la vista `v_pedido_total`. El precio se guarda en `detalle_pedido.precio_unitario`. | `test_RN05_*`, `test_precio_registrado_no_cambia_*` |

## Requerimientos de medición (tesis)

| ID | Requerimiento | Implementación | Prueba |
|---|---|---|---|
| RM-01 | Hora del servidor al crear, consolidar, verificar y entregar | `creado_en`, `inicio_consolidacion_en`, `verificado_en` y `entregado_en` como `DATETIME(3)`. El CHECK `ck_marcas_tiempo` exige el orden. | `test_RF09_RM01_*` |
| RM-02 | Bitácora con usuario, acción, cliente o pedido, fecha y hora | `services/bitacora.py` y tabla `evento_bitacora` con 19 tipos de evento, incluida la `actividad` de sesión para IUS-06 | `test_RM02_*` (2) |
| RM-03 | Exportar bitácora y pedidos a CSV o Excel | `services/exportacion.py`. Sin datos personales: el cliente aparece como C-0042. El CSV usa «;» y BOM para Excel en español. | `test_RM03_*` (2), `test_HU11_*` |

**Indicadores de la variable independiente.** `services/indicadores.py` y `database/02_consultas_indicadores.sql` calculan IGC-01, IGC-04, IGC-06, IGP-02 por franja, IGP-05/06 e IUS-06. La prueba es `test_indicadores_*`.

**Variable dependiente (ADR-04).** Se mide con cronómetro. Las marcas del sistema solo sirven para verificarla en una submuestra.

## Historias de usuario y caso de uso

| HU | Pantalla o ruta | Prueba principal |
|---|---|---|
| HU-01 Registrar cliente | `/clientes/nuevo` | `test_RF01_*`, `test_RN01_*` |
| HU-02 Buscar cliente | `/clientes/` (en vivo) | `test_RF02_*`, `test_HU02_*` |
| HU-03 Historial | `/clientes/<id>` | `test_RF03_*`, `test_RM02_abrir_historial_*` |
| HU-04 Repetir pedido | Botón «Repetir» de la ficha | `test_RF04_*` |
| HU-05 Registrar pedido | `/pedidos/nuevo` | `test_RF05_*`, `test_RN02_*`, `test_RN03_*`, `test_RN05_*` |
| HU-06 Resumen de consolidación | `/pedidos/<id>` | `test_RF07_*`, `test_HU06_*` |
| HU-07 Verificar y entregar | `/pedidos/<id>/verificar` | `test_RF08_*`, `test_RF09_*` |
| HU-08 Pedidos en curso | `/pedidos/en-curso` | `test_RF10_*` |
| HU-09 Productos y precios | `/productos/` | `test_RF11_*`, `test_HU09_*`, `test_RN04_personal_no_edita_*` |
| HU-10 Iniciar sesión | `/login` | `test_RF14_*` |
| HU-11 Exportar bitácora | `/bitacora/` | `test_RM03_*`, `test_HU11_*` |
| CU-01 Registrar el pedido de un cliente frecuente: flujo básico | Recorrido completo | `tests/e2e_navegador.py` |
| CU-01 flujos alternos 1a, 1b, 4a y 6a | Búsqueda, venta rápida, repetir y confirmar | `test_HU02_*` (1a), `test_RN02_cliente_general` (1b), `test_RF04_producto_no_disponible_*` (4a), `test_RN02_sin_cliente_*` (6a) |

## Decisiones de implementación

| Código | Decisión | Motivo |
|---|---|---|
| DI-01 | Python 3 + Flask + SQLAlchemy, con MySQL 8 o MariaDB 10.6+ | Software libre, corre en Windows con XAMPP y es fácil de mantener. Encaja con el modelo C4 de contenedores de la Sesión 6. |
| DI-02 | El servidor es la fuente de verdad de RN-03 y RN-05 | El navegador muestra una vista previa, pero el tipo y el total se recalculan al guardar. |
| DI-03 | Interpretación de «10 productos» como productos distintos (líneas del pedido) | Coincide con el ejemplo de HU-04 («pedido de 12 productos»). Se puede ajustar con `UMBRAL_MAYORISTA_PRODUCTOS`. **Conviene confirmarlo con el propietario.** |
| DI-04 | «Saco completo» es una cantidad de 1 o más de un producto marcado como saco | Medio saco vendido por kilo no vuelve mayorista el pedido. |
| DI-05 | La consolidación empieza con el botón «Iniciar consolidación», no al abrir la página | La hora de RM-01 marca cuándo realmente empieza a reunir los productos. |
| DI-06 | El borrado de un cliente anonimiza sus datos en lugar de eliminar la fila | Así se cumple la Ley 29733 sin romper el historial de pedidos ni los indicadores. |
| DI-07 | Las exportaciones del estudio llevan códigos, no nombres | Protección de datos personales en el análisis de la tesis. |

## Cambios al modelo de datos de la Sesión 6 (versión 1.0 → 1.1)

| Tabla | Cambio | Para qué |
|---|---|---|
| `usuario` | `intentos_fallidos`, `bloqueado_hasta` | Bloqueo tras 5 intentos fallidos |
| `cliente` | `eliminado_en` y CHECK de consentimiento | Ley 29733 |
| `producto` | `categoria` | Filtros por categoría del catálogo |
| `pedido` | `uuid_cliente` (único) | RNF-07 |
| `pedido` | `con_faltantes` | RF-08 |
| `pedido` | `anulado_en` | RN-04 |
| `evento_bitacora` | Nuevos tipos: `acceso_fallido`, `cliente_actualizado`, `cliente_eliminado`, `producto_registrado`, `precio_actualizado`, `usuario_creado`, `capacitacion_registrada` | Registro de los nuevos eventos |
