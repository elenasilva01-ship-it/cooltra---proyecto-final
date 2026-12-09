"""
Lago de datos con DuckDB.
Coge los datos que dejan los generadores, los va pasando por las tres capas del
lago y al final responde a las siete preguntas leyendo solo del lago:
- bronze: los datos tal cual llegan, sin tocar
- silver: los mismos datos ya limpios y con cada columna en su tipo
- gold: tablas ya calculadas para las preguntas que cruzan datos (d y e)
Cada vez que se ejecuta borra el lago y lo vuelve a hacer desde cero.
Uso: python3 Etapas/09_lago.py [vehiculo para la pregunta f, por defecto MAD-0001]
"""
import os, shutil, sys, time
import duckdb
vehiculo = sys.argv[1] if len(sys.argv) > 1 else "MAD-0001"
# posición del usuario en la pregunta g (centro de Madrid, la misma que en 06_mongodb.py)
lat_usuario, lon_usuario = 40.4168, -3.7038
# empezamos con el lago vacío
for capa in ["bronze", "silver", "gold"]:
    shutil.rmtree(f"lago/{capa}", ignore_errors=True)
    os.makedirs(f"lago/{capa}")
con = duckdb.connect()
inicio = time.time()
# cuenta las filas de una tabla o de un fichero parquet
def contar(origen):
    return con.execute(f"SELECT count(*) FROM {origen}").fetchall()[0][0]
def leer_parquet(ruta):
    return f"read_parquet('{ruta}', hive_partitioning = true)"
# GRUPO_5
 
# 1. BRONZE
# Guardamos los datos tal cual los recibimos, solo que en Parquet. Los CSV se
# leen como texto para no cambiar nada, y a cada fila le apuntamos a qué hora
# ha entrado en el lago.
print("\n=== 1. Bronze: ingesta de los datos tal como llegan ===")
t = time.time()
tablas = ["ciudades", "usuarios", "vehiculos", "alquileres", "clientes_flota", "contratos", "contrato_vehiculo"]
for tabla in tablas:
    con.execute(f"""
        COPY (SELECT *, current_timestamp AS _ingesta, filename AS _fichero
              FROM read_csv('datos/{tabla}.csv', all_varchar = true, filename = true))
        TO 'lago/bronze/{tabla}.parquet' (FORMAT parquet)""")
# valoraciones e incidencias vienen de la app en JSON
for coleccion in ["valoraciones", "incidencias"]:
    con.execute(f"""
        COPY (SELECT *, current_timestamp AS _ingesta
              FROM read_json('datos/{coleccion}.json', format = 'array', union_by_name = true))
        TO 'lago/bronze/{coleccion}.parquet' (FORMAT parquet)""")
# la telemetría se guarda separada por fecha y hora, igual que llega
con.execute("""
    COPY (SELECT *, current_timestamp AS _ingesta
          FROM read_json('lago/telemetria/fecha=*/hora=*/*.jsonl', format = 'newline_delimited',
                         hive_partitioning = true, filename = true, union_by_name = true))
    TO 'lago/bronze/telemetria' (FORMAT parquet, PARTITION_BY (fecha, hora))""")
for nombre in tablas + ["valoraciones", "incidencias"]:
    print(f"  bronze/{nombre:<18} {contar(leer_parquet(f'lago/bronze/{nombre}.parquet')):>7} filas")
mensajes = contar(leer_parquet("lago/bronze/telemetria/*/*/*.parquet"))
print(f"  bronze/{'telemetria':<18} {mensajes:>7} filas ({time.time() - t:.2f} s)")
 
# 2. SILVER
# Aquí ya ponemos cada columna con su tipo (números, fechas...) y quitamos lo
# que esté mal. Cada regla dice cuántas filas ha tenido que quitar.
print("\n=== 2. Silver: tipos, reglas de calidad y partición ===")
t = time.time()
def desde_bronze(nombre):
    return f"read_parquet('lago/bronze/{nombre}.parquet')"
# tablas pequeñas: solo hay que poner bien los tipos
con.execute(f"""CREATE TABLE ciudades AS
    SELECT ciudad_id::INT AS ciudad_id, nombre FROM {desde_bronze('ciudades')}""")
con.execute(f"""CREATE TABLE usuarios AS
    SELECT usuario_id::INT AS usuario_id, tipo_usuario, fecha_alta::DATE AS fecha_alta
    FROM {desde_bronze('usuarios')}""")
con.execute(f"""CREATE TABLE vehiculos AS
    SELECT vehiculo_id, matricula, modelo, ciudad_id::INT AS ciudad_id, linea
    FROM {desde_bronze('vehiculos')}""")
con.execute(f"""CREATE TABLE clientes_flota AS
    SELECT cliente_id::INT AS cliente_id, nombre, tipo FROM {desde_bronze('clientes_flota')}""")
con.execute(f"""CREATE TABLE contratos AS
    SELECT contrato_id::INT AS contrato_id, cliente_id::INT AS cliente_id,
           fecha_inicio::DATE AS fecha_inicio, fecha_fin::DATE AS fecha_fin,
           importe_mensual::DECIMAL(10,2) AS importe_mensual
    FROM {desde_bronze('contratos')}""")
con.execute(f"""CREATE TABLE contrato_vehiculo AS
    SELECT contrato_id::INT AS contrato_id, vehiculo_id FROM {desde_bronze('contrato_vehiculo')}""")
# estas cuatro hay que limpiarlas, así que de momento las llamamos "_bruto"
con.execute(f"""CREATE TABLE alq_bruto AS
    SELECT alquiler_id::INT AS alquiler_id, usuario_id::INT AS usuario_id, vehiculo_id,
           inicio::TIMESTAMP AS inicio, fin::TIMESTAMP AS fin, distancia_km::DOUBLE AS distancia_km,
           importe::DECIMAL(8,2) AS importe, estado
    FROM {desde_bronze('alquileres')}""")
con.execute(f"""CREATE TABLE val_bruto AS
    SELECT valoracion_id, alquiler_id::INT AS alquiler_id, vehiculo_id, fecha::TIMESTAMP AS fecha,
           valoracion::INT AS valoracion, texto
    FROM {desde_bronze('valoraciones')}""")
con.execute(f"""CREATE TABLE inc_bruto AS
    SELECT incidencia_id, alquiler_id::INT AS alquiler_id, contrato_id::INT AS contrato_id, vehiculo_id,
           fecha::TIMESTAMP AS fecha, texto, categoria, bateria_pct::INT AS bateria_pct
    FROM {desde_bronze('incidencias')}""")
con.execute("""CREATE TABLE tel_bruto AS
    SELECT vehiculo_id, ts::TIMESTAMP AS ts, lat::DOUBLE AS lat, lon::DOUBLE AS lon,
           bateria_pct::INT AS bateria_pct, estado
    FROM read_parquet('lago/bronze/telemetria/*/*/*.parquet', hive_partitioning = true)""")
# Aplica una regla: borra las filas que no la cumplen y enseña cuántas eran.
nombres = {"alq_bruto": "alquileres", "val_bruto": "valoraciones",
           "inc_bruto": "incidencias", "tel_bruto": "telemetria"}
def regla(tabla, descripcion, condicion):
    antes = contar(tabla)
    con.execute(f"DELETE FROM {tabla} WHERE NOT ({condicion})")
    quitadas = antes - contar(tabla)
    print(f"  {nombres[tabla]:<12} {descripcion:<50} descarta {quitadas:>4} de {antes}")
# Alquileres. PostgreSQL ya no deja meter alquileres así, por eso estas reglas
# no deberían quitar nada. Las dejamos por si algún día los datos llegan de otro
# sitio.
regla("alq_bruto", "R1 fin >= inicio", "fin >= inicio")
regla("alq_bruto", "R2 estado en {completado, cancelado, interrumpido}",
      "estado IN ('completado', 'cancelado', 'interrumpido')")
regla("alq_bruto", "R3 vehículo y usuario existen",
      "vehiculo_id IN (SELECT vehiculo_id FROM vehiculos) AND usuario_id IN (SELECT usuario_id FROM usuarios)")
# Valoraciones e incidencias. Son las mismas comprobaciones que hace el
# validador de MongoDB.
regla("val_bruto", "R4 valoración entre 1 y 5", "valoracion BETWEEN 1 AND 5")
regla("val_bruto", "R5 sin valoracion_id repetido",
      "rowid IN (SELECT min(rowid) FROM val_bruto GROUP BY valoracion_id)")
regla("inc_bruto", "R6 lleva alquiler_id o contrato_id, no los dos",
      "(alquiler_id IS NULL) <> (contrato_id IS NULL)")
# Telemetría. Aquí es donde sí hay basura (la mete 01b_errores_telemetria.py).
# Primero quitamos las lecturas que no tienen sentido y luego los mensajes que
# el vehículo ha mandado dos veces.
regla("tel_bruto", "R7 batería entre 0 y 100", "bateria_pct BETWEEN 0 AND 100")
regla("tel_bruto", "R8 posición dentro de España (sin GPS = 0, 0)",
      "lat BETWEEN 35 AND 44 AND lon BETWEEN -10 AND 5")
regla("tel_bruto", "R9 sin mensajes repetidos (vehículo, minuto)",
      "rowid IN (SELECT min(rowid) FROM tel_bruto GROUP BY vehiculo_id, ts)")
# Etiquetamos las incidencias igual que 04_etiquetar_incidencias.py: si el usuario
# eligió categoría en la app usamos esa, y si no, buscamos palabras clave en el
# texto (en minúsculas y sin tildes). Se mira primero batería y después avería.
con.execute(r"""CREATE TABLE incidencias AS
    SELECT * EXCLUDE (texto_limpio),
           coalesce(categoria,
                    CASE WHEN regexp_matches(texto_limpio, '\b(bateria|sin carga|descargada|se apago|autonomia)\b') THEN 'bateria'
                         WHEN regexp_matches(texto_limpio, '\b(averia|no arranca|rota|freno|pinchazo|rueda)\b') THEN 'averia'
                         ELSE 'otra' END) AS etiqueta
    FROM (SELECT *, strip_accents(lower(texto)) AS texto_limpio FROM inc_bruto)""")
# ya están limpias, les quitamos el "_bruto"
con.execute("ALTER TABLE alq_bruto RENAME TO alquileres")
con.execute("ALTER TABLE val_bruto RENAME TO valoraciones")
con.execute("ALTER TABLE tel_bruto RENAME TO telemetria")
# Guardamos silver. Los alquileres en una carpeta por día y la telemetría por
# fecha y hora, porque casi siempre se consulta por fechas y así solo se lee lo
# que hace falta.
con.execute("""COPY (SELECT *, inicio::DATE AS fecha FROM alquileres)
    TO 'lago/silver/alquileres' (FORMAT parquet, PARTITION_BY (fecha))""")
con.execute("""COPY (SELECT *, ts::DATE AS fecha, hour(ts) AS hora FROM telemetria)
    TO 'lago/silver/telemetria' (FORMAT parquet, PARTITION_BY (fecha, hora))""")
for tabla in ["ciudades", "usuarios", "vehiculos", "clientes_flota", "contratos",
              "contrato_vehiculo", "valoraciones", "incidencias"]:
    con.execute(f"COPY {tabla} TO 'lago/silver/{tabla}.parquet' (FORMAT parquet)")
print(f"  filas en silver: alquileres={contar('alquileres')} valoraciones={contar('valoraciones')} "
      f"incidencias={contar('incidencias')} telemetria={contar('telemetria')} ({time.time() - t:.2f} s)")
etiquetas = con.execute("SELECT etiqueta, count(*) FROM incidencias GROUP BY 1 ORDER BY 2 DESC").fetchall()
print("  etiquetas:", dict(etiquetas))
dias = len(os.listdir("lago/silver/alquileres"))
horas = 0
for carpeta_fecha in os.listdir("lago/silver/telemetria"):
    horas += len(os.listdir(f"lago/silver/telemetria/{carpeta_fecha}"))
print(f"  particiones: alquileres={dias} (una por día) telemetria={horas} (fecha/hora)")
 
# 3. GOLD
# Dejamos hechos los cruces que piden las preguntas d y e, para no tener que
# repetir todos los JOIN cada vez que alguien lo consulte.
print("\n=== 3. Gold: tablas por pregunta ===")
t = time.time()
# Una fila por ciudad. Sirve para la pregunta a (alquileres y duración media) y
# para la d. Una valoración es negativa si es un 1 o un 2, y en la d solo cuentan
# las incidencias de alquileres (no las de flota) de batería o avería.
con.execute("""CREATE TABLE gold_ciudad AS
    WITH alq AS (
        SELECT c.nombre AS ciudad, a.*
        FROM alquileres a JOIN vehiculos v USING (vehiculo_id) JOIN ciudades c USING (ciudad_id)),
    negativas AS (
        SELECT c.nombre AS ciudad, count(*) AS n
        FROM valoraciones x JOIN vehiculos v USING (vehiculo_id) JOIN ciudades c USING (ciudad_id)
        WHERE x.valoracion <= 2
        GROUP BY 1),
    inc AS (
        SELECT c.nombre AS ciudad, count(*) AS n
        FROM incidencias i JOIN vehiculos v USING (vehiculo_id) JOIN ciudades c USING (ciudad_id)
        WHERE i.alquiler_id IS NOT NULL AND i.etiqueta IN ('bateria', 'averia')
        GROUP BY 1)
    SELECT ciudad,
           count(*) AS alquileres,
           round(avg(date_diff('second', inicio, fin) / 60.0) FILTER (WHERE estado <> 'cancelado'), 1) AS duracion_media_min,
           round(100.0 * count(*) FILTER (WHERE estado = 'completado') / count(*), 1) AS pct_completados,
           any_value(negativas.n) AS valoraciones_negativas,
           any_value(inc.n) AS incidencias_bateria_averia,
           round(1000.0 * any_value(negativas.n) / count(*), 1) AS negativas_x1000,
           round(1000.0 * any_value(inc.n) / count(*), 1) AS incidencias_x1000
    FROM alq JOIN negativas USING (ciudad) JOIN inc USING (ciudad)
    GROUP BY ciudad""")
# Una fila por cliente de flota, para la pregunta e: cuántos vehículos tiene
# contratados y cuántas incidencias han tenido esos vehículos.
con.execute("""CREATE TABLE gold_cliente_flota AS
    WITH veh AS (
        SELECT ct.cliente_id, count(DISTINCT cv.vehiculo_id) AS vehiculos
        FROM contrato_vehiculo cv JOIN contratos ct USING (contrato_id)
        GROUP BY 1),
    inc AS (
        SELECT ct.cliente_id, count(*) AS incidencias
        FROM incidencias i JOIN contratos ct USING (contrato_id)
        GROUP BY 1)
    SELECT cf.cliente_id, cf.nombre, cf.tipo,
           coalesce(veh.vehiculos, 0) AS vehiculos_contratados,
           coalesce(inc.incidencias, 0) AS incidencias,
           round(coalesce(inc.incidencias, 0) / veh.vehiculos, 2) AS incidencias_por_vehiculo
    FROM clientes_flota cf LEFT JOIN veh USING (cliente_id) LEFT JOIN inc USING (cliente_id)""")
for tabla in ["gold_ciudad", "gold_cliente_flota"]:
    con.execute(f"COPY {tabla} TO 'lago/gold/{tabla}.parquet' (FORMAT parquet)")
    print(f"  gold/{tabla}.parquet: {contar(leer_parquet(f'lago/gold/{tabla}.parquet'))} filas")
print(f"  ({time.time() - t:.2f} s)")
 
# 4. RESPUESTAS
# Las siete preguntas, pero leyendo del lago. Tienen que salir los mismos números
# que con PostgreSQL (03), MongoDB (06) y pandas (07); si no, algo está mal.
print("\n=== 4. Respuestas ===")
gold_ciudad = "read_parquet('lago/gold/gold_ciudad.parquet')"
gold_clientes = "read_parquet('lago/gold/gold_cliente_flota.parquet')"
# a. ¿Qué ciudad tiene más alquileres por minutos y cuál es su duración media?
print("\na. Ciudad con más alquileres y duración media (min), desde gold_ciudad")
con.sql(f"""SELECT ciudad, alquileres, duracion_media_min
            FROM {gold_ciudad}
            ORDER BY alquileres DESC""").show()
# b. ¿Qué perfil de cliente, particular o profesional, genera más ingresos por
#    vehículo? Ingresos del perfil divididos entre los vehículos que ha usado.
print("b. Ingresos por vehículo según el perfil de cliente")
con.sql("""SELECT u.tipo_usuario,
                  sum(a.importe) AS ingresos,
                  count(DISTINCT a.vehiculo_id) AS vehiculos_usados,
                  round(sum(a.importe) / count(DISTINCT a.vehiculo_id), 2) AS ingresos_por_vehiculo
           FROM alquileres a JOIN usuarios u USING (usuario_id)
           GROUP BY 1
           ORDER BY 4 DESC""").show()
# c. ¿Cómo evoluciona la demanda por franja horaria y día de la semana en cada
#    ciudad? Usamos la media de alquileres por día, porque en octubre no todos
#    los días de la semana salen las mismas veces (jueves y viernes salen cinco).
print("c. Media de alquileres al día por día de la semana (filas) y ciudad (columnas)")
con.sql("""WITH por_dia AS (
               SELECT c.nombre AS ciudad, isodow(a.inicio) AS n,
                      ['lunes','martes','miércoles','jueves','viernes','sábado','domingo'][isodow(a.inicio)] AS dia,
                      count(*) / count(DISTINCT a.inicio::DATE) AS media
               FROM alquileres a JOIN vehiculos v USING (vehiculo_id) JOIN ciudades c USING (ciudad_id)
               GROUP BY 1, 2, 3)
           SELECT dia,
                  round(max(media) FILTER (WHERE ciudad = 'Madrid'), 1) AS Madrid,
                  round(max(media) FILTER (WHERE ciudad = 'Barcelona'), 1) AS Barcelona,
                  round(max(media) FILTER (WHERE ciudad = 'Valencia'), 1) AS Valencia
           FROM por_dia
           GROUP BY n, dia
           ORDER BY n""").show()
# por horas salen 72 filas, así que solo enseñamos la más baja y la más alta
print("   y por hora de inicio (mínimo y máximo de la media por hora en cada ciudad)")
con.sql("""WITH por_hora AS (
               SELECT c.nombre AS ciudad, hour(a.inicio) AS hora,
                      count(*) / count(DISTINCT a.inicio::DATE) AS media
               FROM alquileres a JOIN vehiculos v USING (vehiculo_id) JOIN ciudades c USING (ciudad_id)
               GROUP BY 1, 2)
           SELECT ciudad, count(*) AS horas, round(min(media), 1) AS minimo, round(max(media), 1) AS maximo
           FROM por_hora
           GROUP BY 1
           ORDER BY 1""").show()
# d. ¿Qué ciudades con más valoraciones negativas e incidencias de batería o
#    avería tienen también menos alquileres completados? Ya está en gold.
print("d. Valoraciones negativas, incidencias de batería/avería y % completados, desde gold_ciudad")
con.sql(f"""SELECT ciudad, alquileres, pct_completados AS pct_compl,
                   valoraciones_negativas AS negativas, incidencias_bateria_averia AS inc_bat_av,
                   negativas_x1000 AS neg_x1000, incidencias_x1000 AS inc_x1000
            FROM {gold_ciudad}
            ORDER BY negativas_x1000 DESC""").show()
# e. ¿Qué clientes de flota tienen más incidencias por vehículo contratado?
#    También está en gold. Enseñamos los ocho primeros de los veinte.
print("e. Clientes de flota por incidencias por vehículo, desde gold_cliente_flota (8 primeros de 20)")
con.sql(f"""SELECT nombre, tipo, vehiculos_contratados, incidencias, incidencias_por_vehiculo
            FROM {gold_clientes}
            ORDER BY incidencias_por_vehiculo DESC, nombre
            LIMIT 8""").show()
# f. Historial de un vehículo: juntamos sus alquileres, valoraciones e
#    incidencias en una sola lista y la ordenamos por fecha.
historial = f"""
    SELECT * FROM (
        SELECT inicio AS fecha, 'alquiler' AS tipo, alquiler_id::VARCHAR AS id,
               estado || ', ' || printf('%.2f', importe) || ' €' AS detalle
        FROM alquileres WHERE vehiculo_id = '{vehiculo}'
        UNION ALL
        SELECT fecha, 'valoracion', valoracion_id, valoracion || '/5'
        FROM valoraciones WHERE vehiculo_id = '{vehiculo}'
        UNION ALL
        SELECT fecha, 'incidencia', incidencia_id, etiqueta || ': ' || texto
        FROM incidencias WHERE vehiculo_id = '{vehiculo}')
    ORDER BY fecha, tipo"""
total_eventos = contar(f"({historial})")
print(f"f. Historial del vehículo {vehiculo}: {total_eventos} eventos (primeros 6)")
con.sql(historial + " LIMIT 6").show()
# g. Motos libres a menos de 500 m del usuario y con más del 30 % de batería.
#    De cada vehículo nos quedamos con su último mensaje y calculamos lo lejos que
#    está con la fórmula del semiverseno. Usamos el mismo radio de la Tierra que
#    MongoDB (6378,1 km) para que salgan los mismos metros que con $geoNear.
print(f"g. Motos libres a menos de 500 m de {(lat_usuario, lon_usuario)} con más del 30 % de batería")
con.sql(f"""WITH ultimo_mensaje AS (
                SELECT * FROM telemetria
                QUALIFY row_number() OVER (PARTITION BY vehiculo_id ORDER BY ts DESC) = 1),
            con_distancia AS (
                SELECT u.vehiculo_id, u.ts, u.bateria_pct, u.estado, v.linea,
                       2 * 6378100 * asin(sqrt(
                           pow(sin(radians(u.lat - {lat_usuario}) / 2), 2) +
                           cos(radians({lat_usuario})) * cos(radians(u.lat)) *
                           pow(sin(radians(u.lon - ({lon_usuario})) / 2), 2))) AS distancia_m
                FROM ultimo_mensaje u JOIN vehiculos v USING (vehiculo_id))
            SELECT vehiculo_id, round(distancia_m)::INT AS distancia_m, bateria_pct, ts
            FROM con_distancia
            WHERE linea = 'sharing' AND estado = 'libre' AND bateria_pct > 30 AND distancia_m <= 500
            ORDER BY distancia_m""").show()
print(f"Lago construido y preguntas respondidas en {time.time() - inicio:.2f} s")
# GRUPO_5
 
