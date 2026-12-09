"""
Sección 3 · Modelo de documentos (MongoDB Atlas)
Validadores $jsonSchema, índices justificados con explain y dos pipelines.
 
Requisito: colecciones ya cargadas con Mongo/06_mongodb.py (ver ejecutar.py):
valoraciones, incidencias (etiquetadas) y estado_actual.
 
Dos formas de usarlo:
  1) Entero:      MONGO_URI="<cadena de Atlas>" python3 Mongo/08_mongodb_seccion3.py
  2) Por bloques: MONGO_URI="<cadena de Atlas>" python3 Mongo/08_mongodb_seccion3.py 4 5
     (cada bloque = una captura para la memoria; los números van del 0 al 9)
"""
import json, os, re, sys
from pymongo import MongoClient
from pymongo.errors import OperationFailure, WriteError
 
# La dirección se lee de MONGO_URI y nunca se guarda en el repositorio.
URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/cooltra")
db = MongoClient(URI).get_default_database("cooltra")
 
 
def uri_sin_contrasena():
    """La URI con usuario y contraseña tapados, para poder enseñarla en una captura."""
    return re.sub(r"//[^@/]*@", "//***@", URI)
 
 
def mostrar(x):
    print(json.dumps(x, ensure_ascii=False, indent=2, default=str))
 
 
def resumen_explain(exp):
    """Resume un explain en modo executionStats: etapas del plan, documentos y
    claves examinados, documentos devueltos y tiempo. Sirve para find() y para
    aggregate() (incluida la subconsulta de $unionWith)."""
    filas = []
 
    def etapas(plan, out):
        if not isinstance(plan, dict):
            return out
        if "stage" in plan:
            out.append(plan["stage"] + (f"({plan['indexName']})" if plan.get("indexName") else ""))
        for k in ("inputStage", "queryPlan"):
            if k in plan:
                etapas(plan[k], out)
        for p in plan.get("inputStages", []):
            etapas(p, out)
        return out
 
    def recorrer(o):
        if isinstance(o, list):
            for x in o:
                recorrer(x)
            return
        if not isinstance(o, dict):
            return
        if "executionStats" in o and "queryPlanner" in o:
            es = o["executionStats"]
            filas.append({
                "coleccion": (o["queryPlanner"].get("namespace") or "").split(".")[-1],
                "plan": " <- ".join(etapas(o["queryPlanner"].get("winningPlan"), [])),
                "devueltos": es.get("nReturned"),
                "claves_examinadas": es.get("totalKeysExamined"),
                "docs_examinados": es.get("totalDocsExamined"),
                "ms": es.get("executionTimeMillis"),
            })
        for k, v in o.items():
            if k not in ("executionStats", "queryPlanner"):
                recorrer(v)
 
    recorrer(exp)
    for f in filas:
        mostrar(f)
 
 
def explain_aggregate(coleccion, pipeline):
    return db.command({"explain": {"aggregate": coleccion, "pipeline": pipeline, "cursor": {}},
                       "verbosity": "executionStats"})
 
 
# BLOQUE 0 · Conexión y datos cargados
def bloque0():
    print("Servidor:", uri_sin_contrasena())
    print("Base de datos:", db.name)
    for c in ["valoraciones", "incidencias", "estado_actual"]:
        print(f"{c:<14} {db[c].count_documents({})} documentos")
 
 
# BLOQUE 1 · Validador de valoraciones
# Se valida el núcleo que necesitan las consultas (claves, fecha, nota) y se
# deja abierto el resto: `texto` es opcional (solo lo trae el 40 %).
# alquiler_id es una REFERENCIA a alquileres de PostgreSQL, no un embebido:
# la valoración llega después del viaje y por otro canal (la app).
ESQUEMA_VALORACIONES = {"$jsonSchema": {
    "bsonType": "object",
    "title": "Valoración de un alquiler de motosharing",
    "required": ["valoracion_id", "alquiler_id", "vehiculo_id", "fecha", "valoracion"],
    "properties": {
        "valoracion_id": {"bsonType": "string", "pattern": "^VAL-[0-9]{6}$"},
        "alquiler_id": {"bsonType": ["int", "long"], "minimum": 1,
                        "description": "referencia a alquileres.alquiler_id (PostgreSQL)"},
        "vehiculo_id": {"bsonType": "string", "pattern": "^(MAD|BCN|VLC)-[0-9]{4}$"},
        "fecha": {"bsonType": "string",
                  "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$"},
        "valoracion": {"bsonType": ["int", "long"], "minimum": 1, "maximum": 5},
        "texto": {"bsonType": "string", "maxLength": 500},
    },
}}
 
 
def bloque1():
    # collMod necesita un usuario con rol "Atlas admin" (readWrite no basta).
    db.command("collMod", "valoraciones", validator=ESQUEMA_VALORACIONES,
               validationLevel="strict", validationAction="error")
    print("valoraciones que NO cumplen el esquema:",
          db.valoraciones.count_documents({"$nor": [ESQUEMA_VALORACIONES]}))
 
 
# BLOQUE 2 · Validador de incidencias
# Obligatorio: identificador, vehículo, fecha, texto y la etiqueta calculada.
# Opcionales (cada uno aparece solo en parte de los documentos): categoria,
# fotos, coordenadas, bateria_pct y respuesta_soporte. Las incidencias no
# llevan nota: la puntuación vive solo en la colección valoraciones.
# oneOf: una incidencia viene de un alquiler (B2C) O de un contrato de flota
# (B2B), nunca de los dos ni de ninguno.
ESQUEMA_INCIDENCIAS = {"$jsonSchema": {
    "bsonType": "object",
    "title": "Incidencia enviada desde la app",
    "required": ["incidencia_id", "vehiculo_id", "fecha", "texto", "etiqueta"],
    "oneOf": [{"required": ["alquiler_id"], "not": {"required": ["contrato_id"]}},
              {"required": ["contrato_id"], "not": {"required": ["alquiler_id"]}}],
    "properties": {
        "incidencia_id": {"bsonType": "string", "pattern": "^INC-[0-9]{5}$"},
        "alquiler_id": {"bsonType": ["int", "long"], "minimum": 1},
        "contrato_id": {"bsonType": ["int", "long"], "minimum": 1},
        "vehiculo_id": {"bsonType": "string", "pattern": "^(MAD|BCN|VLC)-[0-9]{4}$"},
        "fecha": {"bsonType": "string",
                  "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$"},
        "texto": {"bsonType": "string", "minLength": 1, "maxLength": 1000},
        "etiqueta": {"enum": ["bateria", "averia", "otra"]},
        "categoria": {"enum": ["bateria", "averia", "otra"]},
        "fotos": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"}},
        "coordenadas": {"bsonType": "object", "required": ["lat", "lon"],
                        "properties": {"lat": {"bsonType": "double", "minimum": -90, "maximum": 90},
                                       "lon": {"bsonType": "double", "minimum": -180, "maximum": 180}}},
        "bateria_pct": {"bsonType": ["int", "long"], "minimum": 0, "maximum": 100},
        "respuesta_soporte": {"bsonType": "string"},
    },
}}
 
 
def bloque2():
    db.command("collMod", "incidencias", validator=ESQUEMA_INCIDENCIAS,
               validationLevel="strict", validationAction="error")
    print("incidencias que NO cumplen el esquema:",
          db.incidencias.count_documents({"$nor": [ESQUEMA_INCIDENCIAS]}))
 
 
# BLOQUE 3 · Prueba del validador: tres documentos mal formados
# Ninguno se inserta; se muestra el motivo del rechazo.
def motivos(error):
    """Traduce el detalle del error de validación a una lista corta de reglas."""
    reglas = (((error.details or {}).get("errInfo") or {}).get("details") or {}) \
        .get("schemaRulesNotSatisfied", [])
    textos = []
    for r in reglas:
        op = r.get("operatorName")
        if op == "required":
            textos.append("falta " + ", ".join(r.get("missingProperties", [])))
        elif op == "properties":
            partes = []
            for p in r.get("propertiesNotSatisfied", []):
                detalle = ", ".join(
                    d.get("operatorName", "") +
                    (" " + json.dumps(d["specifiedAs"][d["operatorName"]], ensure_ascii=False)
                     if d.get("specifiedAs") and d.get("operatorName") in d["specifiedAs"] else "")
                    for d in p.get("details", []))
                partes.append(f"{p.get('propertyName')} incumple {detalle}")
            textos.append("; ".join(partes))
        elif op == "oneOf":
            textos.append("oneOf: debe tener alquiler_id O contrato_id, no los dos")
        else:
            textos.append(str(op))
    return " | ".join(textos)
 
 
def probar(coleccion, descripcion, doc):
    try:
        db[coleccion].insert_one(doc)
        print("ACEPTADO (no debería):", descripcion)
    except WriteError as e:
        print("RECHAZADO ·", descripcion)
        print("   ", e.details.get("errmsg", str(e)), "->", motivos(e))
 
 
def bloque3():
    probar("valoraciones", "nota 7 sobre 5",
           {"valoracion_id": "VAL-999999", "alquiler_id": 1, "vehiculo_id": "MAD-0001",
            "fecha": "2026-10-31T10:00:00", "valoracion": 7})
    probar("incidencias", "con alquiler_id y contrato_id a la vez",
           {"incidencia_id": "INC-99999", "alquiler_id": 1, "contrato_id": 3, "vehiculo_id": "MAD-0001",
            "fecha": "2026-10-31T10:00:00", "texto": "La moto no arranca", "etiqueta": "averia"})
    probar("incidencias", "sin etiqueta y con batería al 150 %",
           {"incidencia_id": "INC-99998", "alquiler_id": 1, "vehiculo_id": "MAD-0001",
            "fecha": "2026-10-31T10:00:00", "texto": "Sin carga", "bateria_pct": 150})
 
 
# BLOQUE 4 · Pipeline 1 (pregunta g): motos libres a menos de 500 m del
# usuario con más del 30 % de batería. Necesita el índice 2dsphere.
USUARIO = {"lat": 40.4168, "lon": -3.7038}   # ejemplo: Madrid, Puerta del Sol
PIPELINE_G = [
    {"$geoNear": {
        "near": {"type": "Point", "coordinates": [USUARIO["lon"], USUARIO["lat"]]},   # GeoJSON: [lon, lat]
        "distanceField": "distancia_m",
        "maxDistance": 500,
        "spherical": True,
        "query": {"linea": "sharing", "estado": "libre", "bateria_pct": {"$gt": 30}},
    }},
    {"$project": {"_id": 1, "bateria_pct": 1, "ts": 1, "distancia_m": {"$round": ["$distancia_m", 0]}}},
]
 
 
def bloque4():
    db.estado_actual.create_index([("posicion", "2dsphere")])
    mostrar(list(db.estado_actual.aggregate(PIPELINE_G)))
 
 
# BLOQUE 5 · explain del pipeline 1 y prueba sin el índice
# Con el índice: el plan usa GEO_NEAR_2DSPHERE y solo examina las motos
# cercanas. Sin él, $geoNear ni siquiera se puede ejecutar.
def bloque5():
    db.estado_actual.create_index([("posicion", "2dsphere")])
    resumen_explain(explain_aggregate("estado_actual", PIPELINE_G))
    db.estado_actual.drop_index("posicion_2dsphere")
    try:
        list(db.estado_actual.aggregate(PIPELINE_G))
    except OperationFailure as e:
        print("Sin índice 2dsphere ->", e.details.get("errmsg", str(e)))
    db.estado_actual.create_index([("posicion", "2dsphere")])   # se vuelve a crear
 
 
# BLOQUE 6 · Pipeline 2 (parte documental de la pregunta f): valoraciones e
# incidencias de un vehículo, en una sola lista ordenada por fecha.
# Los alquileres del vehículo vienen de PostgreSQL y se juntan en 07_cruce.py.
VEHICULO = "MAD-0001"
PIPELINE_F = [
    {"$match": {"vehiculo_id": VEHICULO}},
    {"$project": {"_id": 0, "fecha": 1, "tipo": {"$literal": "valoracion"}, "id": "$valoracion_id",
                  "alquiler_id": 1, "detalle": {"$concat": [{"$toString": "$valoracion"}, "/5"]}}},
    {"$unionWith": {
        "coll": "incidencias",
        "pipeline": [
            {"$match": {"vehiculo_id": VEHICULO}},
            {"$project": {"_id": 0, "fecha": 1, "tipo": {"$literal": "incidencia"}, "id": "$incidencia_id",
                          "alquiler_id": 1, "contrato_id": 1,
                          "detalle": {"$concat": ["$etiqueta", ": ", "$texto"]}}},
        ]}},
    {"$sort": {"fecha": 1}},
]
 
 
def bloque6():
    historial = list(db.valoraciones.aggregate(PIPELINE_F))
    for ev in historial:
        origen = f"alquiler {ev['alquiler_id']}" if ev.get("alquiler_id") else f"contrato {ev.get('contrato_id')}"
        print(ev["fecha"], "|", f"{ev['tipo']:<10}", "|", f"{ev['id']:<10}", "|", f"{origen:<14}", "|", ev["detalle"])
    print(len(historial), "eventos del vehículo", VEHICULO)
 
 
# BLOQUE 7 · explain del pipeline 2 SIN índice en vehiculo_id
# Cada $match recorre la colección entera (COLLSCAN).
def bloque7():
    for c in ["valoraciones", "incidencias"]:
        try:
            db[c].drop_index("vehiculo_id_1")
        except OperationFailure:
            pass   # no existía
    resumen_explain(explain_aggregate("valoraciones", PIPELINE_F))
 
 
# BLOQUE 8 · Índice en vehiculo_id y explain del pipeline 2 CON índice
# Pasa a IXSCAN: solo se leen los documentos del vehículo. Con la telemetría y
# el histórico de años de la versión real, esto es lo que mantiene la
# consulta de detalle en milisegundos.
def bloque8():
    db.valoraciones.create_index([("vehiculo_id", 1)])
    db.incidencias.create_index([("vehiculo_id", 1)])
    resumen_explain(explain_aggregate("valoraciones", PIPELINE_F))
 
 
# BLOQUE 9 (extra) · ¿Por qué incidencias en MongoDB? Cuántas traen cada
# campo opcional. Es la cifra que respalda la decisión 1 del foro.
def bloque9():
    def cuenta_si_existe(campo):
        return {"$sum": {"$cond": [{"$ne": [{"$type": "$" + campo}, "missing"]}, 1, 0]}}
    grupo = {"_id": None, "total": {"$sum": 1}}
    for c in ["categoria", "fotos", "coordenadas", "bateria_pct", "respuesta_soporte"]:
        grupo["con_" + c] = cuenta_si_existe(c)
    grupo["de_alquiler"] = cuenta_si_existe("alquiler_id")
    grupo["de_contrato"] = cuenta_si_existe("contrato_id")
    mostrar(list(db.incidencias.aggregate([{"$group": grupo}, {"$project": {"_id": 0}}])))
 
 
BLOQUES = [bloque0, bloque1, bloque2, bloque3, bloque4, bloque5, bloque6, bloque7, bloque8, bloque9]
 
if __name__ == "__main__":
    elegidos = [int(a) for a in sys.argv[1:]] or range(len(BLOQUES))
    for n in elegidos:
        print(f"\n--- BLOQUE {n} ---")
        BLOQUES[n]()
# GRUPO_5
 
