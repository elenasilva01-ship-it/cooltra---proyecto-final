Cooltra · Grupo 05
 
Proyecto final de Bases de Datos y Big Data: una solución de datos para el motosharing y las flotas de Cooltra.
 
Hemos montado un prototipo que responde a siete preguntas de negocio de Cooltra usando tres tipos de almacenamiento a la vez: una base relacional (PostgreSQL), una base documental (MongoDB) y un lago de datos en carpetas. Todos los datos son sintéticos y se generan con un script.
 
En resumen: Cooltra alquila motos eléctricas por minutos en Madrid, Barcelona y Valencia, y flotas por meses a empresas y administraciones. Los alquileres van a PostgreSQL, lo que mandan los usuarios desde la app a MongoDB y la telemetría a un lago con DuckDB.
 
Para probar el lago basta con Python y DuckDB:
 
bash
pip install -r requirements.txt
./prototipo.sh
 
Sobre los datos. Cooltra es una empresa real, pero los datos de este repositorio no son suyos. Los registros se generan con un script hecho con ayuda de IA y el volumen es un supuesto del grupo. Ninguna cifra refleja la actividad real de la empresa.
 
Índice
El negocio
Fuentes de datos
Volumen de datos
Preguntas de negocio
Arquitectura
Requisitos
Cómo ejecutarlo
Resultados
Estructura del repositorio
Trabajo en equipo
El negocio
 
Cooltra es una empresa española de movilidad eléctrica urbana con dos líneas de negocio:
 
Motosharing por minutos (B2C) en Madrid, Barcelona y Valencia. El usuario abre la app, desbloquea una moto y paga por los minutos que la usa.
Alquiler mensual de flotas (B2B) para empresas, administraciones locales y cuerpos de seguridad, que contratan un número fijo de vehículos durante un periodo.
 
En el día a día, la empresa gestiona los alquileres desde la app, controla las flotas contratadas, organiza la recarga y el mantenimiento de los vehículos y resuelve las incidencias que reportan los usuarios. Cada una de esas tareas genera datos distintos, y por eso el proyecto combina varias formas de guardarlos.
 
Fuentes de datos
a. Transaccional: base de datos relacional (PostgreSQL)
 
Guarda los alquileres por minutos y los contratos mensuales de flota. El modelo está normalizado en tercera forma normal (3FN):
 
Tabla	Campos principales
ciudades	ciudad_id (PK), nombre
usuarios	usuario_id (PK), tipo_usuario (particular / profesional), fecha_alta
vehiculos	vehiculo_id (PK), matricula, modelo, ciudad_id (FK), linea (sharing / flota)
alquileres	alquiler_id (PK), usuario_id (FK), vehiculo_id (FK), inicio, fin, distancia_km, importe, estado (completado / cancelado / interrumpido)
clientes_flota	cliente_id (PK), nombre, tipo (empresa / administración / cuerpo de seguridad)
contratos	contrato_id (PK), cliente_id (FK), fecha_inicio, fecha_fin, importe_mensual
contrato_vehiculo	contrato_id (FK), vehiculo_id (FK): qué vehículos entran en cada contrato
 
Hay tres datos que no se guardan porque se pueden calcular:
 
La duración del alquiler sale de fin - inicio.
La ciudad del alquiler es la ciudad del vehículo.
El número de vehículos de un contrato se cuenta en contrato_vehiculo.
 
Así evitamos dependencias transitivas y datos repetidos. Además, las tablas tienen restricciones CHECK (importes no negativos, fin >= inicio, valores permitidos en los campos de tipo y estado) e índices sobre las claves foráneas que usan las consultas.
 
b. Semiestructurada: documentos JSON (MongoDB)
 
Son las valoraciones de los viajes y los reportes de incidencias que los usuarios envían desde la app. Van en dos colecciones separadas: las valoraciones guardan la nota del viaje (de 1 a 5) y las incidencias guardan el problema reportado. Las incidencias no llevan nota.
 
Todos los documentos llevan el identificador del vehículo y, según el caso, el del alquiler (sharing) o el del contrato (flota). Con eso cualquier documento se puede cruzar con los datos de PostgreSQL.
 
Los campos opcionales cambian de un documento a otro. En las incidencias pueden aparecer:
 
categoria: la que eligió el usuario en la app, si eligió alguna.
fotos: una lista de imágenes.
coordenadas: latitud y longitud del aviso.
bateria_pct: nivel de batería en el momento del aviso.
respuesta_soporte: la respuesta del equipo técnico.
 
Etiquetado de incidencias. Para saber si una incidencia es de batería agotada o de avería, aplicamos estas reglas en orden:
 
Si el usuario eligió una categoría en la app, se usa esa.
Si no la eligió, se busca en el texto libre (pasado a minúsculas y sin tildes) una lista de palabras clave. Primero se comprueban las de batería (bateria, sin carga, descargada, se apago, autonomia) y luego las de avería (averia, no arranca, rota, freno, pinchazo, rueda).
Si no coincide nada, la incidencia queda como otra.
 
El resultado se guarda en un campo nuevo, etiqueta, antes de cargar los documentos en MongoDB. Así el texto se analiza una sola vez y no en cada consulta.
 
c. Telemetría de los vehículos: flujo continuo (lago de datos)
 
Cada vehículo envía un mensaje JSON por minuto con este formato:
 
json
{"vehiculo_id": "MAD-0001", "ts": "2026-10-30T23:00:00", "lat": 40.41, "lon": -3.70, "bateria_pct": 78, "estado": "libre"}
 
El estado puede ser libre, en uso o en mantenimiento. Los mensajes se guardan tal cual llegan, sin transformar (capa bronze), en el lago de datos, en una carpeta por fecha y hora:
 
lago/telemetria/fecha=AAAA-MM-DD/hora=HH/mensajes.jsonl
 
Aparte, se calcula el último estado conocido de cada vehículo y se guarda en la colección estado_actual de MongoDB, con la posición en formato GeoJSON y un índice geoespacial 2dsphere. Es lo que permite responder en segundos qué motos hay cerca de un usuario. En producción cada mensaje actualizaría ese documento al llegar (upsert); en el prototipo se recorre el lago una vez.
 
Volumen de datos
 
Partimos de este supuesto del grupo:
 
6.000 motos en sharing (unas 2.000 por ciudad) y 2.000 vehículos en flotas de empresa.
2,5 alquileres por moto y día.
Una valoración por cada cinco viajes y una incidencia por cada cincuenta.
Un mensaje de telemetría por vehículo y minuto.
Fuente	Registros al día	Tamaño por registro	Volumen al día	Volumen al año
Alquileres	15.000	200 B	3 MB	1,1 GB
Contratos de flota	< 50	300 B	< 0,1 MB	< 0,01 GB
Valoraciones	3.000	1 KB	3 MB	1,1 GB
Incidencias	300	2 KB	0,6 MB	0,2 GB
Telemetría (8.000 × 1.440)	11.520.000	150 B	1,73 GB	631 GB
Total	≈ 11,5 M		≈ 1,74 GB	≈ 633 GB
 
Los alquileres, los contratos y los documentos de usuarios suman unos 2,4 GB al año, y eso cabe sin problema en una base relacional y una documental normales. Lo que cambia la situación es la telemetría: llegan unos 133 mensajes por segundo sin pausa y se acumulan unos 630 GB al año. Por eso lo tratamos como un problema de Big Data moderado, más por la velocidad y la variedad de los datos que por el volumen.
 
Escala del prototipo
 
El prototipo trabaja a 1/20 del supuesto y simula un mes (octubre de 2026). Con la semilla fija, genera siempre estos registros:
 
Dato	Registros
Vehículos (300 de sharing y 100 de flota)	400
Usuarios	3.000
Alquileres	22.500
Clientes de flota / contratos	20 / 20
Valoraciones	4.294
Incidencias (224 avería, 194 batería, 203 otra)	621
Mensajes de telemetría (1 hora, 400 × 60)	24.000
 
De la telemetría solo se genera una hora, la última del periodo, para que el prototipo se ejecute rápido.
 
Preguntas de negocio
	Pregunta	Tipo	Dónde se responde
a	¿Qué ciudad tiene más alquileres por minutos y cuál es su duración media?	Resumen	PostgreSQL
b	¿Qué perfil de cliente, particular o profesional, genera más ingresos por vehículo?	Resumen	PostgreSQL
c	¿Cómo evoluciona la demanda por franja horaria y día de la semana en cada ciudad?	Resumen	PostgreSQL
d	¿Qué ciudades con más valoraciones negativas e incidencias por batería agotada o avería tienen también un menor porcentaje de alquileres completados?	Cruce de fuentes	Lago (pandas)
e	¿Qué clientes de flota mensual registran más incidencias por vehículo contratado?	Cruce de fuentes	Lago (pandas)
f	¿Cuál es el historial de alquileres, valoraciones e incidencias de un vehículo concreto, ordenado por fecha?	Detalle	Lago (pandas)
g	¿Qué motos libres hay ahora mismo a menos de 500 metros del usuario y con más del 30 % de batería?	Respuesta en segundos	MongoDB
 
Criterios que hemos usado en las respuestas:
 
a. La duración media no cuenta los alquileres cancelados, porque duran 0 minutos y bajarían la media sin motivo.
b. Ingresos por vehículo = ingresos totales del perfil / número de vehículos distintos que ha usado ese perfil.
c. La franja es la hora de inicio del alquiler. Se da la media de alquileres por día, porque en un mes no todos los días de la semana salen las mismas veces. La consulta usa GROUPING SETS para sacar en una sola pasada el desglose por día de la semana y el desglose por hora.
d. Una valoración es negativa si tiene 1 o 2 sobre 5. Solo cuentan las incidencias de alquileres de sharing. Como las ciudades no tienen el mismo volumen, también se dan las cifras por cada 1.000 alquileres.
e. Incidencias por vehículo = incidencias de los vehículos del cliente / vehículos que tiene contratados.
f. Por defecto se muestra el vehículo MAD-0001. Se puede pedir otro pasándolo como argumento a 07_cruce.py.
g. La posición del usuario de ejemplo es el centro de Madrid (40.4168, -3.7038). Solo se devuelven motos de sharing, nunca vehículos de flota.
Arquitectura
01_generar_datos.py
   ├── datos/*.csv ───────────────► PostgreSQL (02_relacional.sql) ──► preguntas a, b, c (03_consultas_sql.sql)
   ├── datos/valoraciones.json ───► MongoDB
   ├── datos/incidencias.json ────► 04_etiquetar_incidencias.py ──► MongoDB
   └── lago/telemetria/ ──────────► 05_estado_actual.py ──► MongoDB estado_actual ──► pregunta g (06_mongodb.js)
 
PostgreSQL + MongoDB ──► exportación a lago/exportaciones/ ──► 07_cruce.py ──► preguntas d, e, f
 
Cada base responde a lo que mejor hace: PostgreSQL las agregaciones sobre datos estructurados, MongoDB los documentos con campos variables y la búsqueda geoespacial, y el lago guarda la telemetría en bruto y sirve de punto de encuentro para cruzar las dos bases.
 
Requisitos
Python 3.13 con los paquetes de requirements.txt: duckdb 2.0.1 y pandas 3.1 (pip install -r requirements.txt).
Para el prototipo del lago (prototipo.sh) no hace falta nada más.
Para el recorrido completo (ejecutar.sh), además:
PostgreSQL 16 con el cliente psql.
MongoDB 7 con mongosh (2.14) y las MongoDB Database Tools (mongoimport y mongoexport, 100.10).
Una base de datos PostgreSQL y otra MongoDB disponibles. Pueden ser locales o en la nube (por ejemplo, Neon y MongoDB Atlas).
Cómo ejecutarlo
 
El prototipo del lago se lanza con un solo comando desde la carpeta del proyecto. Lo primero que hace es borrar datos/ y lago/, así que siempre empieza con el lago vacío:
 
bash
./prototipo.sh
 
Genera los datos (01), mete en la telemetría algunos errores típicos de los dispositivos (01b) y monta el lago con DuckDB (09). En bronze se guardan los datos tal cual llegan, en silver se limpian con nueve reglas y en gold quedan dos tablas ya cruzadas. Al final responde a las siete preguntas y guarda la salida en resultados/lago.txt.
 
Si queréis el recorrido completo, con PostgreSQL y MongoDB, también va con un solo comando:
 
bash
PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" ./ejecutar.sh
PGDB es el nombre (o la cadena de conexión) de la base PostgreSQL.
MONGO_URI es la dirección de la base MongoDB.
 
Si usáis Neon y Atlas, poned aquí sus cadenas de conexión en lugar de las locales. Las credenciales solo se escriben al ejecutar y nunca se guardan en el repositorio, para no publicar contraseñas. Si no se indica nada, el script usa cooltra y mongodb://localhost:27017/cooltra.
 
Si da error de permisos, primero hay que hacer el script ejecutable con chmod +x ejecutar.sh.
 
Qué hace el script, paso a paso
Genera los datos sintéticos con 01_generar_datos.py. Usa una semilla fija (random.seed(42)): los datos se crean al azar, pero es como repetir siempre la misma tirada de dados, así que en cada ejecución salen exactamente los mismos y los resultados se pueden comprobar.
Crea la base relacional con 02_relacional.sql, que borra las tablas si ya existían, las vuelve a crear y carga los CSV. Después responde a las preguntas a, b y c con 03_consultas_sql.sql.
Prepara la base documental. 04_etiquetar_incidencias.py añade la etiqueta a cada incidencia y 05_estado_actual.py calcula el último estado de cada vehículo. Luego mongoimport carga las colecciones valoraciones, incidencias y estado_actual (reemplazando las que hubiera).
Busca motos cercanas con 06_mongodb.js, que crea el índice 2dsphere y responde a la pregunta g con $geoNear.
Lanza 08_mongodb_seccion3.js, con los validadores, los pipelines de las preguntas g y f, sus explain y los índices.
Cruza las dos bases. Exporta las tablas de PostgreSQL a CSV y las colecciones de MongoDB a JSON en lago/exportaciones/, y 07_cruce.py responde a las preguntas d, e y f con pandas.
Monta el lago con 09_lago.py, igual que prototipo.sh.
 
Como el script borra y vuelve a crear las tablas y las colecciones, se puede ejecutar tantas veces como haga falta.
 
Resultados
 
Las respuestas quedan en la carpeta resultados/, con un archivo de texto por bloque:
 
Archivo	Preguntas
resultados/a_b_c.txt	a, b y c (PostgreSQL)
resultados/g.txt	g (MongoDB)
resultados/d_e_f.txt	d, e y f (cruce en el lago)
resultados/mongodb_seccion3.txt	validadores, pipelines y explain de MongoDB
resultados/lago.txt	las siete preguntas sobre el lago (DuckDB)
 
Las carpetas datos/, lago/ y resultados/ no se suben a GitHub (están en .gitignore) porque el script las vuelve a crear en cualquier momento.
 
Estructura del repositorio
.
├── README.md
├── ejecutar.sh
├── prototipo.sh
├── requirements.txt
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
    ├── 04_etiquetar_incidencias.py
    ├── 05_estado_actual.py
    ├── 06_mongodb.js
    └── 08_mongodb_seccion3.js
Archivo	Qué hace
GeneradorDatos/01_generar_datos.py	Genera los datos sintéticos: ciudades, vehículos, usuarios, alquileres, clientes, contratos, valoraciones, incidencias y una hora de telemetría.
GeneradorDatos/01b_errores_telemetria.py	Mete errores en la telemetría (mensajes repetidos, baterías imposibles y GPS sin señal) para que haya algo que limpiar.
Etapas/02_relacional.sql	Crea el modelo relacional en 3FN en PostgreSQL, con sus restricciones e índices, y carga los CSV.
Etapas/03_consultas_sql.sql	Responde a las preguntas a, b y c.
Mongo/04_etiquetar_incidencias.py	Etiqueta cada incidencia como bateria, averia u otra.
Mongo/05_estado_actual.py	Calcula el último estado conocido de cada vehículo a partir de la telemetría y lo deja en GeoJSON.
Mongo/06_mongodb.js	Crea el índice geoespacial y responde a la pregunta g.
Etapas/07_cruce.py	Cruza las exportaciones de las dos bases para responder a las preguntas d, e y f.
Mongo/08_mongodb_seccion3.js	Validadores $jsonSchema, pipelines de las preguntas g y f con explain e índices.
Etapas/09_lago.py	Monta el lago con DuckDB (bronze, silver y gold) y responde a las siete preguntas.
prototipo.sh	Lanza el prototipo del lago desde cero.
requirements.txt	Paquetes de Python con sus versiones.
ejecutar.sh	Ejecuta todo en orden (PostgreSQL, MongoDB y el lago) con un solo comando.
 
Trabajo en equipo
Quién ha hecho cada parte está en la sección 7 de la memoria.
