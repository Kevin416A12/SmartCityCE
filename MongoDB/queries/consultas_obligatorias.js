
// SmartCityCE - MongoDB
// Consultas obligatorias (Issue #18)
// Ejecutar en la base smartcityce.
// UMBRAL_CRITICO = 10 es ilustrativo, no una alerta almacenada.

const UMBRAL_CRITICO = 10;

// 1. Lecturas de un sensor específico
print("\n--- 1. Lecturas de un sensor específico ---");
db.lecturas.find({
  id_sensor: "Panther_parking_Lorriane"
}).forEach(printjson);

// 2. Lecturas en un rango de fechas
print("\n--- 2. Lecturas en un rango de fechas ---");
db.lecturas.find({
  fecha_hora: {
    $gte: ISODate("2016-01-01T00:00:00.000Z"),
    $lt: ISODate("2016-01-02T00:00:00.000Z")
  }
}).forEach(printjson);

// 3. Valores máximos y mínimos registrados
print("\n--- 3. Valores máximos y mínimos registrados ---");
db.lecturas.aggregate([
  {
    $group: {
      _id: null,
      valor_maximo: { $max: "$medicion.valor" },
      valor_minimo: { $min: "$medicion.valor" },
      cantidad: { $sum: 1 }
    }
  },
  {
    $project: {
      _id: 0,
      valor_maximo: 1,
      valor_minimo: 1,
      cantidad: 1
    }
  }
]).forEach(printjson);

// 4. Eventos críticos detectados
// Aproximación mediante umbral
print("\n--- 4. Eventos críticos detectados ---");
db.lecturas.find({
  "medicion.valor": { $gte: UMBRAL_CRITICO }
}).sort({
  "medicion.valor": -1
}).forEach(printjson);

// 5. Alertas emitidas por zona geográfica
// Aproximación mediante umbral
print("\n--- 5. Alertas emitidas por zona geográfica ---");
db.lecturas.aggregate([
  {
    $match: {
      "medicion.valor": { $gte: UMBRAL_CRITICO }
    }
  },
  {
    $group: {
      _id: "$ubicacion.zona",
      cantidad_mediciones: { $sum: 1 },
      valor_maximo: { $max: "$medicion.valor" }
    }
  },
  {
    $sort: {
      cantidad_mediciones: -1
    }
  }
]).forEach(printjson);

// 6. Promedio de mediciones por zona
print("\n--- 6. Promedio de mediciones por zona ---");
db.lecturas.aggregate([
  {
    $group: {
      _id: "$ubicacion.zona",
      promedio: { $avg: "$medicion.valor" },
      cantidad: { $sum: 1 }
    }
  },
  {
    $sort: {
      promedio: -1
    }
  }
]).forEach(printjson);

// 7. Promedio por tipo de sensor
print("\n--- 7. Promedio por tipo de sensor ---");
db.lecturas.aggregate([
  {
    $group: {
      _id: "$sensor.tipo",
      promedio: { $avg: "$medicion.valor" },
      cantidad: { $sum: 1 }
    }
  },
  {
    $sort: {
      promedio: -1
    }
  }
]).forEach(printjson);

// 8. Incidentes registrados por categoría
// Aproximación mediante umbral
print("\n--- 8. Incidentes registrados por categoría ---");
db.lecturas.aggregate([
  {
    $match: {
      "medicion.valor": { $gte: UMBRAL_CRITICO }
    }
  },
  {
    $group: {
      _id: "$sensor.categoria",
      cantidad: { $sum: 1 },
      valor_maximo: { $max: "$medicion.valor" }
    }
  },
  {
    $sort: {
      cantidad: -1
    }
  }
]).forEach(printjson);

// 9. Consulta utilizando agregaciones
// Resumen por zona y tipo de sensor
print("\n--- 9. Consulta utilizando agregaciones ---");
db.lecturas.aggregate([
  {
    $group: {
      _id: {
        zona: "$ubicacion.zona",
        tipo: "$sensor.tipo"
      },
      promedio: { $avg: "$medicion.valor" },
      minimo: { $min: "$medicion.valor" },
      maximo: { $max: "$medicion.valor" },
      cantidad: { $sum: 1 }
    }
  },
  {
    $sort: {
      "_id.zona": 1,
      "_id.tipo": 1
    }
  }
]).forEach(printjson);

// 10. Consulta utilizando filtros múltiples
print("\n--- 10. Consulta utilizando filtros múltiples ---");
db.lecturas.find({
  "ubicacion.zona": "Panther",
  "sensor.tipo": "energia",
  "medicion.valor": { $gte: 0 }
}).sort({
  fecha_hora: 1
}).forEach(printjson);

// FIN DE LAS CONSULTAS