#!/usr/bin/env bash
# Prototipo del lago desde cero, con un solo comando. Solo necesita Python con
# duckdb (requirements.txt): no hace falta PostgreSQL ni MongoDB.
#   bash prototipo.sh            (pregunta f sobre MAD-0001)
#   bash prototipo.sh BCN-0005   (pregunta f sobre otro vehículo)
set -euo pipefail
cd "$(dirname "$0")"   # rutas relativas a la carpeta del repo, se lance desde donde se lance

# empezamos con el lago vacío
rm -rf datos lago resultados
mkdir -p resultados

# 1. Datos sintéticos (semilla fija) y errores típicos de los dispositivos
python3 GeneradorDatos/01_generar_datos.py
python3 GeneradorDatos/01b_errores_telemetria.py

# 2. Lago con DuckDB: bronze -> silver -> gold y las siete preguntas
python3 Etapas/09_lago.py "${1:-MAD-0001}" | tee resultados/lago.txt
# GRUPO_5
