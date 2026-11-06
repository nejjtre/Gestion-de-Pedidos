-- =====================================================================
-- Sistema de gestión de clientes · La Casa del Arroz Jesús (Huánuco)
-- "De la chacra a la olla"
-- Modelo relacional en 3FN · MySQL 8.0 (compatible con MariaDB 10.6+)
-- Versión 1.1 (parte del modelo 1.0 de la Sesión 6)
--
-- Cambios respecto a la versión 1.0 (Sesión 6):
--   usuario.intentos_fallidos, usuario.bloqueado_hasta  -> bloqueo tras 5 intentos (RF-14, RNF-06)
--   cliente.eliminado_en                                -> borrado de datos personales (Ley 29733)
--   pedido.uuid_cliente                                 -> sin duplicados al sincronizar (RNF-07)
--   pedido.con_faltantes, pedido.anulado_en             -> entrega con faltantes (RF-08) y anulación (RN-04)
--   evento_bitacora.tipo_evento                         -> eventos de productos, precios y accesos
--
-- Ejecutar después de 00_crear_base_y_usuarios.sql:
--     mysql -u root -p gestion_clientes < database/01_esquema.sql
-- =====================================================================
USE gestion_clientes;

-- D5 Usuarios (RF-14, RNF-06)
CREATE TABLE IF NOT EXISTS usuario (
  id_usuario         INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre             VARCHAR(80)  NOT NULL,
  usuario            VARCHAR(30)  NOT NULL UNIQUE,
  password_hash      VARCHAR(255) NOT NULL,                      -- bcrypt; nunca texto plano (RNF-06)
  rol                ENUM('propietario','personal') NOT NULL DEFAULT 'personal',
  activo             BOOLEAN      NOT NULL DEFAULT TRUE,
  intentos_fallidos  TINYINT UNSIGNED NOT NULL DEFAULT 0,
  bloqueado_hasta    DATETIME     NULL,
  creado_en          DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- D1 Clientes (RF-01, RN-01, Ley 29733)
CREATE TABLE IF NOT EXISTS cliente (
  id_cliente            INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  nombre                VARCHAR(100) NOT NULL,
  documento             VARCHAR(12)  NULL UNIQUE,               -- DNI o RUC (opcional)
  referencia            VARCHAR(120) NULL,                      -- p. ej. "Puesto 112, Mercado Modelo"
  telefono              VARCHAR(15)  NULL UNIQUE,               -- RN-01: no se repite
  tipo                  ENUM('minorista','mayorista') NOT NULL DEFAULT 'minorista',
  es_cliente_general    BOOLEAN      NOT NULL DEFAULT FALSE,    -- un único "Cliente general" (RN-02)
  consentimiento_datos  BOOLEAN      NOT NULL DEFAULT FALSE,
  fecha_consentimiento  DATETIME     NULL,
  creado_en             DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  creado_por            INT UNSIGNED NOT NULL,
  eliminado_en          DATETIME     NULL,                      -- datos personales borrados a pedido del titular
  CONSTRAINT fk_cliente_usuario FOREIGN KEY (creado_por) REFERENCES usuario(id_usuario),
  CONSTRAINT ck_cliente_contacto CHECK (es_cliente_general OR eliminado_en IS NOT NULL
                                        OR documento IS NOT NULL OR telefono IS NOT NULL OR referencia IS NOT NULL),
  CONSTRAINT ck_cliente_consentimiento CHECK (es_cliente_general OR eliminado_en IS NOT NULL OR consentimiento_datos),
  INDEX ix_cliente_nombre (nombre),                             -- RNF-01: búsqueda <= 2 s
  INDEX ix_cliente_referencia (referencia)
) ENGINE=InnoDB;

-- D3 Productos (RF-11, RN-03)
CREATE TABLE IF NOT EXISTS producto (
  id_producto       INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  codigo            VARCHAR(20)  NOT NULL UNIQUE,
  nombre            VARCHAR(100) NOT NULL,
  categoria         VARCHAR(30)  NOT NULL DEFAULT 'Abarrotes',  -- Arroz, Azúcar, Aceites, Abarrotes, Lácteos
  unidad_venta      VARCHAR(20)  NOT NULL,                      -- saco 50 kg, bolsa 5 kg, unidad, lata
  es_saco           BOOLEAN      NOT NULL DEFAULT FALSE,        -- RN-03: un saco completo vuelve mayorista el pedido
  ubicacion         ENUM('almacen','mostrador') NOT NULL,       -- RF-07: agrupación del resumen
  precio_minorista  DECIMAL(10,2) NOT NULL,
  precio_mayorista  DECIMAL(10,2) NOT NULL,
  activo            BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT ck_precios CHECK (precio_minorista > 0 AND precio_mayorista > 0 AND precio_mayorista <= precio_minorista),
  INDEX ix_producto_nombre (nombre)
) ENGINE=InnoDB;

-- D2 Pedidos (RF-05, RF-09, RM-01)
CREATE TABLE IF NOT EXISTS pedido (
  id_pedido                INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  numero                   VARCHAR(12)  NOT NULL UNIQUE,        -- P-2027-00001
  uuid_cliente             CHAR(36)     NULL UNIQUE,            -- RNF-07: el mismo pedido no se guarda dos veces
  id_cliente               INT UNSIGNED NOT NULL,               -- RN-02: un solo cliente o "Cliente general"
  id_usuario               INT UNSIGNED NOT NULL,
  id_pedido_origen         INT UNSIGNED NULL,                   -- RF-04: pedido repetido
  tipo                     ENUM('minorista','mayorista') NOT NULL,
  estado                   ENUM('registrado','en_consolidacion','verificado','entregado','anulado') NOT NULL DEFAULT 'registrado',
  con_faltantes            BOOLEAN      NOT NULL DEFAULT FALSE, -- RF-08: entregado con productos sin verificar
  creado_en                DATETIME(3)  NOT NULL DEFAULT CURRENT_TIMESTAMP(3),  -- RM-01 (hora del servidor)
  inicio_consolidacion_en  DATETIME(3)  NULL,
  verificado_en            DATETIME(3)  NULL,
  entregado_en             DATETIME(3)  NULL,
  anulado_en               DATETIME(3)  NULL,
  CONSTRAINT fk_pedido_cliente FOREIGN KEY (id_cliente) REFERENCES cliente(id_cliente),
  CONSTRAINT fk_pedido_usuario FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
  CONSTRAINT fk_pedido_origen  FOREIGN KEY (id_pedido_origen) REFERENCES pedido(id_pedido),
  CONSTRAINT ck_marcas_tiempo CHECK ((inicio_consolidacion_en IS NULL OR inicio_consolidacion_en >= creado_en)
                                 AND (verificado_en IS NULL OR verificado_en >= inicio_consolidacion_en)
                                 AND (entregado_en IS NULL OR entregado_en >= verificado_en)),
  INDEX ix_pedido_cliente_fecha (id_cliente, creado_en),        -- RF-03: historial
  INDEX ix_pedido_estado (estado)                               -- RF-10: pedidos en curso
) ENGINE=InnoDB;

-- Resuelve la relación N:M pedido–producto
CREATE TABLE IF NOT EXISTS detalle_pedido (
  id_pedido        INT UNSIGNED NOT NULL,
  id_producto      INT UNSIGNED NOT NULL,
  cantidad         DECIMAL(10,2) NOT NULL,
  precio_unitario  DECIMAL(10,2) NOT NULL,                      -- precio vigente al registrar (RN-03)
  verificado       BOOLEAN NOT NULL DEFAULT FALSE,              -- RF-08
  PRIMARY KEY (id_pedido, id_producto),
  CONSTRAINT fk_detalle_pedido   FOREIGN KEY (id_pedido)   REFERENCES pedido(id_pedido) ON DELETE CASCADE,
  CONSTRAINT fk_detalle_producto FOREIGN KEY (id_producto) REFERENCES producto(id_producto),
  CONSTRAINT ck_cantidad CHECK (cantidad > 0 AND precio_unitario > 0)
) ENGINE=InnoDB;

-- D4 Bitácora (RM-02): fuente de los instrumentos IGC, IGP e IUS
CREATE TABLE IF NOT EXISTS evento_bitacora (
  id_evento    BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_usuario   INT UNSIGNED NOT NULL,
  tipo_evento  ENUM('inicio_sesion','cierre_sesion','acceso_fallido','actividad',
                    'cliente_registrado','cliente_actualizado','cliente_eliminado','historial_abierto',
                    'pedido_registrado','pedido_repetido','consolidacion_iniciada','pedido_verificado',
                    'pedido_entregado','pedido_anulado','producto_registrado','precio_actualizado',
                    'usuario_creado','capacitacion_registrada','exportacion') NOT NULL,
  id_cliente   INT UNSIGNED NULL,
  id_pedido    INT UNSIGNED NULL,
  ocurrido_en  DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
  detalle      VARCHAR(255) NULL,
  CONSTRAINT fk_evento_usuario FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
  CONSTRAINT fk_evento_cliente FOREIGN KEY (id_cliente) REFERENCES cliente(id_cliente),
  CONSTRAINT fk_evento_pedido  FOREIGN KEY (id_pedido)  REFERENCES pedido(id_pedido),
  INDEX ix_evento_fecha (ocurrido_en),
  INDEX ix_evento_usuario_fecha (id_usuario, ocurrido_en)
) ENGINE=InnoDB;

-- Capacitación del personal (IUS-01 a IUS-03, RNF-03)
CREATE TABLE IF NOT EXISTS capacitacion (
  id_capacitacion  INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
  id_usuario       INT UNSIGNED NOT NULL,
  fecha            DATE NOT NULL,
  duracion_min     SMALLINT UNSIGNED NOT NULL,
  tema             VARCHAR(120) NOT NULL,
  acta_ref         VARCHAR(30) NULL,
  CONSTRAINT fk_capacitacion_usuario FOREIGN KEY (id_usuario) REFERENCES usuario(id_usuario),
  CONSTRAINT ck_duracion CHECK (duracion_min BETWEEN 1 AND 480)
) ENGINE=InnoDB;

-- RN-05: el total es un dato derivado; se calcula en una vista (no se almacena, 3FN)
CREATE OR REPLACE VIEW v_pedido_total AS
SELECT p.id_pedido, p.numero, p.tipo, p.estado, SUM(d.cantidad * d.precio_unitario) AS total
FROM pedido p JOIN detalle_pedido d ON d.id_pedido = p.id_pedido
GROUP BY p.id_pedido, p.numero, p.tipo, p.estado;
