"""
Conexión a MongoDB que comparten los scripts de la carpeta Mongo.
La dirección se lee de la variable de entorno MONGO_URI y nunca se escribe en
el repositorio. Si no se indica nada, se usa una base local llamada cooltra.
  Local:  MONGO_URI="mongodb://localhost:27017/cooltra"
  Atlas:  MONGO_URI="mongodb+srv://usuario:contraseña@cluster.xxxxx.mongodb.net/cooltra"
"""
import os, re
from pymongo import MongoClient

URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/cooltra")


def conectar():
    """Devuelve la base de datos de la URI (cooltra si la URI no nombra ninguna)."""
    cliente = MongoClient(URI)
    return cliente.get_default_database("cooltra")


def uri_sin_contrasena():
    """La URI con usuario y contraseña tapados, para poder enseñarla en una captura."""
    return re.sub(r"//[^@/]*@", "//***@", URI)
# GRUPO_5
