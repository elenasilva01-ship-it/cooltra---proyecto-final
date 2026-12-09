"""
Recorrido completo desde un lago vacío, con un solo comando: PostgreSQL,
MongoDB y el lago. Necesita los paquetes de requirements.txt y el cliente psql.
Las bases se indican con dos variables de entorno, que nunca se guardan en el
repositorio (con Neon y Atlas, sus cadenas de conexión):
  PGDB       base PostgreSQL           (por defecto: cooltra)
  MONGO_URI  dirección de MongoDB      (por defecto: mongodb://localhost:27017/cooltra)
Uso:
  Bash:        PGDB="..." MONGO_URI="..." python3 ejecutar.py
  PowerShell:  $env:PGDB="..."; $env:MONGO_URI="..."; py ejecutar.py
"""
import json, os, shutil, subprocess, sys
from pymongo import MongoClient
 
os.chdir(os.path.dirname(os.path.abspath(__file__)))   # rutas relativas a la raíz del repo
os.environ.setdefault("PGDB", "cooltra")
os.environ.setdefault("MONGO_URI", "mongodb://localhost:27017/cooltra")
os.environ["PYTHONIOENCODING"] = "utf-8"
PGDB = os.environ["PGDB"]
if shutil.which("psql") is None:
    sys.exit("No se encuentra psql: instala el cliente de PostgreSQL (Command Line Tools).")
 
 
def ejecutar(orden, salida=None):
    """Lanza una orden, la muestra en pantalla y, si se indica, guarda la salida."""
    print(f"\n>>> {' '.join(orden)}".replace(sys.executable, "python"), flush=True)
    proceso = subprocess.Popen(orden, stdout=subprocess.PIPE, text=True, encoding="utf-8")
    lineas = []
    for linea in proceso.stdout:
        print(linea, end="", flush=True)
        lineas.append(linea)
    if proceso.wait() != 0:
        sys.exit(f"Error en: {' '.join(orden)}")
    if salida:
        with open(salida, "w", encoding="utf-8") as f:
            f.writelines(lineas)
 
 
def python(script, *args, salida=None):
    ejecutar([sys.executable, script, *args], salida)
 
 
def psql(*args, salida=None):
    ejecutar(["psql", "-d", PGDB, "-v", "ON_ERROR_STOP=1", *args], salida)
 
 
for carpeta in ["datos", "lago", "resultados"]:
    shutil.rmtree(carpeta, ignore_errors=True)
os.makedirs("lago/exportaciones")
os.makedirs("resultados")
 
# 1. Datos sintéticos (tablas, documentos y telemetría en bruto en el lago)
python("GeneradorDatos/01_generar_datos.py")
python("GeneradorDatos/01b_errores_telemetria.py")
 
# 2. Base relacional y preguntas a, b, c
psql("-q", "-f", "Etapas/02_relacional.sql")
psql("-f", "Etapas/03_consultas_sql.sql", salida="resultados/a_b_c.txt")
 
# 3. Base documental: etiquetado, último estado de cada vehículo, carga y pregunta g
python("Mongo/04_etiquetar_incidencias.py")
python("Mongo/05_estado_actual.py")
python("Mongo/06_mongodb.py", salida="resultados/g.txt")
 
# 4. Sección 3: validadores $jsonSchema, pipelines g y f con explain e índices
python("Mongo/08_mongodb_seccion3.py", salida="resultados/mongodb_seccion3.txt")
 
# 5. Exportar ambas bases al lago y responder d, e, f
for tabla in ["ciudades", "vehiculos", "alquileres", "clientes_flota", "contratos", "contrato_vehiculo"]:
    psql("-c", f"\\copy {tabla} TO 'lago/exportaciones/{tabla}.csv' CSV HEADER")
db = MongoClient(os.environ["MONGO_URI"]).get_default_database("cooltra")
for coleccion in ["valoraciones", "incidencias"]:
    docs = list(db[coleccion].find({}, {"_id": 0}))
    with open(f"lago/exportaciones/{coleccion}.json", "w", encoding="utf-8") as f:
        json.dump(docs, f, ensure_ascii=False)
    print(f"{coleccion:<14} {len(docs):>6} documentos exportados al lago")
python("Etapas/07_cruce.py", "MAD-0001", salida="resultados/d_e_f.txt")
 
# 6. Lago con DuckDB (bronze, silver y gold) y las siete preguntas otra vez, desde el lago
python("Etapas/09_lago.py", "MAD-0001", salida="resultados/lago.txt")
# GRUPO_5
 
