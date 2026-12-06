#!/usr/bin/env bash
# Ejecuta el prototipo completo desde la carpeta del proyecto.
# Requisitos: Python 3 con pandas, PostgreSQL (psql), MongoDB con mongosh y
# MongoDB Database Tools (mongoimport, mongoexport).
#   PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" ./ejecutar.sh
set -euo pipefail
PGDB=${PGDB:-cooltra}
MONGO_URI=${MONGO_URI:-mongodb://localhost:27017/cooltra}
mkdir -p lago/exportaciones resultados
# 1. Datos sintéticos (tablas, documentos y telemetría en bruto en el lago)
python3 01_generar_datos.py
# 2. Base relacional y preguntas a, b, c
psql -d "$PGDB" -v ON_ERROR_STOP=1 -q -f 02_relacional.sql
psql -d "$PGDB" -v ON_ERROR_STOP=1 -f 03_consultas_sql.sql | tee resultados/a_b_c.txt
# 3. Base documental: etiquetado, último estado de cada vehículo y carga
python3 04_etiquetar_incidencias.py
python3 05_estado_actual.py
mongoimport --uri "$MONGO_URI" --collection valoraciones --drop --jsonArray --file datos/valoraciones.json
mongoimport --uri "$MONGO_URI" --collection incidencias  --drop --jsonArray --file datos/incidencias_etiquetadas.json
mongoimport --uri "$MONGO_URI" --collection estado_actual --drop --jsonArray --file datos/estado_actual.json
# 4. Pregunta g (índice 2dsphere y consulta por cercanía)
mongosh "$MONGO_URI" --quiet 06_mongodb.js | tee resultados/g.txt
# 5. Exportar ambas bases al lago y responder d, e, f
for t in ciudades vehiculos alquileres clientes_flota contratos contrato_vehiculo; do
  psql -d "$PGDB" -v ON_ERROR_STOP=1 -c "\copy $t TO 'lago/exportaciones/$t.csv' CSV HEADER"
done
mongoexport --uri "$MONGO_URI" --collection valoraciones --jsonArray --out lago/exportaciones/valoraciones.json
mongoexport --uri "$MONGO_URI" --collection incidencias  --jsonArray --out lago/exportaciones/incidencias.json
python3 07_cruce.py MAD-0001 | tee resultados/d_e_f.txt
# GRUPO_5
