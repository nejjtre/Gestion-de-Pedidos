-- =====================================================================
-- Sistema de gestión de clientes · La Casa del Arroz Jesús (Huánuco)
-- Paso 0: crear la base de datos y los usuarios de conexión
-- Ejecutar UNA sola vez como administrador de MySQL (root):
--     mysql -u root -p < database/00_crear_base_y_usuarios.sql
--
-- IMPORTANTE: cambie las contraseñas de ejemplo antes de ejecutar y
-- copie las mismas en el archivo .env (DB_PASSWORD y BACKUP_DB_PASSWORD).
-- Nunca suba el archivo .env a un repositorio.
-- =====================================================================
CREATE DATABASE IF NOT EXISTS gestion_clientes
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

-- Usuario de la aplicación: solo lectura y escritura de datos (mínimo privilegio).
-- No puede crear ni borrar tablas.
CREATE USER IF NOT EXISTS 'casa_arroz_app'@'localhost' IDENTIFIED BY 'CambieEstaClave#App2027';
GRANT SELECT, INSERT, UPDATE, DELETE ON gestion_clientes.* TO 'casa_arroz_app'@'localhost';

-- Usuario de respaldo (RNF-04): solo lo necesario para mysqldump.
CREATE USER IF NOT EXISTS 'casa_arroz_respaldo'@'localhost' IDENTIFIED BY 'CambieEstaClave#Resp2027';
GRANT SELECT, LOCK TABLES, SHOW VIEW, TRIGGER, EVENT ON gestion_clientes.* TO 'casa_arroz_respaldo'@'localhost';

-- Si la aplicación corre en otro equipo o en Docker, cree además el usuario
-- con el host correspondiente, por ejemplo 'casa_arroz_app'@'%'.

FLUSH PRIVILEGES;
