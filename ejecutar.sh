#!/usr/bin/env bash
# Ejecuta el recorrido completo desde un lago vacío, con un solo comando:
# PostgreSQL, MongoDB y el lago.
# Requisitos: Python 3 con los paquetes de requirements.txt (duckdb, pandas,
# pymongo) y el cliente psql de PostgreSQL.
#   PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" bash ejecutar.sh
# Con Neon y Atlas, PGDB y MONGO_URI son sus cadenas de conexión (se pasan al
# ejecutar y nunca se guardan en el repositorio).
set -euo pipefail
cd "$(dirname "$0")"   # rutas relativas a la carpeta del repo, se lance desde donde se lance
export PGDB=${PGDB:-cooltra}
export MONGO_URI=${MONGO_URI:-mongodb://localhost:27017/cooltra}
rm -rf datos lago resultados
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
python3 Mongo/cargar_mongodb.py

# 4. Pregunta g (índice 2dsphere y consulta por cercanía)
python3 Mongo/06_mongodb.py | tee resultados/g.txt

# 5. Sección 3: validadores $jsonSchema, pipelines g y f con explain e índices
python3 Mongo/08_mongodb_seccion3.py | tee resultados/mongodb_seccion3.txt

# 6. Exportar ambas bases al lago y responder d, e, f
for t in ciudades vehiculos alquileres clientes_flota contratos contrato_vehiculo; do
  psql -d "$PGDB" -v ON_ERROR_STOP=1 -c "\copy $t TO 'lago/exportaciones/$t.csv' CSV HEADER"
done
python3 Mongo/exportar_mongodb.py
python3 Etapas/07_cruce.py MAD-0001 | tee resultados/d_e_f.txt

# 7. Lago con DuckDB (bronze, silver y gold) y las siete preguntas otra vez, desde el lago
python3 Etapas/09_lago.py MAD-0001 | tee resultados/lago.txt
# GRUPO_5
