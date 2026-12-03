Cooltra - Grupo 05
Proyecto final BBDD: solución de datos para motosharing y flotas

Hemos elaborado un prototipo para Cooltra, compañía española de movilidad eléctrica urbana que combina el motosharing por minutos con el alquiler mensual de flotas. A través del uso de datos sintéticos, elaborados con IA, se ha dado respuesta a siete preguntas de negocio mezclando una base relacional, una documental y un lago de datos.

El negocio

Cooltra es una compañía española especializada en soluciones de movilidad eléctrica urbana. La actividad de la empresa combina el motosharing por minutos (B2C) en Madrid, Barcelona y Valencia con el alquiler mensual de flotas de vehículos para organizaciones (B2B).
En cuanto a los clientes, la base de usuarios integra tanto a particulares en desplazamientos urbanos cotidianos como a empresas, administraciones locales y cuerpos de seguridad. En el plano operativo, las tareas principales son la gestión del alquiler desde la app, el control de las flotas corporativas, la logística de recarga y mantenimiento de los vehículos y la resolución de incidencias.
Sobre los datos. Cooltra es una empresa real, pero los datos del proyecto no son suyos. Los registros se generan de forma sintética y el volumen es un supuesto del grupo. Ninguna cifra del repositorio refleja la actividad real de la empresa.


Fuentes de datos

a. Transaccional: base de datos relacional

Recoge los alquileres por minutos y los contratos mensuales de flota. El modelo se normaliza en tercera forma normal (3FN):

Tabla	Campos principales

`ciudades`	ciudad_id (PK), nombre
`usuarios`	usuario_id (PK), tipo_usuario (particular / profesional), fecha_alta
`vehiculos`	vehiculo_id (PK), matricula, modelo, ciudad_id (FK), linea (sharing / flota)
`alquileres`	alquiler_id (PK), usuario_id (FK), vehiculo_id (FK), inicio, fin, distancia_km, importe, estado
`clientes_flota`	cliente_id (PK), nombre, tipo (empresa / administración / cuerpo de seguridad)
`contratos`	contrato_id (PK), cliente_id (FK), fecha_inicio, fecha_fin, importe_mensual
`contrato_vehiculo`	contrato_id (FK), vehiculo_id (FK): qué vehículos entran en cada contrato

La duración del alquiler, la ciudad del alquiler y el número de vehículos de un contrato no se guardan: se obtienen de inicio y fin, de la ciudad del vehículo y de `contrato_vehiculo`, respectivamente. Así se evitan dependencias transitivas y datos repetidos.

b. Semiestructurada: documentos JSON

Valoraciones del viaje y reportes de incidencias que los usuarios envían desde la propia app, en JSON con campos variables. Ambos llevan siempre el identificador del vehículo y el del alquiler o del contrato, en el caso de las flotas, así que cada documento se puede cruzar con los datos transaccionales. Los campos opcionales cambian de un documento a otro: fotos, categoría elegida por el usuario, coordenadas, nivel de batería en el momento del aviso o respuesta del equipo de soporte.

Para detectar casos de "batería agotada" o "avería" en el texto libre se usan reglas de palabras clave sobre el texto normalizado (minúsculas y sin tildes). Si el usuario eligió una categoría en la app, se usa esa, y las reglas solo se aplican cuando falta. El resultado se guarda en un campo nuevo, `etiqueta`, para no repetir el análisis en cada consulta.

c. Telemetría de los vehículos: flujo continuo

Cada vehículo envía cada minuto un mensaje JSON con su identificador, la hora, la posición (latitud y longitud), el nivel de batería y su estado (libre, en uso o en mantenimiento). Los mensajes se guardan en bruto en el lago de datos, y el último estado de cada moto se mantiene aparte con un índice geoespacial para poder consultarlo en segundos.

Volumen de datos

Para el caso, se ha propuesto el siguiente supuesto del grupo: 6.000 motos en sharing (unas 2.000 por ciudad) y 2.000 vehículos en flotas de empresa, 2,5 alquileres por moto y día, una valoración por cada cinco viajes y una incidencia por cada cincuenta.

Fuente	                  Registros al día  	  Tamaño	    Al día	      Al año
Alquileres	                       15.000	       200 B      	3 MB	      1,1 GB
Contratos de flota	                < 50	       300 B	   < 0,1 MB	    < 0,01 GB
Valoraciones	                     3.000	        1 KB	      3 MB	       1,1 GB
Incidencias	                         300	        2 KB   	  0,6 MB	     0,2 GB
Telemetría(8.000 × 1.440)      11.520.000        150 B	    1,73 GB	      631 GB
Total                         	≈ 11,5 M		               ≈ 1,74 GB	 ≈ 633 GB

Los datos transaccionales y los documentos de usuarios suman unos 2,4 GB al año y caben sin problema en una base de datos relacional y una documental corrientes. La telemetría cambia la situación: llegan unos 133 mensajes por segundo sin pausa y se acumulan unos 630 GB al año. Lo consideramos un problema de Big Data moderado, más por velocidad y variedad que por volumen.

El prototipo trabaja a escala 1/20 de este supuesto, es decir, se trata de una versión reducida del supuesto: 400 vehículos en lugar de 8.000 y 22.500 alquileres en un mes de datos simulados.


Preguntas de negocio

Resumen

a. ¿Qué ciudad tiene mayor número de alquileres por minutos y cuál es su duración media?


b. ¿Qué perfil de cliente, particular o profesional, genera más ingresos por vehículo?


c. ¿Cómo evoluciona la demanda por franja horaria y día de la semana en cada ciudad?


Cruce de fuentes


d. ¿Qué ciudades con más valoraciones negativas e incidencias por batería agotada o avería tienen también un menor porcentaje de alquileres completados?


e. ¿Qué clientes de flota mensual registran más incidencias por vehículo contratado?


Detalle


f. ¿Cuál es el historial de alquileres, valoraciones e incidencias de un vehículo concreto, ordenado por fecha?
Respuesta en segundos


g. ¿Qué motos libres hay ahora mismo a menos de 500 metros del usuario y con más del 30 % de batería?


Requisitos

Python 3 con la librería `pandas`


PostgreSQL (comando `psql`)


MongoDB con `mongosh` y las MongoDB Database Tools (`mongoimport` y `mongoexport`)




Cómo ejecutarlo

El prototipo se lanza con un solo comando, que ejecuta todos los pasos en orden y deja las respuestas guardadas.

Antes de empezar: hay que tener instalados los requisitos de arriba y dos bases de datos disponibles, una PostgreSQL y una MongoDB (pueden ser locales o en la nube, con Neon y Atlas).

Para lanzarlo, desde la carpeta del proyecto:

PGDB=cooltra MONGO_URI="mongodb://localhost:27017/cooltra" ./ejecutar.sh

PGDB es el nombre de la base PostgreSQL y MONGO_URI es la dirección de MongoDB. Si usamos Neon y Atlas, se ponen aquí sus direcciones de conexión en lugar de las locales. Se escriben solo al ejecutar y nunca se guardan en el repositorio, para que no se publiquen contraseñas.

Qué hace el comando, paso a paso


Genera los datos sintéticos con 01_generar_datos.py. Usa una semilla fija, como repetir siempre la misma tirada de dados, así que salen siempre los mismos datos y los resultados se pueden repetir y comprobar.


Crea la base relacional y responde con SQL a las preguntas de resumen (a, b y c).


Prepara los documentos: etiqueta las incidencias, calcula el último estado de cada moto y lo carga todo en MongoDB.


Busca motos cercanas en MongoDB con el índice geoespacial (pregunta g).


Cruza las dos bases en el lago de datos para responder a las preguntas d, e y f.


Dónde quedan las respuestas



En la carpeta resultados/, con un archivo de texto por bloque de preguntas: a_b_c.txt, g.txt y d_e_f.txt.

Los datos generados no se suben a GitHub, porque se pueden volver a crear en cualquier momento con el script.

Quité las tablas y las líneas del bloque de código. El comando va con cuatro espacios delante, y así GitHub lo muestra como código sin necesidad de esas líneas. Al copiar el texto, comprueba que esos cuatro espacios se mantienen.




Qué hace cada archivo

       Archivo	                                                            Qué hace

       
"01_generar_datos.py"	   Genera los datos sintéticos: vehículos, usuarios, alquileres, contratos, valoraciones, incidencias y telemetría.


"02_relacional.sql"	                               Crea y carga el modelo relacional en 3FN en PostgreSQL.


"03_consultas_sql.sql"                             Responde a las preguntas a, b y c.


"04_etiquetar_incidencias.py"                     Etiqueta cada incidencia como batería, avería u otra.


"05_estado_actual.py"                            Calcula el último estado conocido de cada vehículo a partir de la telemetría.


"06_mongodb.js"	                                   Crea el índice geoespacial y responde a la pregunta g en MongoDB.


"07_cruce.py"                                      Cruza ambas bases para responder a las preguntas d, e y f.


"ejecutar.sh"	                                     Ejecuta todo el prototipo en orden con un solo comando.




Trabajo en equipo


El reparto del trabajo queda registrado en el historial de commits del repositorio. Cada miembro sube sus cambios desde su propia cuenta de GitHub y con mensajes que explican qué cambia.
