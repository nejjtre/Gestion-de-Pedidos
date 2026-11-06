-- =====================================================================
-- Consultas de los indicadores de la variable independiente
-- (instrumentos IGC, IGP e IUS) y verificación de O2 (RM-01)
-- La aplicación calcula lo mismo en app/services/indicadores.py;
-- estas consultas sirven para revisarlo directamente en MySQL.
--
-- Parámetros: @dia (DATE), @ini y @fin (DATETIME de la franja)
--   SET @dia = '2027-03-13';
--   SET @ini = '2027-03-13 08:00:00', @fin = '2027-03-13 10:00:00';
-- =====================================================================
USE gestion_clientes;

-- IGC-01: clientes nuevos registrados en la jornada
SELECT COUNT(*) AS igc01 FROM cliente
WHERE DATE(creado_en) = @dia AND es_cliente_general = FALSE;

-- IGC-04: aperturas del historial, una vez por cliente cada 5 minutos
SELECT COUNT(*) AS igc04 FROM (
  SELECT id_cliente, FLOOR(UNIX_TIMESTAMP(ocurrido_en) / 300) AS bloque
  FROM evento_bitacora
  WHERE tipo_evento = 'historial_abierto' AND DATE(ocurrido_en) = @dia
  GROUP BY id_cliente, bloque) AS t;

-- IGC-06: pedidos repetidos desde el historial en la jornada
SELECT COUNT(*) AS igc06 FROM pedido
WHERE id_pedido_origen IS NOT NULL AND DATE(creado_en) = @dia;

-- IGP-02: pedidos entregados en la franja (registrados en el sistema)
SELECT COUNT(*) AS igp02 FROM pedido
WHERE entregado_en BETWEEN @ini AND @fin AND estado = 'entregado';

-- IGP-05 / IGP-06: pedidos consolidados por tipo en la jornada
SELECT tipo, COUNT(*) AS consolidados FROM pedido
WHERE DATE(inicio_consolidacion_en) = @dia GROUP BY tipo;

-- IUS-06: uso activo (suma de intervalos entre eventos consecutivos < 10 min) por usuario y jornada
SELECT id_usuario, ROUND(SUM(CASE WHEN dif_seg < 600 THEN dif_seg ELSE 0 END) / 60, 1) AS uso_activo_min
FROM (
  SELECT id_usuario,
         TIMESTAMPDIFF(SECOND, LAG(ocurrido_en) OVER (PARTITION BY id_usuario ORDER BY ocurrido_en), ocurrido_en) AS dif_seg
  FROM evento_bitacora WHERE DATE(ocurrido_en) = @dia) AS e
GROUP BY id_usuario;

-- Verificación de O2 (RM-01): tiempos según las marcas del sistema.
-- Solo para contrastar con el cronómetro en una submuestra: la VD se mide con cronómetro (ADR-04).
SELECT numero, tipo,
       TIMESTAMPDIFF(SECOND, inicio_consolidacion_en, entregado_en) / 60 AS consolidacion_y_despacho_min
FROM pedido WHERE estado = 'entregado' AND DATE(creado_en) = @dia;
