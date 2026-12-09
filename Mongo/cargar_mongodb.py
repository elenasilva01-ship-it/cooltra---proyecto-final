"""
Carga en MongoDB las tres colecciones que preparan los scripts anteriores,
reemplazando las que hubiera (como mongoimport --drop):
  valoraciones   <- datos/valoraciones.json
  incidencias    <- datos/incidencias_etiquetadas.json (04_etiquetar_incidencias.py)
  estado_actual  <- datos/estado_actual.json (05_estado_actual.py)
Uso: MONGO_URI="<cadena de conexión>" python3 Mongo/cargar_mongodb.py
"""
import json
from conexion import conectar, uri_sin_contrasena

COLECCIONES = {
    "valoraciones": "datos/valoraciones.json",
    "incidencias": "datos/incidencias_etiquetadas.json",
    "estado_actual": "datos/estado_actual.json",
}

db = conectar()
print("Servidor:", uri_sin_contrasena())
for coleccion, ruta in COLECCIONES.items():
    with open(ruta, encoding="utf-8") as f:
        docs = json.load(f)
    db.drop_collection(coleccion)          # empieza de cero, también sin validador
    db[coleccion].insert_many(docs)
    print(f"  {coleccion:<14} {db[coleccion].count_documents({}):>6} documentos cargados")
# GRUPO_5
