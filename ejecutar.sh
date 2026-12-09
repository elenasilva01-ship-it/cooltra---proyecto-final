#!/usr/bin/env bash
# Ejecuta el prototipo completo desde un lago vacío, con un solo comando.
# Requisitos: Python 3 con pandas y duckdb (requirements.txt), PostgreSQL (psql), MongoDB con mongosh y
# MongoDB Database Tools (mongoimport, mongoexport).
#   PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" ./ejecutar.sh
# Con Neon y Atlas, PGDB y MONGO_URI son sus cadenas de conexión (se pasan al
# ejecutar y nunca se guardan en el repositorio).
set -euo pipefail
cd "$(dirname "$0")"   # rutas relativas a la carpeta del repo, se lance desde donde se lance
PGDB=${PGDB:-cooltra}
MONGO_URI=${MONGO_URI:-mongodb://localhost:27017/cooltra}
mkdir -p lago/exportaciones resultados

# 1. Datos sintéticos (tablas, documentos y telemetría en bruto en el lago)
python3 GeneradorDatos/01_generar_datos.py
python3 GeneradorDatos/01b_errores_telemetria.py

# 2. Base relacional y preguntas a, b, c
psql -d "$PGDB" -v ON_ERROR_STOP=1 -q -f Etapas/02_relacional.sql
psql -d "$PGDB" -v ON_ERROR_STOP=1 -f Etapas/03_consultas_sql.sql | tee resultados/a_b_c.txt

# 3. Base documental: etiquetado, último estado de cada vehículo y carga
python3 Mongo/04_etiquetar_incidencias.py
python3 Mongo/05_estado_actual.py
mongoimport --uri "$MONGO_URI" --collection valoraciones --drop --jsonArray --file datos/valoraciones.json
mongoimport --uri "$MONGO_URI" --collection incidencias  --drop --jsonArray --file datos/incidencias_etiquetadas.json
mongoimport --uri "$MONGO_URI" --collection estado_actual --drop --jsonArray --file datos/estado_actual.json

# 4. Pregunta g (índice 2dsphere y consulta por cercanía)
mongosh "$MONGO_URI" --quiet Mongo/06_mongodb.js | tee resultados/g.txt

# 5. Sección 3: validadores $jsonSchema, pipelines g y f con explain e índices
mongosh "$MONGO_URI" --quiet Mongo/08_mongodb_seccion3.js | tee resultados/mongodb_seccion3.txt

# 6. Exportar ambas bases al lago y responder d, e, f
for t in ciudades vehiculos alquileres clientes_flota contratos contrato_vehiculo; do
  psql -d "$PGDB" -v ON_ERROR_STOP=1 -c "\copy $t TO 'lago/exportaciones/$t.csv' CSV HEADER"
done
mongoexport --uri "$MONGO_URI" --collection valoraciones --jsonArray --out lago/exportaciones/valoraciones.json
mongoexport --uri "$MONGO_URI" --collection incidencias  --jsonArray --out lago/exportaciones/incidencias.json
python3 Etapas/07_cruce.py MAD-0001 | tee resultados/d_e_f.txt

# 7. Lago con DuckDB (bronze, silver y gold) y las siete preguntas otra vez, desde el lago
python3 Etapas/09_lago.py MAD-0001 | tee resultados/lago.txt
# GRUPO_5
