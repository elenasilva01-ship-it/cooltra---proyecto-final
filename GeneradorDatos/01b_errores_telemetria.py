"""
Ensucia un poco la telemetría, como pasaría con dispositivos de verdad, para
que el lago tenga algo que limpiar (lo limpia Etapas/09_lago.py).
Mete tres tipos de errores:
- mensajes repetidos: el vehículo vuelve a mandar uno que ya había mandado (2 %)
- batería imposible: el sensor falla y marca -1 o 255 (60 mensajes)
- GPS sin señal: la posición llega como (0, 0) (60 mensajes)
Los errores se guardan en otro fichero dentro de la misma carpeta de fecha y hora.
Tiene su propia semilla (7), así que lo que genera 01_generar_datos.py no cambia.
Uso: python3 GeneradorDatos/01b_errores_telemetria.py (después de 01_generar_datos.py)
"""
import glob, json, random
rnd = random.Random(7)
PROB_REPETIDO = 0.02
N_BATERIA_MAL = 60
N_SIN_GPS = 60
# GRUPO_5
total = {"reenvio": 0, "bateria": 0, "gps": 0}
for ruta in sorted(glob.glob("lago/telemetria/fecha=*/hora=*/mensajes.jsonl")):
    with open(ruta, encoding="utf-8") as f:
        mensajes = [json.loads(linea) for linea in f]
    # Los errores de batería y GPS no los ponemos en el último minuto. Así el
    # último estado de cada moto (05_estado_actual.py) sigue saliendo igual.
    ultimo_minuto = max(m["ts"] for m in mensajes)
    se_pueden_estropear = [m for m in mensajes if m["ts"] < ultimo_minuto]
    malos = []
    # algunos mensajes se mandan dos veces
    for m in mensajes:
        if rnd.random() < PROB_REPETIDO:
            malos.append(dict(m))
            total["reenvio"] += 1
    # a otros se les estropea la batería
    for m in rnd.sample(se_pueden_estropear, N_BATERIA_MAL):
        malos.append(dict(m, bateria_pct=rnd.choice([-1, 255])))
        total["bateria"] += 1
    # y otros llegan sin posición
    for m in rnd.sample(se_pueden_estropear, N_SIN_GPS):
        malos.append(dict(m, lat=0.0, lon=0.0))
        total["gps"] += 1
    rnd.shuffle(malos)   # los mezclamos para que no lleguen ordenados por tipo
    with open(ruta.replace("mensajes.jsonl", "mensajes_reenvios.jsonl"), "w", encoding="utf-8") as f:
        for m in malos:
            f.write(json.dumps(m) + "\n")
print(f"mensajes con errores: reenvios={total['reenvio']} bateria_imposible={total['bateria']} "
      f"gps_sin_senal={total['gps']} total={sum(total.values())}")
# GRUPO_5
 
