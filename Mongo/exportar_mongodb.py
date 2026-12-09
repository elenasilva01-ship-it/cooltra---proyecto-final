"""
Exporta las colecciones valoraciones e incidencias de MongoDB al lago
(lago/exportaciones/), para cruzarlas con las tablas de PostgreSQL en
Etapas/07_cruce.py. Hace lo mismo que mongoexport --jsonArray, sin el _id.
Uso: MONGO_URI="<cadena de conexión>" python3 Mongo/exportar_mongodb.py
"""
import json, os
from conexion import conectar

os.makedirs("lago/exportaciones", exist_ok=True)
db = conectar()
for coleccion in ["valoraciones", "incidencias"]:
    docs = list(db[coleccion].find({}, {"_id": 0}))
    with open(f"lago/exportaciones/{coleccion}.json", "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)
    print(f"  {coleccion:<14} {len(docs):>6} documentos exportados")
# GRUPO_5
