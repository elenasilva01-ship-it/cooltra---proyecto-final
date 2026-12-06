"""
Preguntas que cruzan la base relacional con la documental (d, e) y detalle de
un vehículo (f). Se ejecutan sobre las exportaciones de ambas bases que
ejecutar.sh deja en el lago (lago/exportaciones/): tablas de PostgreSQL en CSV
y colecciones de MongoDB en JSON.
Uso: python3 07_cruce.py [vehiculo_id para la pregunta f]
"""
import sys
import pandas as pd
pd.set_option("display.width", 200)
pd.set_option("display.max_rows", 200)
EXP = "lago/exportaciones"
ciudades = pd.read_csv(f"{EXP}/ciudades.csv")
vehiculos = pd.read_csv(f"{EXP}/vehiculos.csv")
alquileres = pd.read_csv(f"{EXP}/alquileres.csv")
clientes = pd.read_csv(f"{EXP}/clientes_flota.csv")
contratos = pd.read_csv(f"{EXP}/contratos.csv")
contrato_vehiculo = pd.read_csv(f"{EXP}/contrato_vehiculo.csv")
valoraciones = pd.read_json(f"{EXP}/valoraciones.json")
incidencias = pd.read_json(f"{EXP}/incidencias.json")
ciudad_vehiculo = vehiculos.merge(ciudades, on="ciudad_id")[["vehiculo_id", "nombre"]] \
                           .rename(columns={"nombre": "ciudad"})
# ---------------------------------------------------------------------------
# d. ¿Qué ciudades con más valoraciones negativas e incidencias por batería
#    agotada o avería tienen también un menor porcentaje de alquileres
#    completados?
#    Valoración negativa = 1 o 2 sobre 5. Solo cuentan las incidencias de
#    alquileres (las que llevan alquiler_id). Para comparar ciudades con
#    distinto volumen se dan también por cada 1.000 alquileres.
# ---------------------------------------------------------------------------
alq = alquileres.merge(ciudad_vehiculo, on="vehiculo_id")
d = alq.groupby("ciudad").agg(alquileres=("alquiler_id", "size"),
                              completados=("estado", lambda s: (s == "completado").sum()))
d["pct_completados"] = (100 * d["completados"] / d["alquileres"]).round(1)
neg = valoraciones[valoraciones["valoracion"] <= 2].merge(ciudad_vehiculo, on="vehiculo_id")
d["valoraciones_negativas"] = neg.groupby("ciudad").size()
inc_alq = incidencias[incidencias["alquiler_id"].notna()
                      & incidencias["etiqueta"].isin(["bateria", "averia"])]
inc_alq = inc_alq.merge(ciudad_vehiculo, on="vehiculo_id")
d["incidencias_bateria_averia"] = inc_alq.groupby("ciudad").size()
d = d.fillna(0)
d["negativas_x1000"] = (1000 * d["valoraciones_negativas"] / d["alquileres"]).round(1)
d["incidencias_x1000"] = (1000 * d["incidencias_bateria_averia"] / d["alquileres"]).round(1)
d = d.sort_values(["negativas_x1000", "incidencias_x1000"], ascending=False)
print("d. Ciudades: valoraciones negativas, incidencias de batería/avería y % completados")
print(d.drop(columns="completados").to_string(), "\n")
# ---------------------------------------------------------------------------
# e. ¿Qué clientes de flota mensual registran más incidencias por vehículo
#    contratado?
# ---------------------------------------------------------------------------
# GRUPO_5
inc_flota = incidencias[incidencias["contrato_id"].notna()].copy()
inc_flota["contrato_id"] = inc_flota["contrato_id"].astype(int)
inc_cliente = inc_flota.merge(contratos, on="contrato_id").groupby("cliente_id").size()
veh_cliente = contrato_vehiculo.merge(contratos, on="contrato_id") \
                               .groupby("cliente_id")["vehiculo_id"].nunique()
e = clientes.set_index("cliente_id")[["nombre", "tipo"]]
e["vehiculos_contratados"] = veh_cliente
e["incidencias"] = inc_cliente
e = e.fillna({"incidencias": 0, "vehiculos_contratados": 0})
e["incidencias_por_vehiculo"] = (e["incidencias"] / e["vehiculos_contratados"]).round(2)
e = e.sort_values("incidencias_por_vehiculo", ascending=False)
print("e. Clientes de flota por incidencias por vehículo contratado")
print(e.to_string(), "\n")
# ---------------------------------------------------------------------------
# f. Historial de alquileres, valoraciones e incidencias de un vehículo,
#    ordenado por fecha.
# ---------------------------------------------------------------------------
vid = sys.argv[1] if len(sys.argv) > 1 else "MAD-0001"
h_alq = alquileres[alquileres["vehiculo_id"] == vid].assign(
    fecha=lambda x: x["inicio"], tipo="alquiler", id=lambda x: x["alquiler_id"].astype(str),
    detalle=lambda x: x["estado"] + ", " + x["importe"].map("{:.2f} €".format))
h_val = valoraciones[valoraciones["vehiculo_id"] == vid].assign(
    tipo="valoracion", id=lambda x: x["valoracion_id"],
    detalle=lambda x: x["valoracion"].astype(str) + "/5")
h_inc = incidencias[incidencias["vehiculo_id"] == vid].assign(
    tipo="incidencia", id=lambda x: x["incidencia_id"],
    detalle=lambda x: x["etiqueta"] + ": " + x["texto"])
cols = ["fecha", "tipo", "id", "detalle"]
f = pd.concat([h_alq[cols], h_val[cols], h_inc[cols]])
f["fecha"] = pd.to_datetime(f["fecha"], format="ISO8601")
f = f.sort_values(["fecha", "tipo"]).reset_index(drop=True)
print(f"f. Historial del vehículo {vid} ({len(f)} eventos)")
print(f.to_string())
