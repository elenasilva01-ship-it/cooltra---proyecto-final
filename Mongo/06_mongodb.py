"""
Base documental (MongoDB): carga las colecciones y responde a la pregunta g.
  1. Carga las tres colecciones que preparan los scripts anteriores,
     reemplazando las que hubiera:
       valoraciones   <- datos/valoraciones.json
       incidencias    <- datos/incidencias_etiquetadas.json (04_etiquetar_incidencias.py)
       estado_actual  <- datos/estado_actual.json (05_estado_actual.py)
  2. Crea el índice 2dsphere sobre estado_actual y busca motos cercanas con $geoNear.
La dirección se lee de MONGO_URI y nunca se guarda en el repositorio.
Uso: MONGO_URI="<cadena de conexión>" python3 Mongo/06_mongodb.py
"""
import json, os
from pymongo import MongoClient
 
URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/cooltra")
db = MongoClient(URI).get_default_database("cooltra")
 
# 1. Carga (empieza de cero, también sin validador)
COLECCIONES = {
    "valoraciones": "datos/valoraciones.json",
    "incidencias": "datos/incidencias_etiquetadas.json",
    "estado_actual": "datos/estado_actual.json",
}
for coleccion, ruta in COLECCIONES.items():
    with open(ruta, encoding="utf-8") as f:
        docs = json.load(f)
    db.drop_collection(coleccion)
    db[coleccion].insert_many(docs)
    print(f"{coleccion:<14} {db[coleccion].count_documents({}):>6} documentos cargados")
 
# 2. Índice geoespacial sobre el último estado de cada vehículo
db.estado_actual.create_index([("posicion", "2dsphere")])
 
# g. ¿Qué motos libres hay ahora mismo a menos de 500 metros del usuario y
#    con más del 30 % de batería?
usuario = {"lat": 40.4168, "lon": -3.7038}   # posición del usuario (ejemplo: Madrid centro)
resultado = list(db.estado_actual.aggregate([
    {"$geoNear": {
        "near": {"type": "Point", "coordinates": [usuario["lon"], usuario["lat"]]},
        "distanceField": "distancia_m",
        "maxDistance": 500,
        "spherical": True,
        "query": {"linea": "sharing", "estado": "libre", "bateria_pct": {"$gt": 30}},
    }},
    {"$project": {"_id": 1, "bateria_pct": 1, "ts": 1, "distancia_m": {"$round": ["$distancia_m", 0]}}},
]))
print("\ng. Motos libres a menos de 500 m del usuario y con más del 30 % de batería")
print(json.dumps(resultado, ensure_ascii=False, indent=2))
# GRUPO_5
 
