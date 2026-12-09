"""
Calcula el último estado de cada vehículo a partir de la telemetría en bruto
del lago y lo deja en formato GeoJSON para cargarlo en la colección
estado_actual de MongoDB (con índice 2dsphere, ver 06_mongodb.py).
Se añade la línea del vehículo (sharing / flota), que sale de la tabla
vehiculos, porque la pregunta g solo debe devolver motos de sharing.
En producción cada mensaje haría un upsert sobre estado_actual al llegar;
aquí se recorre el lago una vez.
Uso: python3 05_estado_actual.py
Salida: datos/estado_actual.json
"""
import csv, glob, json
linea = {}
with open("datos/vehiculos.csv", encoding="utf-8") as f:
    for fila in csv.DictReader(f):
        linea[fila["vehiculo_id"]] = fila["linea"]
ultimo = {}
for ruta in sorted(glob.glob("lago/telemetria/fecha=*/hora=*/*.jsonl")):
    with open(ruta, encoding="utf-8") as f:
        for l in f:
            m = json.loads(l)
            if m["vehiculo_id"] not in ultimo or m["ts"] >= ultimo[m["vehiculo_id"]]["ts"]:
                ultimo[m["vehiculo_id"]] = m
docs = [{"_id": vid, "linea": linea[vid], "ts": m["ts"],
         "posicion": {"type": "Point", "coordinates": [m["lon"], m["lat"]]},  # GeoJSON: [lon, lat]
         "bateria_pct": m["bateria_pct"], "estado": m["estado"]}
        for vid, m in sorted(ultimo.items())]
with open("datos/estado_actual.json", "w", encoding="utf-8") as f:
    json.dump(docs, f, ensure_ascii=False, indent=1)
print(f"{len(docs)} vehículos en estado_actual")
# GRUPO_5
 
