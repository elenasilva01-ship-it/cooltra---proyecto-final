"""
Prototipo del lago desde cero y con un solo comando. Solo necesita Python con
los paquetes de requirements.txt: no hace falta PostgreSQL ni MongoDB.
Para el recorrido completo con las dos bases está ejecutar.py.
Uso:
  python prototipo.py             (pregunta f sobre MAD-0001)
  python prototipo.py BCN-0005    (pregunta f sobre otro vehículo)
"""
import os, shutil, subprocess, sys
 
os.chdir(os.path.dirname(os.path.abspath(__file__)))   # rutas relativas a la raíz del repo
vehiculo = sys.argv[1] if len(sys.argv) > 1 else "MAD-0001"
 
 
def ejecutar(script, *args, salida=None):
    """Lanza un script con el mismo Python; si se indica, guarda también su salida."""
    print(f"\n>>> {script} {' '.join(args)}".rstrip(), flush=True)
    proceso = subprocess.Popen([sys.executable, script, *args], stdout=subprocess.PIPE,
                               text=True, encoding="utf-8", env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    lineas = []
    for linea in proceso.stdout:
        print(linea, end="", flush=True)
        lineas.append(linea)
    if proceso.wait() != 0:
        sys.exit(f"Error en {script}")
    if salida:
        with open(salida, "w", encoding="utf-8") as f:
            f.writelines(lineas)
 
 
# empezamos con el lago vacío
for carpeta in ["datos", "lago", "resultados"]:
    shutil.rmtree(carpeta, ignore_errors=True)
os.makedirs("resultados")
 
# 1. Datos sintéticos (semilla fija) y errores típicos de los dispositivos
ejecutar("GeneradorDatos/01_generar_datos.py")
ejecutar("GeneradorDatos/01b_errores_telemetria.py")
 
# 2. Lago con DuckDB: bronze -> silver -> gold y las siete preguntas
ejecutar("Etapas/09_lago.py", vehiculo, salida="resultados/lago.txt")
# GRUPO_5
 
