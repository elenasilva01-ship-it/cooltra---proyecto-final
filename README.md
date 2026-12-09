# Cooltra · Grupo 05
 
Proyecto final de Bases de Datos y Big Data: una solución de datos para el motosharing y las flotas de Cooltra.
 
Cooltra alquila motos eléctricas por minutos en Madrid, Barcelona y Valencia, y alquila flotas por meses a empresas y administraciones. En este proyecto los alquileres van a PostgreSQL, lo que los usuarios mandan desde la app va a MongoDB y la telemetría de los vehículos va a un lago de datos con DuckDB. Con esas tres piezas respondemos a siete preguntas de negocio.
 
Todo el código está en Python y SQL. Para probar el lago basta con Python:
 
```bash
pip install -r requirements.txt
bash prototipo.sh
```
 
> **Sobre los datos.** Cooltra es una empresa real, pero los datos de este repositorio no son suyos. Se generan con un script hecho con ayuda de IA y el volumen es un supuesto del grupo. Ninguna cifra refleja la actividad real de la empresa.
 
## Índice
 
1. [El negocio](#el-negocio)
2. [Fuentes de datos](#fuentes-de-datos)
3. [Volumen de datos](#volumen-de-datos)
4. [Preguntas de negocio](#preguntas-de-negocio)
5. [Arquitectura](#arquitectura)
6. [Requisitos](#requisitos)
7. [Cómo ejecutarlo](#cómo-ejecutarlo)
8. [Qué hace el lago](#qué-hace-el-lago)
9. [Resultados](#resultados)
10. [Estructura del repositorio](#estructura-del-repositorio)
11. [Trabajo en equipo](#trabajo-en-equipo)
 
## El negocio
 
Cooltra tiene dos líneas de negocio. La primera es el motosharing por minutos (B2C) en Madrid, Barcelona y Valencia: el usuario abre la app, desbloquea una moto y paga por los minutos que la usa. La segunda es el alquiler mensual de flotas (B2B) a empresas, administraciones locales y cuerpos de seguridad, que contratan un número fijo de vehículos durante un periodo.
 
En el día a día la empresa gestiona los alquileres, controla las flotas contratadas, organiza la recarga y el mantenimiento y resuelve las incidencias que reportan los usuarios. Cada una de esas tareas genera datos de forma distinta, y por eso el proyecto combina tres maneras de guardarlos.
 
## Fuentes de datos
 
### Transaccional: PostgreSQL
 
Guarda los alquileres por minutos y los contratos de flota, en tercera forma normal (3FN):
 
| Tabla | Campos principales |
| --- | --- |
| `ciudades` | ciudad_id (PK), nombre |
| `usuarios` | usuario_id (PK), tipo_usuario (particular / profesional), fecha_alta |
| `vehiculos` | vehiculo_id (PK), matricula, modelo, ciudad_id (FK), linea (sharing / flota) |
| `alquileres` | alquiler_id (PK), usuario_id (FK), vehiculo_id (FK), inicio, fin, distancia_km, importe, estado |
| `clientes_flota` | cliente_id (PK), nombre, tipo (empresa / administración / cuerpo de seguridad) |
| `contratos` | contrato_id (PK), cliente_id (FK), fecha_inicio, fecha_fin, importe_mensual |
| `contrato_vehiculo` | contrato_id (FK), vehiculo_id (FK) |
 
No guardamos lo que se puede calcular: la duración del alquiler sale de `fin - inicio`, la ciudad del alquiler es la del vehículo y el número de vehículos de un contrato se cuenta en `contrato_vehiculo`. Así no hay dependencias transitivas ni datos repetidos. Las tablas llevan restricciones CHECK (importes no negativos, `fin >= inicio`, valores permitidos en tipo y estado) e índices sobre las claves foráneas que usan las consultas.
 
### Semiestructurada: MongoDB
 
Son las valoraciones de los viajes y las incidencias que los usuarios mandan desde la app, en dos colecciones. Las valoraciones llevan una nota de 1 a 5; las incidencias, el problema reportado y ninguna nota. Todos los documentos llevan el vehículo y, según el caso, el alquiler (sharing) o el contrato (flota), así que se pueden cruzar con PostgreSQL.
 
Las incidencias tienen campos que aparecen solo a veces: `categoria`, `fotos`, `coordenadas`, `bateria_pct` y `respuesta_soporte`. Esa forma cambiante es la razón de guardarlas en MongoDB.
 
Antes de cargarlas, cada incidencia recibe una `etiqueta` (batería, avería u otra). Si el usuario eligió una categoría en la app, se usa esa. Si no, se busca en el texto, pasado a minúsculas y sin tildes, primero palabras de batería (bateria, sin carga, descargada, se apago, autonomia) y luego de avería (averia, no arranca, rota, freno, pinchazo, rueda). Si no aparece ninguna, queda como `otra`. Se hace una vez al cargar y no en cada consulta.
 
### Telemetría: lago de datos
 
Cada vehículo manda un mensaje JSON por minuto:
 
```json
{"vehiculo_id": "MAD-0001", "ts": "2026-10-30T23:00:00", "lat": 40.41, "lon": -3.70, "bateria_pct": 78, "estado": "libre"}
```
 
Los mensajes se guardan tal cual llegan, en una carpeta por fecha y hora: `lago/telemetria/fecha=AAAA-MM-DD/hora=HH/`. Aparte, el último estado de cada vehículo se guarda en la colección `estado_actual` de MongoDB, con la posición en GeoJSON y un índice `2dsphere`, que es lo que permite saber en segundos qué motos hay cerca de un usuario. En producción cada mensaje actualizaría ese documento al llegar; en el prototipo se recorre el lago una vez.
 
## Volumen de datos
 
Es un supuesto del grupo: 6.000 motos en sharing (unas 2.000 por ciudad), 2.000 vehículos de flota, 2,5 alquileres por moto y día, una valoración cada cinco viajes, una incidencia cada cincuenta y un mensaje de telemetría por vehículo y minuto.
 
| Fuente | Registros al día | Tamaño por registro | Al día | Al año |
| --- | ---: | ---: | ---: | ---: |
| Alquileres | 15.000 | 200 B | 3 MB | 1,1 GB |
| Contratos de flota | < 50 | 300 B | < 0,1 MB | < 0,01 GB |
| Valoraciones | 3.000 | 1 KB | 3 MB | 1,1 GB |
| Incidencias | 300 | 2 KB | 0,6 MB | 0,2 GB |
| Telemetría (8.000 × 1.440) | 11.520.000 | 150 B | 1,73 GB | 631 GB |
| **Total** | **≈ 11,5 M** | | **≈ 1,74 GB** | **≈ 633 GB** |
 
Alquileres, contratos y documentos de la app suman unos 2,4 GB al año, que caben sin problema en una base relacional y una documental normales. Lo que cambia la situación es la telemetría: unos 133 mensajes por segundo sin pausa y unos 630 GB al año. Por eso lo tratamos como un problema de Big Data moderado, más por la velocidad y la variedad que por el volumen.
 
### Escala del prototipo
 
El prototipo trabaja a 1/20 del supuesto y simula octubre de 2026. Con la semilla fija (`random.seed(42)`) genera siempre los mismos registros:
 
| Dato | Registros |
| --- | ---: |
| Vehículos (300 de sharing y 100 de flota) | 400 |
| Usuarios | 3.000 |
| Alquileres | 22.500 |
| Clientes de flota / contratos | 20 / 20 |
| Valoraciones | 4.294 |
| Incidencias (224 avería, 194 batería, 203 otra) | 621 |
| Telemetría (la última hora, 400 × 60) | 24.000 |
 
De la telemetría solo se genera una hora para que el prototipo vaya rápido. Después, `01b_errores_telemetria.py` mete errores típicos de los dispositivos, para que el lago tenga algo que limpiar: unos 500 mensajes reenviados, 60 con batería imposible (-1 o 255) y 60 sin GPS (posición 0, 0).
 
## Preguntas de negocio
 
| | Pregunta | Tipo | Dónde se responde |
| --- | --- | --- | --- |
| a | ¿Qué ciudad tiene más alquileres por minutos y cuál es su duración media? | Resumen | PostgreSQL |
| b | ¿Qué perfil de cliente, particular o profesional, genera más ingresos por vehículo? | Resumen | PostgreSQL |
| c | ¿Cómo evoluciona la demanda por franja horaria y día de la semana en cada ciudad? | Resumen | PostgreSQL |
| d | ¿Qué ciudades con más valoraciones negativas e incidencias por batería o avería tienen también menos alquileres completados? | Cruce de fuentes | Lago |
| e | ¿Qué clientes de flota registran más incidencias por vehículo contratado? | Cruce de fuentes | Lago |
| f | ¿Cuál es el historial de alquileres, valoraciones e incidencias de un vehículo, ordenado por fecha? | Detalle | Lago |
| g | ¿Qué motos libres hay ahora a menos de 500 m del usuario y con más del 30 % de batería? | En segundos | MongoDB |
 
Criterios que hemos usado:
 
- **a.** La duración media no cuenta los alquileres cancelados, que duran 0 minutos y bajarían la media sin motivo. La consulta resume por ciudad en una CTE y usa funciones de ventana para el puesto de cada ciudad y su peso sobre el total.
- **b.** Ingresos por vehículo = ingresos del perfil / vehículos distintos que ha usado ese perfil. Una función de ventana da además el porcentaje de los ingresos totales que aporta cada perfil.
- **c.** La franja es la hora de inicio. Se da la media de alquileres por día, porque en un mes no todos los días de la semana salen las mismas veces. La consulta usa `GROUPING SETS` para sacar en una pasada el desglose por día y por hora.
- **d.** Una valoración es negativa si tiene 1 o 2. Solo cuentan las incidencias de alquileres de sharing, y como las ciudades no tienen el mismo volumen se dan también por cada 1.000 alquileres.
- **e.** Incidencias por vehículo = incidencias de los vehículos del cliente / vehículos contratados.
- **f.** Por defecto, el vehículo MAD-0001. Se puede pedir otro como argumento.
- **g.** El usuario de ejemplo está en el centro de Madrid (40.4168, -3.7038). Solo se devuelven motos de sharing.
 
## Arquitectura
 
```
GeneradorDatos/01_generar_datos.py (+ 01b_errores_telemetria.py)
   ├── datos/*.csv ───────────────► PostgreSQL (02_relacional.sql) ──► a, b, c (03_consultas_sql.sql)
   ├── datos/valoraciones.json ───┐
   ├── datos/incidencias.json ────┼─► 04_etiquetar_incidencias.py ─┐
   └── lago/telemetria/ ──────────┴─► 05_estado_actual.py ─────────┴─► cargar_mongodb.py ──► MongoDB
                                                                         ├── g (06_mongodb.py)
                                                                         └── validadores, pipelines y explain (08_mongodb_seccion3.py)
 
PostgreSQL (\copy) + MongoDB (exportar_mongodb.py) ──► lago/exportaciones/ ──► 07_cruce.py ──► d, e, f
 
datos/ + lago/telemetria/ ──► 09_lago.py (DuckDB: bronze → silver → gold) ──► las siete preguntas
```
 
Cada pieza hace lo que mejor se le da. PostgreSQL, las agregaciones sobre datos estructurados con reglas que no se pueden saltar. MongoDB, los documentos con campos variables y la búsqueda por cercanía. El lago guarda la telemetría en bruto y es el punto de encuentro para cruzar las dos bases.
 
## Requisitos
 
- Python 3.10 o posterior (lo probamos con Python 3.13) y los paquetes de `requirements.txt`: duckdb 2.x, pandas 3.0–3.1 y pymongo 4.x.
- Para el prototipo del lago (`prototipo.sh`) no hace falta nada más.
- Para el recorrido completo (`ejecutar.sh`), además:
  - el cliente `psql` de PostgreSQL;
  - una base PostgreSQL y otra MongoDB, locales o en la nube (Neon y MongoDB Atlas).
 
La parte de MongoDB está escrita en Python con pymongo, así que no hacen falta mongosh ni las MongoDB Database Tools. Los ficheros `06_mongodb.js` y `08_mongodb_seccion3.js` son la misma lógica para mongosh: con ellos se hicieron las capturas de Atlas de la memoria.
 
## Cómo ejecutarlo
 
### Prototipo del lago (un solo comando, desde un lago vacío)
 
```bash
pip install -r requirements.txt
bash prototipo.sh
```
 
Lo primero que hace es borrar `datos/`, `lago/` y `resultados/`, así que siempre empieza desde cero. Después genera los datos, mete los errores en la telemetría y monta el lago con DuckDB. La salida se ve en pantalla y se guarda en `resultados/lago.txt`. Para la pregunta f sobre otro vehículo: `bash prototipo.sh BCN-0005`.
 
Funciona igual en Linux, en macOS y en GitHub Codespaces. En Windows hay que lanzarlo desde Git Bash o WSL; desde PowerShell se pueden ejecutar los tres pasos a mano:
 
```powershell
py GeneradorDatos/01_generar_datos.py
py GeneradorDatos/01b_errores_telemetria.py
py Etapas/09_lago.py
```
 
### Recorrido completo (PostgreSQL, MongoDB y lago)
 
```bash
PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" bash ejecutar.sh
```
 
`PGDB` es el nombre o la cadena de conexión de la base PostgreSQL, y `MONGO_URI`, la dirección de la base MongoDB. Con Neon y Atlas se ponen sus cadenas de conexión. Las credenciales solo se escriben al ejecutar y nunca se guardan en el repositorio (el `.gitignore` excluye también `.env`).
 
Paso a paso, el script:
 
1. Genera los datos con semilla fija y mete los errores en la telemetría.
2. Crea la base relacional (`02_relacional.sql`, que borra las tablas si existían y carga los CSV) y responde a a, b y c (`03_consultas_sql.sql`).
3. Etiqueta las incidencias, calcula el último estado de cada vehículo y carga las tres colecciones en MongoDB (`cargar_mongodb.py`).
4. Crea el índice `2dsphere` y responde a g con `$geoNear` (`06_mongodb.py`).
5. Lanza `08_mongodb_seccion3.py`: validadores `$jsonSchema`, pipelines de g y f, sus explain y los índices.
6. Exporta las tablas de PostgreSQL y las colecciones de MongoDB a `lago/exportaciones/` y responde a d, e y f con pandas (`07_cruce.py`).
7. Monta el lago con `09_lago.py`, igual que `prototipo.sh`.
 
Como borra y vuelve a crear tablas y colecciones, se puede ejecutar tantas veces como haga falta.
 
`08_mongodb_seccion3.py` también se puede lanzar por bloques, uno por captura de la memoria: `python3 Mongo/08_mongodb_seccion3.py 3` ejecuta solo el bloque 3 (la prueba del validador). Para cambiar los validadores en Atlas, el usuario necesita el rol *Atlas admin*.
 
## Qué hace el lago
 
`Etapas/09_lago.py` borra el lago, lo monta otra vez con DuckDB y responde a las siete preguntas leyendo solo del lago.
 
**Bronze.** Los datos tal como llegan, pasados a Parquet sin tocarlos: los CSV como texto, valoraciones e incidencias tal cual, y la telemetría partida por fecha y hora. A cada fila se le apunta cuándo entró.
 
**Silver.** Cada columna con su tipo y nueve reglas de calidad. Cada regla dice cuántas filas ha quitado:
 
| Regla | Tabla | Qué comprueba |
| --- | --- | --- |
| R1 | alquileres | `fin >= inicio` |
| R2 | alquileres | estado completado, cancelado o interrumpido |
| R3 | alquileres | el vehículo y el usuario existen |
| R4 | valoraciones | nota entre 1 y 5 |
| R5 | valoraciones | sin `valoracion_id` repetido |
| R6 | incidencias | lleva `alquiler_id` o `contrato_id`, no los dos |
| R7 | telemetría | batería entre 0 y 100 |
| R8 | telemetría | posición dentro de España (sin GPS 0, 0) |
| R9 | telemetría | sin mensajes repetidos (vehículo y minuto) |
 
Las reglas de telemetría son las que quitan los errores de `01b`. Los alquileres se guardan partidos por fecha y la telemetría por fecha y hora.
 
**Gold.** Dos tablas ya cruzadas: `gold_ciudad`, una fila por ciudad (preguntas a y d), y `gold_cliente_flota`, una fila por cliente de flota (pregunta e). El resto de preguntas se responde sobre silver.
 
## Resultados
 
Las respuestas quedan en `resultados/`, un archivo de texto por bloque:
 
| Archivo | Contenido |
| --- | --- |
| `resultados/lago.txt` | las siete preguntas sobre el lago (DuckDB) |
| `resultados/a_b_c.txt` | a, b y c (PostgreSQL) |
| `resultados/g.txt` | g (MongoDB) |
| `resultados/mongodb_seccion3.txt` | validadores, pipelines y explain de MongoDB |
| `resultados/d_e_f.txt` | d, e y f (cruce de las dos bases) |
 
`prototipo.sh` solo genera el primero. Las carpetas `datos/`, `lago/` y `resultados/` no se suben a GitHub (están en `.gitignore`), porque los scripts las crean de nuevo en cualquier momento.
 
## Estructura del repositorio
 
```
.
├── README.md
├── requirements.txt
├── prototipo.sh
├── ejecutar.sh
├── .gitignore
├── GeneradorDatos/
│   ├── 01_generar_datos.py
│   └── 01b_errores_telemetria.py
├── Etapas/
│   ├── 02_relacional.sql
│   ├── 03_consultas_sql.sql
│   ├── 07_cruce.py
│   └── 09_lago.py
└── Mongo/
    ├── conexion.py
    ├── 04_etiquetar_incidencias.py
    ├── 05_estado_actual.py
    ├── cargar_mongodb.py
    ├── 06_mongodb.py
    ├── 06_mongodb.js
    ├── 08_mongodb_seccion3.py
    ├── 08_mongodb_seccion3.js
    └── exportar_mongodb.py
```
 
| Archivo | Qué hace |
| --- | --- |
| `GeneradorDatos/01_generar_datos.py` | Genera los datos sintéticos: tablas, valoraciones, incidencias y una hora de telemetría. |
| `GeneradorDatos/01b_errores_telemetria.py` | Mete errores en la telemetría (reenvíos, baterías imposibles y GPS sin señal). |
| `Etapas/02_relacional.sql` | Crea el modelo en 3FN con restricciones e índices y carga los CSV. |
| `Etapas/03_consultas_sql.sql` | Responde a a, b y c. |
| `Mongo/conexion.py` | Conexión a MongoDB a partir de `MONGO_URI`, sin guardar credenciales. |
| `Mongo/04_etiquetar_incidencias.py` | Etiqueta cada incidencia como batería, avería u otra. |
| `Mongo/05_estado_actual.py` | Calcula el último estado de cada vehículo en GeoJSON. |
| `Mongo/cargar_mongodb.py` | Carga valoraciones, incidencias y estado_actual en MongoDB. |
| `Mongo/06_mongodb.py` | Crea el índice geoespacial y responde a g. |
| `Mongo/08_mongodb_seccion3.py` | Validadores `$jsonSchema`, pipelines de g y f con explain, e índices. |
| `Mongo/06_mongodb.js`, `Mongo/08_mongodb_seccion3.js` | Las mismas consultas para mongosh, con las que se hicieron las capturas de Atlas. |
| `Mongo/exportar_mongodb.py` | Exporta valoraciones e incidencias al lago para el cruce. |
| `Etapas/07_cruce.py` | Cruza las exportaciones de las dos bases para d, e y f. |
| `Etapas/09_lago.py` | Monta el lago (bronze, silver y gold) y responde a las siete preguntas. |
| `prototipo.sh` | Lanza el prototipo del lago desde cero. |
| `ejecutar.sh` | Ejecuta todo en orden (PostgreSQL, MongoDB y lago). |
 
## Trabajo en equipo
 
Quién ha hecho cada parte está en el apartado «Reparto del trabajo» de la memoria, antes de la sección 1.
 
