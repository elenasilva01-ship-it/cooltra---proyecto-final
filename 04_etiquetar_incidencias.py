"""
Añade el campo `etiqueta` a cada incidencia antes de cargarla en MongoDB,
para no repetir el análisis del texto en cada consulta.
- Si el usuario eligió una categoría en la app, se usa esa.
- Si falta, se aplican reglas de palabras clave sobre el texto normalizado
  (minúsculas y sin tildes). Se comprueba primero batería y después avería.
- Si no coincide ninguna regla, la etiqueta es "otra".
Uso: python3 04_etiquetar_incidencias.py
Entrada: datos/incidencias.json   Salida: datos/incidencias_etiquetadas.json
"""
import json, re, unicodedata
REGLAS = {
    "bateria": ["bateria", "sin carga", "descargada", "se apago", "autonomia"],
    "averia": ["averia", "no arranca", "rota", "freno", "pinchazo", "rueda"],
}
PATRONES = {etq: re.compile(r"\b(" + "|".join(map(re.escape, pals)) + r")\b")
            for etq, pals in REGLAS.items()}
def normalizar(texto):
    sin_tildes = unicodedata.normalize("NFD", texto)
    sin_tildes = "".join(c for c in sin_tildes if unicodedata.category(c) != "Mn")
    return sin_tildes.lower()
def etiquetar(doc):
    if doc.get("categoria"):
        return doc["categoria"]
    texto = normalizar(doc.get("texto", ""))
    for etq, patron in PATRONES.items():
        if patron.search(texto):
            return etq
    return "otra"
if __name__ == "__main__":
    with open("datos/incidencias.json", encoding="utf-8") as f:
        docs = json.load(f)
    for d in docs:
        d["etiqueta"] = etiquetar(d)
    with open("datos/incidencias_etiquetadas.json", "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False, indent=1)
    from collections import Counter
    print(Counter(d["etiqueta"] for d in docs))
# GRUPO_5
