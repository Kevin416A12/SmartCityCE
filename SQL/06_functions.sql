
-- =====================================================
-- Funcion: fn_sensores_por_ubicacion
-- Parametro: id de la ubicacion deseada.
--
-- Devuelve los sensores asociados a edificios de esa
-- ubicacion. Los sensores sin edificio asignado no
-- pueden asociarse a una ubicacion mediante el esquema
-- actual.
-- =====================================================

CREATE OR REPLACE FUNCTION public.fn_sensores_por_ubicacion(
    p_id_ubicacion INTEGER
)
RETURNS TABLE (
    id_sensor INTEGER,
    nombre_sensor VARCHAR(150),
    tipo_sensor VARCHAR(100),
    organismo_responsable VARCHAR(150),
    id_edificio VARCHAR(100),
    nombre_zona VARCHAR(100),
    estado VARCHAR(20),
    fecha_instalacion DATE
)
LANGUAGE sql
STABLE
AS $func$
    SELECT
        s.id_sensor,
        s.nombre,
        cs.nombre_categoria,
        o.nombre,
        e.id_edificio,
        u.nombre_zona,
        s.estado,
        s.fecha_instalacion
    FROM public.sensor AS s

    INNER JOIN public.categoria_sensor AS cs
        ON cs.id_categoria = s.id_categoria

    LEFT JOIN public.organismo_responsable AS o
        ON o.id_organismo = s.id_organismo

    INNER JOIN public.edificio AS e
        ON e.id_edificio = s.id_edificio

    INNER JOIN public.ubicacion AS u
        ON u.id_ubicacion = e.id_ubicacion

    WHERE u.id_ubicacion = p_id_ubicacion

    ORDER BY s.nombre;
$func$;

COMMENT ON FUNCTION public.fn_sensores_por_ubicacion(INTEGER) IS
'Devuelve los sensores asignados a edificios de una ubicacion';

-- Ejemplo de uso: se selecciona una ubicacion que tenga
-- al menos un sensor asociado a un edificio.
SELECT *
FROM public.fn_sensores_por_ubicacion(
    (
        SELECT u.id_ubicacion
        FROM public.ubicacion AS u
        INNER JOIN public.edificio AS e
            ON e.id_ubicacion = u.id_ubicacion
        INNER JOIN public.sensor AS s
            ON s.id_edificio = e.id_edificio
        ORDER BY u.id_ubicacion
        LIMIT 1
    )
);

-- =====================================================
-- Funcion: fn_resumen_consumo_edificio
--
-- Parametros:
--   p_id_edificio: identificador del edificio.
--   p_fecha_inicio: inicio del periodo.
--   p_fecha_fin: final del periodo (exclusivo).
--
-- Devuelve estadisticas de consumo por sensor y unidad.
-- =====================================================

CREATE OR REPLACE FUNCTION public.fn_resumen_consumo_edificio(
    p_id_edificio VARCHAR(100),
    p_fecha_inicio TIMESTAMP,
    p_fecha_fin TIMESTAMP
)
RETURNS TABLE (
    id_sensor INTEGER,
    nombre_sensor VARCHAR(150),
    unidad VARCHAR(20),
    cantidad_lecturas BIGINT,
    consumo_total NUMERIC,
    promedio NUMERIC,
    valor_minimo NUMERIC,
    valor_maximo NUMERIC
)
LANGUAGE plpgsql
STABLE
AS $func$
BEGIN

    IF p_id_edificio IS NULL OR BTRIM(p_id_edificio) = '' THEN
        RAISE EXCEPTION 'El identificador del edificio es obligatorio';
    END IF;

    IF p_fecha_inicio IS NULL OR p_fecha_fin IS NULL THEN
        RAISE EXCEPTION 'Las fechas del periodo son obligatorias';
    END IF;

    IF p_fecha_inicio >= p_fecha_fin THEN
        RAISE EXCEPTION 'La fecha inicial debe ser anterior a la final';
    END IF;

    RETURN QUERY

    SELECT
        s.id_sensor,
        s.nombre,
        l.unidad,

        COUNT(l.id_lectura),
        SUM(l.valor),
        ROUND(AVG(l.valor), 4),
        MIN(l.valor),
        MAX(l.valor)

    FROM public.lectura_sql AS l

    INNER JOIN public.sensor AS s
        ON s.id_sensor = l.id_sensor

    WHERE s.id_edificio = p_id_edificio
      AND l.fecha_hora >= p_fecha_inicio
      AND l.fecha_hora < p_fecha_fin

    GROUP BY
        s.id_sensor,
        s.nombre,
        l.unidad

    ORDER BY
        s.nombre,
        l.unidad;

END;
$func$;

COMMENT ON FUNCTION public.fn_resumen_consumo_edificio(
    VARCHAR, TIMESTAMP, TIMESTAMP
) IS
'Calcula estadisticas de consumo electrico por sensor
para un edificio y un intervalo temporal determinado';

-- Ejemplo de uso.
SELECT *
FROM public.fn_resumen_consumo_edificio(
    (
        SELECT s.id_edificio
        FROM public.sensor AS s
        INNER JOIN public.lectura_sql AS l
            ON l.id_sensor = s.id_sensor
        WHERE s.id_edificio IS NOT NULL
          AND l.fecha_hora >= TIMESTAMP '2016-01-01 00:00:00'
          AND l.fecha_hora < TIMESTAMP '2016-01-08 00:00:00'
        ORDER BY s.id_edificio
        LIMIT 1
    ),
    TIMESTAMP '2016-01-01 00:00:00',
    TIMESTAMP '2016-01-08 00:00:00'
);
