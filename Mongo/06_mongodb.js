"""
Pregunta g en la base documental (MongoDB).
Antes hay que cargar las colecciones con Mongo/cargar_mongodb.py (ver ejecutar.sh).
Uso: MONGO_URI="<cadena de conexión>" python3 Mongo/06_mongodb.py
"""
import json
from conexion import conectar

db = conectar()

# Índice geoespacial sobre el último estado de cada vehículo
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
print(json.dumps(resultado, ensure_ascii=False, indent=2))
# GRUPO_5
