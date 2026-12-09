# Cooltra: motosharing y flotas · Proyecto final AE03 (grupo 5)
Cooltra alquila motos eléctricas por minutos en Madrid, Barcelona y Valencia, y alquila flotas por meses a empresas, administraciones y cuerpos de seguridad. En este proyecto los alquileres y contratos van a PostgreSQL, las valoraciones e incidencias que los usuarios mandan desde la app van a MongoDB y la telemetría de los vehículos va a un lago de datos con DuckDB. Con esas tres piezas respondemos a siete preguntas de negocio, desde qué ciudad tiene más alquileres hasta qué motos libres hay ahora cerca de un usuario.
 
Grupo 5: Hugo Cortijo Rodríguez · Elena Silva Gallo · Hugo Fernández Cartea · Pablo Ferreño Godoy · Mario Rodríguez Crespo
> Cooltra es una empresa real, pero los datos de este repositorio no son suyos. Se generan con un script hecho con ayuda de IA y el volumen es un supuesto del grupo. Ninguna cifra refleja la actividad real de la empresa.
 
## Requisitos
- Python 3.10 o posterior (lo probamos con Python 3.13)
- `pip install -r requirements.txt` (duckdb 2.x, pandas 3.0–3.1 y pymongo 4.x)
- Solo para la parte de PostgreSQL y MongoDB: el cliente `psql` y una base PostgreSQL y otra MongoDB (Neon y Atlas, o locales)
- La parte de MongoDB está escrita en Python con pymongo, así que no hacen falta mongosh ni las MongoDB Database Tools
 
## Ejecutar el prototipo (un solo comando, desde un lago vacío)
```bash
pip install -r requirements.txt
bash prototipo.sh
```
Borra `datos/`, `lago/` y `resultados/`, genera los datos con semilla fija, mete en la telemetría los errores típicos de los dispositivos, monta bronze → silver → gold con DuckDB y responde a las siete preguntas leyendo solo del lago. La salida sale en pantalla y se guarda en `resultados/lago.txt`. Para la pregunta f sobre otro vehículo: `bash prototipo.sh BCN-0005`.
 
Funciona igual en Linux, macOS y GitHub Codespaces. En Windows se lanza desde Git Bash o WSL. Desde PowerShell, si `python` no se reconoce, se usa `py` y se lanzan los tres pasos a mano:
```powershell
py -m pip install -r requirements.txt
py GeneradorDatos/01_generar_datos.py
py GeneradorDatos/01b_errores_telemetria.py
py Etapas/09_lago.py
```
 
## Las preguntas
| | Pregunta | Tipo | Dónde se responde |
|---|---|---|---|
| a | ¿Qué ciudad tiene más alquileres por minutos y cuál es su duración media? | Resumen | PostgreSQL y lago |
| b | ¿Qué perfil de cliente, particular o profesional, genera más ingresos por vehículo? | Resumen | PostgreSQL y lago |
| c | ¿Cómo evoluciona la demanda por franja horaria y día de la semana en cada ciudad? | Resumen | PostgreSQL y lago |
| d | ¿Qué ciudades con más valoraciones negativas e incidencias de batería o avería tienen también menos alquileres completados? | Cruce de fuentes | Lago |
| e | ¿Qué clientes de flota registran más incidencias por vehículo contratado? | Cruce de fuentes | Lago |
| f | ¿Cuál es el historial de alquileres, valoraciones e incidencias de un vehículo, ordenado por fecha? | Detalle | Lago |
| g | ¿Qué motos libres hay ahora a menos de 500 m del usuario y con más del 30 % de batería? | En segundos | MongoDB y lago |
 
Criterios que hemos fijado nosotros:
- a: la duración media no cuenta los alquileres cancelados, que duran 0 minutos.
- b: ingresos por vehículo = ingresos del perfil / vehículos distintos que ha usado ese perfil.
- c: la franja es la hora de inicio; se da la media de alquileres por día, porque en un mes no todos los días de la semana salen las mismas veces.
- d: una valoración es negativa si vale 1 o 2; solo cuentan las incidencias de alquileres, y se dan también por cada 1.000 alquileres.
- e: incidencias por vehículo = incidencias de los vehículos del cliente / vehículos contratados.
- f: por defecto, el vehículo MAD-0001.
- g: el usuario de ejemplo está en el centro de Madrid (40.4168, -3.7038) y solo se devuelven motos de sharing.
 
## Los datos
Son sintéticos y los escribe `GeneradorDatos/01_generar_datos.py` (solo biblioteca estándar, semilla 42), a 1/20 del volumen supuesto y para octubre de 2026. Después, `01b_errores_telemetria.py` mete en la telemetría unos 500 mensajes reenviados, 60 con batería imposible (-1 o 255) y 60 sin GPS (posición 0, 0), para que silver tenga algo que limpiar. No se suben al repositorio: se regeneran iguales cada vez. Para generarlos sin montar el lago:
```bash
python GeneradorDatos/01_generar_datos.py
python GeneradorDatos/01b_errores_telemetria.py
```
| Carpeta o fichero | Contenido | Para qué |
|---|---|---|
| `datos/*.csv` | 7 tablas: ciudades (3), usuarios (3.000), vehiculos (400), alquileres (22.500), clientes_flota (20), contratos (20) y contrato_vehiculo (100) | PostgreSQL y bronze |
| `datos/valoraciones.json` | 4.294 valoraciones, nota de 1 a 5 | MongoDB y bronze |
| `datos/incidencias.json` | 621 incidencias con campos opcionales (categoría, fotos, coordenadas, batería, respuesta de soporte) | MongoDB y bronze |
| `datos/incidencias_etiquetadas.json` | las mismas, con su etiqueta (batería, avería u otra); la escribe `04_etiquetar_incidencias.py` | MongoDB |
| `datos/estado_actual.json` | último estado de cada vehículo en GeoJSON; lo escribe `05_estado_actual.py` | MongoDB (pregunta g) |
| `lago/telemetria/fecha=2026-10-30/hora=23/` | la última hora de telemetría en JSON Lines: 400 vehículos × 60 minutos, más los errores de `01b` | bronze |
 
## El lago: bronze, silver y gold
`Etapas/09_lago.py` borra el lago, lo monta otra vez con DuckDB y responde a las siete preguntas.
- Bronze: los ficheros tal como llegan, pasados a Parquet sin tocarlos, con la hora de entrada de cada fila. La telemetría queda partida por fecha y hora.
- Silver: cada columna con su tipo y nueve reglas de calidad. Cada regla dice cuántas filas quita.
- Gold: `gold_ciudad` (preguntas a y d) y `gold_cliente_flota` (pregunta e). El resto se responde sobre silver.
 
| Regla | Tabla | Qué comprueba |
|---|---|---|
| R1 | alquileres | `fin >= inicio` |
| R2 | alquileres | estado completado, cancelado o interrumpido |
| R3 | alquileres | el vehículo y el usuario existen |
| R4 | valoraciones | nota entre 1 y 5 |
| R5 | valoraciones | sin `valoracion_id` repetido |
| R6 | incidencias | lleva `alquiler_id` o `contrato_id`, no los dos |
| R7 | telemetría | batería entre 0 y 100 |
| R8 | telemetría | posición dentro de España (sin GPS 0, 0) |
| R9 | telemetría | sin mensajes repetidos (vehículo y minuto) |
 
## PostgreSQL (Neon)
DBeaver no ejecuta las órdenes `\copy` con las que `02_relacional.sql` carga los CSV, así que la creación y la carga se hacen con `psql`, desde la raíz del repositorio y con la cadena de conexión de Neon (Dashboard → Connect → Connection string):
1. Generar los datos (apartado «Los datos»).
2. `psql "<cadena de conexión de Neon>" -f Etapas/02_relacional.sql` (borra las tablas si existían, las crea en 3FN con sus restricciones e índices y carga los CSV)
3. `Etapas/03_consultas_sql.sql` (las consultas a, b y c), desde DBeaver con cada consulta seleccionada y Ctrl + Intro, o con `psql "<cadena>" -f Etapas/03_consultas_sql.sql`
 
## MongoDB (Atlas)
La cadena de conexión de Atlas (Connect → Drivers) se pasa en la variable `MONGO_URI`, con el nombre de la base detrás del servidor: `mongodb+srv://<usuario>:<contraseña>@<clúster>.mongodb.net/cooltra?retryWrites=true`. En PowerShell: `$env:MONGO_URI="<cadena>"`; en Bash: `export MONGO_URI="<cadena>"`. Todos los comandos se lanzan desde la raíz del repositorio.
1. Generar los datos (apartado «Los datos») y prepararlos: `python Mongo/04_etiquetar_incidencias.py` y `python Mongo/05_estado_actual.py`.
2. `python Mongo/cargar_mongodb.py` (carga valoraciones, incidencias y estado_actual, sustituyendo lo que hubiera)
3. `python Mongo/06_mongodb.py` (índice 2dsphere y pregunta g con `$geoNear`)
4. `python Mongo/08_mongodb_seccion3.py` (validadores `$jsonSchema`, prueba con tres documentos incorrectos, pipelines de g y f con su explain e índices). Se puede lanzar por bloques: `python Mongo/08_mongodb_seccion3.py 3` ejecuta solo el bloque 3.
 
Para cambiar los validadores con `collMod`, el usuario de Atlas necesita el rol Atlas admin. Los mismos pasos 3 y 4 están en `Mongo/06_mongodb.js` y `Mongo/08_mongodb_seccion3.js` para la consola de Compass (`>_ MONGOSH`): se pega cada bloque por separado, empezando por el bloque 0. Con ellos se hicieron las capturas de Atlas de la memoria. La cadena de conexión se queda en la terminal o en Compass; nunca va al repositorio (el `.gitignore` excluye `.env`).
 
## Recorrido completo en un solo comando
Con las dos bases en marcha, `ejecutar.sh` hace todo lo anterior en orden y termina montando el lago:
```bash
PGDB="<base o cadena de PostgreSQL>" MONGO_URI="<cadena de MongoDB con /cooltra>" bash ejecutar.sh
```
Sin variables usa `cooltra` y `mongodb://localhost:27017/cooltra`. Como borra y vuelve a crear tablas y colecciones, se puede ejecutar tantas veces como haga falta. Los pasos son:
1. Genera los datos y mete los errores en la telemetría.
2. Crea la base relacional y responde a a, b y c.
3. Etiqueta las incidencias, calcula el último estado y carga MongoDB.
4. Responde a g.
5. Lanza las comprobaciones de `08_mongodb_seccion3.py`.
6. Exporta las tablas de PostgreSQL (`\copy`) y las colecciones de MongoDB (`exportar_mongodb.py`) a `lago/exportaciones/` y responde a d, e y f con pandas (`07_cruce.py`).
7. Monta el lago con `09_lago.py`.
 
## Resultados
`datos/`, `lago/` y `resultados/` no se suben a GitHub (están en `.gitignore`), porque los scripts las crean de nuevo. Las respuestas quedan en `resultados/`:
 
| Fichero | Contenido | Lo escribe |
|---|---|---|
| `resultados/lago.txt` | las siete preguntas desde el lago | `prototipo.sh` y `ejecutar.sh` |
| `resultados/a_b_c.txt` | a, b y c en PostgreSQL | `ejecutar.sh` |
| `resultados/g.txt` | g en MongoDB | `ejecutar.sh` |
| `resultados/mongodb_seccion3.txt` | validadores, pipelines y explain | `ejecutar.sh` |
| `resultados/d_e_f.txt` | d, e y f cruzando las dos bases | `ejecutar.sh` |
 
## Estructura
- `prototipo.sh`: prototipo del lago con un solo comando, desde cero
- `ejecutar.sh`: recorrido completo (PostgreSQL, MongoDB y lago)
- `requirements.txt`: paquetes de Python (duckdb, pandas, pymongo)
- `GeneradorDatos/01_generar_datos.py`: generador de datos (semilla 42, escala 1/20)
- `GeneradorDatos/01b_errores_telemetria.py`: errores en la telemetría (reenvíos, baterías imposibles y GPS sin señal)
- `Etapas/02_relacional.sql`: modelo relacional en 3FN, restricciones, índices y carga de los CSV
- `Etapas/03_consultas_sql.sql`: preguntas a, b y c (CTE, funciones de ventana y GROUPING SETS)
- `Etapas/07_cruce.py`: preguntas d, e y f sobre las exportaciones de las dos bases (pandas)
- `Etapas/09_lago.py`: lago con DuckDB (bronze, silver con las reglas R1-R9 y gold) y las siete preguntas
- `Mongo/conexion.py`: conexión a MongoDB desde MONGO_URI, sin guardar credenciales
- `Mongo/04_etiquetar_incidencias.py`: etiqueta cada incidencia como batería, avería u otra
- `Mongo/05_estado_actual.py`: último estado de cada vehículo en GeoJSON
- `Mongo/cargar_mongodb.py`: carga las tres colecciones en MongoDB
- `Mongo/06_mongodb.py`: índice 2dsphere y pregunta g
- `Mongo/08_mongodb_seccion3.py`: validadores $jsonSchema, pipelines de g y f con explain e índices
- `Mongo/exportar_mongodb.py`: exporta valoraciones e incidencias al lago para el cruce
- `Mongo/06_mongodb.js`: pregunta g para mongosh (capturas de Atlas)
- `Mongo/08_mongodb_seccion3.js`: sección 3 para mongosh, por bloques (capturas de Atlas)
 
## Trabajo en equipo
Quién ha hecho cada parte está en el apartado «Reparto del trabajo» de la memoria, antes de la sección 1.
