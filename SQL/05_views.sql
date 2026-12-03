
-- =====================================================
-- Vista: resumen de sensores.
-- Incluye informacion del sensor y un resumen de sus
-- lecturas electricas.
-- Los sensores sin lecturas tambien aparecen.
-- =====================================================

CREATE OR REPLACE VIEW public.vw_sensor_resumen AS
SELECT
    s.id_sensor,
    s.nombre AS nombre_sensor,
    cs.nombre_categoria AS tipo_sensor,

    o.nombre AS organismo_responsable,

    e.id_edificio,
    e.uso_principal,

    u.id_ubicacion,
    u.nombre_zona,

    s.fecha_instalacion,
    s.estado,

    COUNT(l.id_lectura) AS cantidad_lecturas,
    MAX(l.fecha_hora) AS ultima_actividad

FROM public.sensor AS s

INNER JOIN public.categoria_sensor AS cs
    ON cs.id_categoria = s.id_categoria

LEFT JOIN public.organismo_responsable AS o
    ON o.id_organismo = s.id_organismo

LEFT JOIN public.edificio AS e
    ON e.id_edificio = s.id_edificio

LEFT JOIN public.ubicacion AS u
    ON u.id_ubicacion = e.id_ubicacion

LEFT JOIN public.lectura_sql AS l
    ON l.id_sensor = s.id_sensor

GROUP BY
    s.id_sensor,
    s.nombre,
    cs.nombre_categoria,
    o.nombre,
    e.id_edificio,
    e.uso_principal,
    u.id_ubicacion,
    u.nombre_zona,
    s.fecha_instalacion,
    s.estado;

-- Documentar el proposito de la vista.
COMMENT ON VIEW public.vw_sensor_resumen IS
'Resumen de sensores con categoria, organismo, ubicacion,
estado y cantidad y fecha de la ultima lectura electrica';

-- Ejemplo de uso de la vista.
SELECT
    id_sensor,
    nombre_sensor,
    tipo_sensor,
    nombre_zona,
    estado,
    cantidad_lecturas,
    ultima_actividad
FROM public.vw_sensor_resumen
ORDER BY cantidad_lecturas DESC, nombre_sensor
LIMIT 50;

-- =====================================================
-- Vista: resumen diario de consumo por edificio.
--
-- Agrupa las lecturas electricas por edificio,
-- fecha y unidad de medida.
--
-- Permite consultar estadisticas diarias de consumo,
-- cantidad de lecturas y sensores participantes.
-- =====================================================

CREATE OR REPLACE VIEW public.vw_consumo_diario_edificio AS
SELECT
    e.id_edificio,
    e.uso_principal,
    l.fecha_hora::date AS fecha,
    l.unidad,

    COUNT(l.id_lectura) AS cantidad_lecturas,
    COUNT(DISTINCT s.id_sensor) AS cantidad_sensores,

    ROUND(SUM(l.valor), 4) AS consumo_total,
    ROUND(AVG(l.valor), 4) AS consumo_promedio,

    MIN(l.valor) AS valor_minimo,
    MAX(l.valor) AS valor_maximo

FROM public.lectura_sql AS l

INNER JOIN public.sensor AS s
    ON s.id_sensor = l.id_sensor

INNER JOIN public.edificio AS e
    ON e.id_edificio = s.id_edificio

GROUP BY
    e.id_edificio,
    e.uso_principal,
    l.fecha_hora::date,
    l.unidad;

COMMENT ON VIEW public.vw_consumo_diario_edificio IS
'Resumen diario de mediciones electricas por edificio,
incluyendo cantidad de lecturas, sensores y estadisticas
de consumo por unidad de medida';

-- Ejemplo de uso.
SELECT *
FROM public.vw_consumo_diario_edificio
WHERE fecha >= DATE '2016-01-01'
  AND fecha < DATE '2016-01-08'
ORDER BY fecha DESC, consumo_total DESC
LIMIT 50;
