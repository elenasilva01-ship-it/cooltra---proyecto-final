// =============================================================================
// Sección 3 · Modelo de documentos (MongoDB Atlas)
// Validadores $jsonSchema, índices justificados con explain y dos pipelines.
//
// Requisito: colecciones ya cargadas con mongoimport (ver ejecutar.sh):
//   valoraciones, incidencias (etiquetadas) y estado_actual.
//
// Dos formas de usarlo:
//   1) Entero:   mongosh "<cadena de conexión de Atlas>/cooltra" Mongo/08_mongodb_seccion3.js
//   2) Por bloques: abrir mongosh conectado a Atlas, `use cooltra` y pegar cada
//      BLOQUE por separado (cada bloque = una captura para la memoria).
// Se usa `var` en lugar de `const` para poder pegar un bloque dos veces.
// =============================================================================


// -----------------------------------------------------------------------------
// BLOQUE 0 · Conexión, datos cargados y función auxiliar para resumir explain
// -----------------------------------------------------------------------------
print("Servidor:", db.getMongo()._uri.replace(/\/\/[^@]*@/, "//***@"));
print("Base de datos:", db.getName());
["valoraciones", "incidencias", "estado_actual"].forEach(function (c) {
  print(c.padEnd(14), db.getCollection(c).countDocuments(), "documentos");
});

// Resume un explain("executionStats"): etapas del plan, documentos y claves
// examinados, documentos devueltos y tiempo. Sirve para la salida de find() y
// de aggregate() (incluida la subconsulta de $unionWith).
function resumenExplain(exp) {
  var filas = [];
  function etapas(plan, out) {
    if (!plan || typeof plan !== "object") return out;
    if (plan.stage) out.push(plan.stage + (plan.indexName ? "(" + plan.indexName + ")" : ""));
    ["inputStage", "queryPlan"].forEach(function (k) { if (plan[k]) etapas(plan[k], out); });
    (plan.inputStages || []).forEach(function (p) { etapas(p, out); });
    return out;
  }
  function recorrer(o, coleccion) {
    if (!o || typeof o !== "object") return;
    if (o.executionStats && o.queryPlanner) {
      var es = o.executionStats;
      filas.push({
        coleccion: (o.queryPlanner.namespace || coleccion || "").split(".").pop(),
        plan: etapas(o.queryPlanner.winningPlan, []).join(" <- "),
        devueltos: es.nReturned,
        claves_examinadas: es.totalKeysExamined,
        docs_examinados: es.totalDocsExamined,
        ms: es.executionTimeMillis
      });
    }
    Object.keys(o).forEach(function (k) {
      if (k !== "executionStats" && k !== "queryPlanner") recorrer(o[k], coleccion);
    });
  }
  recorrer(exp);
  filas.forEach(function (f) { printjson(f); });
}


// -----------------------------------------------------------------------------
// BLOQUE 1 · Validador de valoraciones
// Se valida el núcleo que necesitan las consultas (claves, fecha, nota) y se
// deja abierto el resto: `texto` es opcional (solo lo trae el 40 %).
// alquiler_id es una REFERENCIA a alquileres de PostgreSQL, no un embebido:
// la valoración llega después del viaje y por otro canal (la app).
// -----------------------------------------------------------------------------
var esquemaValoraciones = {
  $jsonSchema: {
    bsonType: "object",
    title: "Valoración de un alquiler de motosharing",
    required: ["valoracion_id", "alquiler_id", "vehiculo_id", "fecha", "valoracion"],
    properties: {
      valoracion_id: { bsonType: "string", pattern: "^VAL-[0-9]{6}$" },
      alquiler_id:   { bsonType: ["int", "long"], minimum: 1,
                       description: "referencia a alquileres.alquiler_id (PostgreSQL)" },
      vehiculo_id:   { bsonType: "string", pattern: "^(MAD|BCN|VLC)-[0-9]{4}$" },
      fecha:         { bsonType: "string", pattern: "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$" },
      valoracion:    { bsonType: ["int", "long"], minimum: 1, maximum: 5 },
      texto:         { bsonType: "string", maxLength: 500 }
    }
  }
};
// collMod necesita un usuario con rol "Atlas admin" (readWrite no basta).
db.runCommand({ collMod: "valoraciones", validator: esquemaValoraciones,
                validationLevel: "strict", validationAction: "error" });
print("valoraciones que NO cumplen el esquema:",
      db.valoraciones.countDocuments({ $nor: [esquemaValoraciones] }));


// -----------------------------------------------------------------------------
// BLOQUE 2 · Validador de incidencias
// Obligatorio: identificador, vehículo, fecha, texto y la etiqueta calculada.
// Opcionales (cada uno aparece solo en parte de los documentos): categoria,
// fotos, coordenadas, bateria_pct y respuesta_soporte. Las incidencias no
// llevan nota: la puntuación vive solo en la colección valoraciones.
// oneOf: una incidencia viene de un alquiler (B2C) O de un contrato de flota
// (B2B), nunca de los dos ni de ninguno.
// -----------------------------------------------------------------------------
var esquemaIncidencias = {
  $jsonSchema: {
    bsonType: "object",
    title: "Incidencia enviada desde la app",
    required: ["incidencia_id", "vehiculo_id", "fecha", "texto", "etiqueta"],
    oneOf: [ { required: ["alquiler_id"], not: { required: ["contrato_id"] } },
             { required: ["contrato_id"], not: { required: ["alquiler_id"] } } ],
    properties: {
      incidencia_id: { bsonType: "string", pattern: "^INC-[0-9]{5}$" },
      alquiler_id:   { bsonType: ["int", "long"], minimum: 1 },
      contrato_id:   { bsonType: ["int", "long"], minimum: 1 },
      vehiculo_id:   { bsonType: "string", pattern: "^(MAD|BCN|VLC)-[0-9]{4}$" },
      fecha:         { bsonType: "string", pattern: "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}$" },
      texto:         { bsonType: "string", minLength: 1, maxLength: 1000 },
      etiqueta:      { enum: ["bateria", "averia", "otra"] },
      categoria:     { enum: ["bateria", "averia", "otra"] },
      fotos:         { bsonType: "array", minItems: 1, items: { bsonType: "string" } },
      coordenadas:   { bsonType: "object", required: ["lat", "lon"],
                       properties: { lat: { bsonType: "double", minimum: -90,  maximum: 90 },
                                     lon: { bsonType: "double", minimum: -180, maximum: 180 } } },
      bateria_pct:   { bsonType: ["int", "long"], minimum: 0, maximum: 100 },
      respuesta_soporte: { bsonType: "string" }
    }
  }
};
db.runCommand({ collMod: "incidencias", validator: esquemaIncidencias,
                validationLevel: "strict", validationAction: "error" });
print("incidencias que NO cumplen el esquema:",
      db.incidencias.countDocuments({ $nor: [esquemaIncidencias] }));


// -----------------------------------------------------------------------------
// BLOQUE 3 · Prueba del validador: tres documentos mal formados
// Ninguno se inserta; se muestra el motivo del rechazo.
// -----------------------------------------------------------------------------
// Traduce el detalle del error de validación a una lista corta de reglas.
function motivos(e) {
  var reglas = (((e.errInfo || {}).details || {}).schemaRulesNotSatisfied) || [];
  return reglas.map(function (r) {
    if (r.operatorName === "required") return "falta " + r.missingProperties.join(", ");
    if (r.operatorName === "properties")
      return r.propertiesNotSatisfied.map(function (p) {
        return p.propertyName + " incumple " + p.details.map(function (d) {
          return d.operatorName + (d.specifiedAs ? " " + JSON.stringify(d.specifiedAs[d.operatorName]) : "");
        }).join(", ");
      }).join("; ");
    if (r.operatorName === "oneOf") return "oneOf: debe tener alquiler_id O contrato_id, no los dos";
    return r.operatorName;
  }).join(" | ");
}
function probar(coleccion, descripcion, doc) {
  try {
    db.getCollection(coleccion).insertOne(doc);
    print("ACEPTADO (no debería):", descripcion);
  } catch (e) {
    print("RECHAZADO ·", descripcion);
    print("   ", e.message, "->", motivos(e));
  }
}
probar("valoraciones", "nota 7 sobre 5",
       { valoracion_id: "VAL-999999", alquiler_id: 1, vehiculo_id: "MAD-0001",
         fecha: "2026-10-31T10:00:00", valoracion: 7 });
probar("incidencias", "con alquiler_id y contrato_id a la vez",
       { incidencia_id: "INC-99999", alquiler_id: 1, contrato_id: 3, vehiculo_id: "MAD-0001",
         fecha: "2026-10-31T10:00:00", texto: "La moto no arranca", etiqueta: "averia" });
probar("incidencias", "sin etiqueta y con batería al 150 %",
       { incidencia_id: "INC-99998", alquiler_id: 1, vehiculo_id: "MAD-0001",
         fecha: "2026-10-31T10:00:00", texto: "Sin carga", bateria_pct: 150 });


// -----------------------------------------------------------------------------
// BLOQUE 4 · Pipeline 1 (pregunta g): motos libres a menos de 500 m del
// usuario con más del 30 % de batería. Necesita el índice 2dsphere.
// -----------------------------------------------------------------------------
db.estado_actual.createIndex({ posicion: "2dsphere" });

var usuario = { lat: 40.4168, lon: -3.7038 };   // ejemplo: Madrid, Puerta del Sol
var pipelineG = [
  { $geoNear: {
      near: { type: "Point", coordinates: [usuario.lon, usuario.lat] },   // GeoJSON: [lon, lat]
      distanceField: "distancia_m",
      maxDistance: 500,
      spherical: true,
      query: { linea: "sharing", estado: "libre", bateria_pct: { $gt: 30 } }
  } },
  { $project: { _id: 1, bateria_pct: 1, ts: 1, distancia_m: { $round: ["$distancia_m", 0] } } }
];
printjson(db.estado_actual.aggregate(pipelineG).toArray());


// -----------------------------------------------------------------------------
// BLOQUE 5 · explain del pipeline 1 y prueba sin el índice
// Con el índice: el plan usa GEO_NEAR_2DSPHERE y solo examina las motos
// cercanas. Sin él, $geoNear ni siquiera se puede ejecutar.
// -----------------------------------------------------------------------------
resumenExplain(db.estado_actual.explain("executionStats").aggregate(pipelineG));

db.estado_actual.dropIndex("posicion_2dsphere");
try {
  db.estado_actual.aggregate(pipelineG).toArray();
} catch (e) {
  print("Sin índice 2dsphere ->", e.message);
}
db.estado_actual.createIndex({ posicion: "2dsphere" });   // se vuelve a crear


// -----------------------------------------------------------------------------
// BLOQUE 6 · Pipeline 2 (parte documental de la pregunta f): valoraciones e
// incidencias de un vehículo, en una sola lista ordenada por fecha.
// Los alquileres del vehículo vienen de PostgreSQL y se juntan en 07_cruce.py.
// -----------------------------------------------------------------------------
var vehiculo = "MAD-0001";
var pipelineF = [
  { $match: { vehiculo_id: vehiculo } },
  { $project: { _id: 0, fecha: 1, tipo: { $literal: "valoracion" }, id: "$valoracion_id",
                alquiler_id: 1, detalle: { $concat: [{ $toString: "$valoracion" }, "/5"] } } },
  { $unionWith: {
      coll: "incidencias",
      pipeline: [
        { $match: { vehiculo_id: vehiculo } },
        { $project: { _id: 0, fecha: 1, tipo: { $literal: "incidencia" }, id: "$incidencia_id",
                      alquiler_id: 1, contrato_id: 1,
                      detalle: { $concat: ["$etiqueta", ": ", "$texto"] } } }
      ] } },
  { $sort: { fecha: 1 } }
];
var historial = db.valoraciones.aggregate(pipelineF).toArray();
historial.forEach(function (ev) {
  var origen = ev.alquiler_id ? "alquiler " + ev.alquiler_id : "contrato " + ev.contrato_id;
  print(ev.fecha, "|", ev.tipo.padEnd(10), "|", ev.id.padEnd(10), "|", origen.padEnd(14), "|", ev.detalle);
});
print(historial.length, "eventos del vehículo", vehiculo);


// -----------------------------------------------------------------------------
// BLOQUE 7 · explain del pipeline 2 SIN índice en vehiculo_id
// Cada $match recorre la colección entera (COLLSCAN).
// -----------------------------------------------------------------------------
["valoraciones", "incidencias"].forEach(function (c) {
  try { db.getCollection(c).dropIndex("vehiculo_id_1"); } catch (e) { /* no existía */ }
});
resumenExplain(db.valoraciones.explain("executionStats").aggregate(pipelineF));


// -----------------------------------------------------------------------------
// BLOQUE 8 · Índice en vehiculo_id y explain del pipeline 2 CON índice
// Pasa a IXSCAN: solo se leen los documentos del vehículo. Con la telemetría y
// el histórico de años de la versión real, esto es lo que mantiene la
// consulta de detalle en milisegundos.
// -----------------------------------------------------------------------------
db.valoraciones.createIndex({ vehiculo_id: 1 });
db.incidencias.createIndex({ vehiculo_id: 1 });
resumenExplain(db.valoraciones.explain("executionStats").aggregate(pipelineF));


// -----------------------------------------------------------------------------
// BLOQUE 9 (extra) · ¿Por qué incidencias en MongoDB? Cuántas traen cada
// campo opcional. Es la cifra que respalda la decisión 1 del foro.
// -----------------------------------------------------------------------------
var opcionales = ["categoria", "fotos", "coordenadas", "bateria_pct", "respuesta_soporte"];
var grupo = { _id: null, total: { $sum: 1 } };
opcionales.forEach(function (c) {
  grupo["con_" + c] = { $sum: { $cond: [{ $ne: [{ $type: "$" + c }, "missing"] }, 1, 0] } };
});
grupo.de_alquiler = { $sum: { $cond: [{ $ne: [{ $type: "$alquiler_id" }, "missing"] }, 1, 0] } };
grupo.de_contrato = { $sum: { $cond: [{ $ne: [{ $type: "$contrato_id" }, "missing"] }, 1, 0] } };
printjson(db.incidencias.aggregate([{ $group: grupo }, { $project: { _id: 0 } }]).toArray());
