"""
Script de generación de datos del prototipo para el caso de negocio presentado: Cooltra.

Este script se ha elaborado con ayuda de IA. Los datos que genera son inventados
y no reflejan la actividad real de la empresa; funcionan únicamente como un entorno
simulado de prueba. Para ello utilizamos una semilla fija (seed) que garantiza la
reproducibilidad: aunque los registros se crean mediante fórmulas aleatorias, en
cada ejecución se obtienen exactamente los mismos datos.

Este conjunto de datos servirá como base para el desarrollo de nuestro proyecto
y para dar respuesta a las preguntas de negocio planteadas. Incluye tablas para
el modelo relacional, documentos JSON para MongoDB y mensajes de telemetría
para el lago de datos.

Archivos de salida:

  datos/*.csv: 7 tablas del modelo relacional
  datos/valoraciones.json: documentos de valoraciones
  datos/incidencias.json: documentos de incidencias (sin etiqueta)
  lago/telemetria/fecha=.../hora=.../mensajes.jsonl: telemetría en bruto

Uso:
  python3 01_generar_datos.py
"""

import csv, json, math, os, random
from datetime import date, datetime, timedelta

random.seed(42)

# ---------------------------------------------------------------------------
# Parámetros
# Los marcados [propuesta] salen de la propuesta. El resto son supuestos del
# generador, solo necesarios para poder rellenar los campos.
# ---------------------------------------------------------------------------
ESCALA = 20                          # prototipo a 1/20 del volumen supuesto
MOTOS_SHARING = 6000 // ESCALA       # [propuesta] 6.000 motos en sharing
VEHICULOS_FLOTA = 2000 // ESCALA     # [propuesta] 2.000 vehículos de flota
ALQ_POR_MOTO_DIA = 2.5               # [propuesta]
PROB_VALORACION = 1 / 5              # [propuesta] una valoración cada 5 viajes
PROB_INCIDENCIA = 1 / 50             # [propuesta] una incidencia cada 50 viajes
# Flota: no hay alquileres; se usa la misma tasa por vehículo y día que en
# sharing (2,5 viajes/día x 1/50 = 0,05).
PROB_INCIDENCIA_FLOTA_DIA = ALQ_POR_MOTO_DIA * PROB_INCIDENCIA
INICIO, DIAS = date(2026, 10, 1), 30  # periodo simulado
N_USUARIOS = 3000
PROB_PROFESIONAL = 0.2
PROB_ESTADO = {"completado": 0.90, "cancelado": 0.05, "interrumpido": 0.05}
EUR_MIN = 0.26                        # tarifa sintética por minuto
N_CLIENTES_FLOTA = 20
EUR_VEHICULO_MES = 120                # importe sintético por vehículo y mes
MINUTOS_TELEMETRIA = 60               # 1 hora de telemetría (cada minuto)
RADIO_KM = 2.0                        # dispersión de las motos en cada ciudad

# [propuesta] ciudades del motosharing; coordenadas aproximadas del centro
CIUDADES = [(1, "Madrid", "MAD", 40.4168, -3.7038),
            (2, "Barcelona", "BCN", 41.3874, 2.1686),
            (3, "Valencia", "VLC", 39.4699, -0.3763)]

TEXTOS_INCIDENCIA = {
    "bateria": ["Se quedó sin batería a mitad de camino", "La moto estaba descargada",
                "Se apagó de repente en un semáforo", "Marca muy poca autonomía",
                "Sin carga al poco de salir"],
    "averia": ["La moto no arranca", "El freno trasero no funciona bien",
               "Pinchazo en la rueda delantera", "La maneta está rota",
               "Avería en el motor"],
    "otra": ["El casco estaba sucio", "No encontraba la moto en la ubicación indicada",
             "La app no me dejaba finalizar el viaje"],
}
TEXTOS_VALORACION = ["Todo bien", "Moto limpia y cómoda", "Tardé en encontrarla",
                     "El casco olía mal", "Muy rápida de desbloquear"]

os.makedirs("datos", exist_ok=True)


def escribir_csv(nombre, cabecera, filas):
    with open(f"datos/{nombre}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cabecera)
        w.writerows(filas)


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S")


def punto_cercano(lat, lon, radio_km):
    r = radio_km * math.sqrt(random.random())
    a = random.uniform(0, 2 * math.pi)
    dlat = (r * math.cos(a)) / 111.32
    dlon = (r * math.sin(a)) / (111.32 * math.cos(math.radians(lat)))
    return round(lat + dlat, 6), round(lon + dlon, 6)


# --- ciudades ---------------------------------------------------------------
escribir_csv("ciudades", ["ciudad_id", "nombre"], [(c[0], c[1]) for c in CIUDADES])

# --- vehiculos --------------------------------------------------------------
vehiculos = []  # (vehiculo_id, matricula, modelo, ciudad_id, linea)
contador = {c[2]: 0 for c in CIUDADES}
letras = "BCDFGHJKLMNPRSTVWXYZ"


def nuevo_vehiculo(ciudad, linea):
    contador[ciudad[2]] += 1
    vid = f"{ciudad[2]}-{contador[ciudad[2]]:04d}"
    matricula = f"{random.randint(0, 9999):04d}{''.join(random.choices(letras, k=3))}"
    vehiculos.append((vid, matricula, random.choice(["M1", "M2"]), ciudad[0], linea))


for i in range(MOTOS_SHARING):
    nuevo_vehiculo(CIUDADES[i % 3], "sharing")
for i in range(VEHICULOS_FLOTA):
    nuevo_vehiculo(CIUDADES[i % 3], "flota")
escribir_csv("vehiculos", ["vehiculo_id", "matricula", "modelo", "ciudad_id", "linea"], vehiculos)
sharing = [v for v in vehiculos if v[4] == "sharing"]
flota = [v for v in vehiculos if v[4] == "flota"]

# --- usuarios ---------------------------------------------------------------
usuarios = []
for uid in range(1, N_USUARIOS + 1):
    tipo = "profesional" if random.random() < PROB_PROFESIONAL else "particular"
    alta = date(2025, 1, 1) + timedelta(days=random.randint(0, 637))  # hasta 30/09/2026
    usuarios.append((uid, tipo, alta.isoformat()))
escribir_csv("usuarios", ["usuario_id", "tipo_usuario", "fecha_alta"], usuarios)

# --- clientes_flota, contratos, contrato_vehiculo ---------------------------
tipos_cliente = ["empresa", "administracion", "cuerpo de seguridad"]
clientes = [(c, f"Cliente {c:02d}", tipos_cliente[(c - 1) % 3]) for c in range(1, N_CLIENTES_FLOTA + 1)]
escribir_csv("clientes_flota", ["cliente_id", "nombre", "tipo"], clientes)

# cada vehículo de flota entra en un contrato; un contrato por cliente en el periodo
asignacion = {c[0]: [] for c in clientes}
for i, v in enumerate(flota):
    asignacion[clientes[i % N_CLIENTES_FLOTA][0]].append(v[0])
contratos, contrato_vehiculo, contrato_de = [], [], {}
fin_periodo = INICIO + timedelta(days=DIAS - 1)
for cid, vids in asignacion.items():
    contratos.append((cid, cid, INICIO.isoformat(), fin_periodo.isoformat(), len(vids) * EUR_VEHICULO_MES))
    for vid in vids:
        contrato_vehiculo.append((cid, vid))
        contrato_de[vid] = cid
escribir_csv("contratos", ["contrato_id", "cliente_id", "fecha_inicio", "fecha_fin", "importe_mensual"], contratos)
escribir_csv("contrato_vehiculo", ["contrato_id", "vehiculo_id"], contrato_vehiculo)

# --- alquileres -------------------------------------------------------------
alquileres = []
n_alquileres = int(len(sharing) * ALQ_POR_MOTO_DIA * DIAS)
estados, pesos = list(PROB_ESTADO), list(PROB_ESTADO.values())
for aid in range(1, n_alquileres + 1):
    v = random.choice(sharing)
    u = random.choice(usuarios)
    inicio = datetime.combine(INICIO + timedelta(days=random.randrange(DIAS)), datetime.min.time()) \
        + timedelta(minutes=random.randrange(1440))
    estado = random.choices(estados, pesos)[0]
    if estado == "cancelado":
        minutos, km = 0, 0.0
    else:
        minutos = random.randint(5, 40) if estado == "completado" else random.randint(2, 20)
        km = round(minutos / 60 * random.uniform(12, 25), 2)
    fin = inicio + timedelta(minutes=minutos)
    alquileres.append((aid, u[0], v[0], iso(inicio), iso(fin), km, round(minutos * EUR_MIN, 2), estado))
escribir_csv("alquileres", ["alquiler_id", "usuario_id", "vehiculo_id", "inicio", "fin",
                            "distancia_km", "importe", "estado"], alquileres)

# --- Valoraciones e incidencias (JSON con campos variables) ------------------
# Creamos dos colecciones distintas. Las valoraciones son la nota que el usuario
# pone a un viaje; las incidencias son los problemas que reporta (batería,
# avería...). Cada tipo de documento guarda solo su información y no se mezclan.

valoraciones, incidencias = [], []
n_inc = 0


def nueva_incidencia(base, fecha, lat, lon):
    global n_inc
    n_inc += 1
    grupo = random.choice(list(TEXTOS_INCIDENCIA))
    doc = {"incidencia_id": f"INC-{n_inc:05d}", **base, "fecha": iso(fecha),
           "texto": random.choice(TEXTOS_INCIDENCIA[grupo])}
    # campos opcionales (cada uno aparece en la mitad de los documentos)
    if random.random() < 0.5:
        doc["categoria"] = grupo
    # Decisión del grupo: las incidencias no llevan campo "valoracion".
    # Las puntuaciones viven solo en la colección de valoraciones.
    if random.random() < 0.5:
        doc["fotos"] = [f"inc{n_inc}_{k}.jpg" for k in range(1, random.randint(1, 3) + 1)]
    if random.random() < 0.5:
        doc["coordenadas"] = dict(zip(("lat", "lon"), punto_cercano(lat, lon, RADIO_KM)))
    if random.random() < 0.5:
        doc["bateria_pct"] = random.randint(0, 100)
    if random.random() < 0.5:
        doc["respuesta_soporte"] = "Revisado por el equipo técnico"
    incidencias.append(doc)


centro = {c[0]: (c[3], c[4]) for c in CIUDADES}
ciudad_de = {v[0]: v[3] for v in vehiculos}
for (aid, _, vid, ini, fin, _, _, estado) in alquileres:
    fin_dt = datetime.fromisoformat(fin)
    if estado != "cancelado" and random.random() < PROB_VALORACION:
        doc = {"valoracion_id": f"VAL-{len(valoraciones) + 1:06d}", "alquiler_id": aid,
               "vehiculo_id": vid, "fecha": iso(fin_dt + timedelta(minutes=random.randint(1, 30))),
               "valoracion": random.choices([1, 2, 3, 4, 5], [0.1, 0.1, 0.2, 0.3, 0.3])[0]}
        if random.random() < 0.4:
            doc["texto"] = random.choice(TEXTOS_VALORACION)
        valoraciones.append(doc)
    if random.random() < PROB_INCIDENCIA:
        nueva_incidencia({"alquiler_id": aid, "vehiculo_id": vid},
                         fin_dt + timedelta(minutes=random.randint(1, 30)), *centro[ciudad_de[vid]])

for v in flota:
    for d in range(DIAS):
        if random.random() < PROB_INCIDENCIA_FLOTA_DIA:
            fecha = datetime.combine(INICIO + timedelta(days=d), datetime.min.time()) \
                + timedelta(minutes=random.randrange(1440))
            nueva_incidencia({"contrato_id": contrato_de[v[0]], "vehiculo_id": v[0]},
                             fecha, *centro[v[3]])

incidencias.sort(key=lambda d: d["fecha"])
with open("datos/valoraciones.json", "w", encoding="utf-8") as f:
    json.dump(valoraciones, f, ensure_ascii=False, indent=1)
with open("datos/incidencias.json", "w", encoding="utf-8") as f:
    json.dump(incidencias, f, ensure_ascii=False, indent=1)

# --- Telemetría en bruto (flujo continuo) ------------------------------------
# Simulamos lo que enviarían los vehículos a Cooltra: cada vehículo manda un
# mensaje por minuto con su posición, su batería y su estado (libre, en uso o
# en mantenimiento). Generamos solo 1 hora de mensajes, no todo el mes, para
# que el prototipo sea ligero. Los mensajes se guardan tal cual llegan, sin
# transformar (capa bronze del lago), en una carpeta por fecha y hora.

t0 = datetime.combine(fin_periodo, datetime.min.time()) + timedelta(hours=23)
pos, bat, est = {}, {}, {}
for v in vehiculos:
    pos[v[0]] = punto_cercano(*centro[v[3]], RADIO_KM)
    bat[v[0]] = random.randint(5, 100)
    est[v[0]] = random.choices(["libre", "en uso", "en mantenimiento"], [0.6, 0.3, 0.1])[0]

ruta = f"lago/telemetria/fecha={t0.date().isoformat()}/hora={t0.hour:02d}"
os.makedirs(ruta, exist_ok=True)
with open(f"{ruta}/mensajes.jsonl", "w", encoding="utf-8") as f:
    for m in range(MINUTOS_TELEMETRIA):
        ts = t0 + timedelta(minutes=m)
        for v in vehiculos:
            vid = v[0]
            if est[vid] != "en mantenimiento" and random.random() < 0.05:
                est[vid] = "libre" if est[vid] == "en uso" else "en uso"
            if est[vid] == "en uso":
                lat, lon = pos[vid]
                pos[vid] = (round(lat + random.uniform(-0.002, 0.002), 6),
                            round(lon + random.uniform(-0.002, 0.002), 6))
                bat[vid] = max(0, bat[vid] - random.randint(0, 1))
            f.write(json.dumps({"vehiculo_id": vid, "ts": iso(ts), "lat": pos[vid][0],
                                "lon": pos[vid][1], "bateria_pct": bat[vid],
                                "estado": est[vid]}) + "\n")

print(f"vehiculos={len(vehiculos)} usuarios={len(usuarios)} alquileres={len(alquileres)} "
      f"contratos={len(contratos)} valoraciones={len(valoraciones)} incidencias={len(incidencias)} "
      f"telemetria={len(vehiculos) * MINUTOS_TELEMETRIA}")
