# Gestion-de-Pedidos
Curso de Seminario de Tesis II, conforme a la presentación del avance del proyecto de presentacion de tesis.

# Sistema de gestión de clientes · La Casa del Arroz Jesús

*De la chacra a la olla*

Este es el sistema web de la tesis *Efecto de un sistema de gestión de clientes en tiempos de procesamiento de pedidos, Casa del Arroz Jesus, Huánuco, 2027*. Con él se puede:

- registrar y buscar clientes;
- ver su historial y repetir su pedido habitual;
- registrar pedidos con el precio minorista o mayorista aplicado solo;
- consolidar, verificar y entregar pedidos;
- llevar una bitácora con las marcas de tiempo que alimentan los instrumentos IGC, IGP e IUS.

| Capa | Tecnología |
|---|---|
| Servidor | Python 3.10+ con Flask 3 |
| Base de datos | MySQL 8.0 o MariaDB 10.4+ (por ejemplo, la de XAMPP) |
| Interfaz | HTML, CSS y JavaScript sin librerías externas; las tipografías vienen incluidas, así que funciona sin internet |

Para la relación completa entre requerimientos, código y pruebas, vea [`docs/TRAZABILIDAD.md`](docs/TRAZABILIDAD.md). Para capacitar al personal, use [`docs/MANUAL_USUARIO.md`](docs/MANUAL_USUARIO.md).

---

## 1. Qué contiene

```
casa-del-arroz-jesus/
├── run.py                      punto de entrada (flask --app run …)
├── .env.example                plantilla de configuración y credenciales
├── requirements.txt            dependencias
├── database/
│   ├── 00_crear_base_y_usuarios.sql   base gestion_clientes + usuarios MySQL (app y respaldo)
│   ├── 01_esquema.sql                 7 tablas en 3FN + vista v_pedido_total (modelo v1.1)
│   ├── 02_consultas_indicadores.sql   consultas IGC, IGP, IUS y verificación de O₂
│   └── docker-init/                   lo mismo, para Docker
├── app/
│   ├── config.py               lee .env (conexión, seguridad, reglas)
│   ├── models.py               tablas como clases (SQLAlchemy)
│   ├── services/               reglas del negocio: clientes, pedidos, productos,
│   │                           usuarios, bitácora, indicadores, exportación
│   ├── routes/                 pantallas y API JSON
│   ├── templates/              pantallas (diseño del mockup)
│   └── static/                 CSS, JavaScript, logo y tipografías
├── scripts/
│   ├── respaldo.py             respaldo diario (RNF-04)
│   └── restaurar.py            restauración y verificación del respaldo
├── tests/                      58 pruebas automáticas + prueba en navegador
└── docs/                       trazabilidad y manual de uso
```

**Cómo se conectan las piezas.** Es el mismo modelo C4 de la Sesión 6:

1. El navegador (pantallas y JavaScript) llama a las rutas de Flask: páginas y `/api/...`.
2. Las rutas llaman a los **servicios**, que aplican RN-01 a RN-05 y escriben la bitácora.
3. Los servicios usan los **modelos**, que guardan en MySQL con el usuario `casa_arroz_app`.

## 2. Credenciales: quién es quién

| Credencial | Dónde se define | Para qué |
|---|---|---|
| `root` de MySQL | Al instalar MySQL o XAMPP | Solo para crear la base, los usuarios y restaurar respaldos |
| `casa_arroz_app` | `00_crear_base_y_usuarios.sql` y `DB_USER`/`DB_PASSWORD` en `.env` | La aplicación lee y escribe datos. **No puede** crear ni borrar tablas (mínimo privilegio). |
| `casa_arroz_respaldo` | `00_crear_base_y_usuarios.sql` y `BACKUP_DB_*` en `.env` | Solo para `mysqldump` |
| Usuarios del sistema (propietario y personal) | `flask --app run seed` y la pantalla **Usuarios** | Entrar al sistema. Las contraseñas se guardan cifradas con bcrypt. |

> **Antes de instalar**, cambie las contraseñas de ejemplo (`CambieEstaClave#…`) en `00_crear_base_y_usuarios.sql` y ponga las mismas en `.env`. El archivo `.env` no se comparte ni se sube a GitHub (ya está en `.gitignore`).

## 3. Instalación en Windows con XAMPP (recomendada para la tienda)

1. **Instale** [Python 3.12](https://www.python.org/downloads/) marcando *Add python.exe to PATH*. Luego instale XAMPP y encienda **MySQL** en el panel de XAMPP.
2. **Cree la base y las tablas.** Abra *Shell* en el panel de XAMPP:
   ```
   cd C:\casa-del-arroz-jesus
   mysql -u root -p < database\00_crear_base_y_usuarios.sql
   mysql -u root -p gestion_clientes < database\01_esquema.sql
   ```
   El usuario `root` de XAMPP viene sin contraseña: pulse Enter cuando la pida. Conviene asignarle una.
3. **Prepare Python.** En PowerShell, dentro de la carpeta del proyecto:
   ```
   python -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   notepad .env
   ```
   En el `.env` complete `DB_PASSWORD`, `BACKUP_DB_PASSWORD`, `SECRET_KEY` y `ADMIN_CLAVE`.
4. **Compruebe la conexión y cargue los datos iniciales:**
   ```
   flask --app run probar-conexion
   flask --app run seed
   ```
   - `seed` crea al propietario, el «Cliente general» y un catálogo de 12 productos con **precios de ejemplo**: cámbielos por los reales en **Productos y precios**.
   - Para practicar, use `flask --app run seed --demo`, que agrega clientes y pedidos **ficticios** y el usuario `atencion`.
   - En una instalación real, no use `--demo`.
5. **Inicie el sistema para la red de la tienda:**
   ```
   waitress-serve --listen=0.0.0.0:8000 run:app
   ```
   - En la computadora, abra `http://localhost:8000`.
   - En un celular conectado al mismo Wi-Fi, abra `http://IP-DE-LA-PC:8000`. Puede ver la IP con `ipconfig`.
   - Windows pedirá permiso en el firewall: permita las redes privadas.
6. **Revise la hora.** La computadora debe estar en la zona horaria *(UTC-05:00) Bogotá, Lima, Quito*. Las marcas de tiempo (RM-01) usan la hora del servidor.

**Si solo quiere probarlo sin MySQL** (en PowerShell):

```
$env:DATABASE_URL="sqlite:///practica.db"
flask --app run init-db
flask --app run seed --demo
flask --app run run
```

## 4. Instalación en Linux o con Docker

**Linux (Ubuntu o Debian):**

```
sudo apt install python3-venv mysql-server      # o mariadb-server
sudo mysql < database/00_crear_base_y_usuarios.sql
sudo mysql gestion_clientes < database/01_esquema.sql
python3 -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env && nano .env
flask --app run probar-conexion && flask --app run seed
waitress-serve --listen=0.0.0.0:8000 run:app
```

**Docker** (MySQL 8 y la aplicación juntos):

1. Cambie las contraseñas en `database/docker-init/00_usuarios.sql` y en `.env`. Deben coincidir.
2. Ejecute:
   ```
   docker compose up -d --build
   docker compose exec app flask --app run seed
   ```
3. Abra `http://localhost:8000`.

## 5. Respaldo automático (RNF-04)

Para un respaldo manual:

```
python scripts\respaldo.py
```

Esto crea `respaldos\gestion_clientes_AAAA-MM-DD_HHMM.sql.gz` y conserva los últimos 30 días.

**Programarlo cada día a las 21:30 en Windows** (una sola vez, en PowerShell como administrador):

```
schtasks /create /sc daily /st 21:30 /tn "Respaldo Casa del Arroz" /tr "C:\casa-del-arroz-jesus\.venv\Scripts\python.exe C:\casa-del-arroz-jesus\scripts\respaldo.py"
```

En XAMPP, agregue al `.env` la línea `MYSQLDUMP_PATH=C:\xampp\mysql\bin\mysqldump.exe`.

**Comprobar un respaldo sin tocar los datos en uso** (recomendado una vez al mes):

```
python scripts\restaurar.py respaldos\gestion_clientes_2027-03-13_2130.sql.gz --verificar
```

Pide la contraseña de `root`, restaura el respaldo en una base temporal y compara las 7 tablas.

**Restaurar de verdad:** use el mismo comando sin `--verificar`. Pide escribir `RESTAURAR` antes de reemplazar los datos.

Guarde además una copia de la carpeta `respaldos` fuera de la computadora, en una USB o en la nube.

## 6. Pruebas

```
pip install -r requirements-dev.txt
python -m pytest                     # 58 pruebas sobre SQLite en memoria
```

**En MySQL o MariaDB.** Use una base vacía, solo para pruebas:

```
$env:PRUEBAS_DATABASE_URL="mysql+pymysql://usuario:clave@127.0.0.1/gestion_clientes_prueba"
python -m pytest
```

**Prueba en el navegador.** Con el sistema corriendo y cargado con `seed --demo`:

```
playwright install chromium
python tests\e2e_navegador.py http://127.0.0.1:8000 propietario <clave>
```

Cada prueba lleva en su nombre el código del requerimiento que comprueba, por ejemplo `test_RN03_un_saco_completo_vuelve_mayorista`.

## 7. Reglas que conviene confirmar con el propietario

- **«10 productos o más» (RN-03).** Se interpretó como 10 productos **distintos** en el pedido. Se cambia con `UMBRAL_MAYORISTA_PRODUCTOS` en `.env`.
- **Saco completo.** Un producto marcado como «saco» en una cantidad de 1 o más vuelve mayorista el pedido.
- **Precios y catálogo.** Los de `seed` son de ejemplo.

## 8. Medición de la tesis

- Las marcas de tiempo del sistema (RM-01) y la bitácora (RM-02) alimentan los instrumentos de la variable independiente: IGC, IGP e IUS. Se ven en **Bitácora y exportación** y se exportan sin datos personales (RM-03).
- La **variable dependiente** (tiempo de registro y de consolidación-despacho) se mide con **cronómetro** (ADR-04). Las horas del sistema solo sirven para verificarla en una submuestra.
- La versión del sistema debe quedar **congelada** desde el inicio de la intervención hasta el fin de O₂.
