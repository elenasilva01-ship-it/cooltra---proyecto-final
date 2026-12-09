// Pregunta g en mongosh, la versión con la que se hicieron las capturas de
// Atlas. ejecutar.sh usa la versión en Python (06_mongodb.py), que hace lo mismo.
// Antes hay que cargar las colecciones con Mongo/cargar_mongodb.py. Uso:
//   mongosh "<cadena de conexión>/cooltra" Mongo/06_mongodb.js
// Índice geoespacial sobre el último estado de cada vehículo
db.estado_actual.createIndex({ posicion: "2dsphere" });
// g. ¿Qué motos libres hay ahora mismo a menos de 500 metros del usuario y
//    con más del 30 % de batería?
const usuario = { lat: 40.4168, lon: -3.7038 };   // posición del usuario (ejemplo: Madrid centro)
const resultado = db.estado_actual.aggregate([
  { $geoNear: {
      near: { type: "Point", coordinates: [usuario.lon, usuario.lat] },
      distanceField: "distancia_m",
      maxDistance: 500,
      spherical: true,
      query: { linea: "sharing", estado: "libre", bateria_pct: { $gt: 30 } }
  } },
  { $project: { _id: 1, bateria_pct: 1, ts: 1, distancia_m: { $round: ["$distancia_m", 0] } } }
]).toArray();
printjson(resultado);
// GRUPO_5
