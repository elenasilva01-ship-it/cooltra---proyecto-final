-- Preguntas de resumen (a, b, c) sobre la base relacional.
--   psql -d cooltra -f 03_consultas_sql.sql
-- La duración y la ciudad del alquiler no se guardan: salen de inicio/fin y
-- de la ciudad del vehículo.
-- -------------------------------------------------------------------
-- Consulta 1 · Pregunta a: ¿qué ciudad tiene más alquileres por minutos
-- y cuál es su duración media?
--   INNER JOIN  alquileres -> vehiculos -> ciudades (la ciudad del alquiler
--               no se guarda: sale de la ciudad del vehículo, 3FN)
--   Agregación  COUNT y AVG con FILTER (los cancelados duran 0 min y no
--               cuentan para la duración media)
--   CTE         por_ciudad agrega una vez; la consulta final solo ordena
--   Ventana     RANK() da el puesto y SUM() OVER () el % sobre el total
-- -------------------------------------------------------------------
WITH por_ciudad AS (
    SELECT c.nombre AS ciudad,
           COUNT(*) AS alquileres,
           ROUND(AVG(EXTRACT(EPOCH FROM (a.fin - a.inicio)) / 60)
                 FILTER (WHERE a.estado <> 'cancelado'), 1) AS duracion_media_min
    FROM alquileres a
    INNER JOIN vehiculos v ON v.vehiculo_id = a.vehiculo_id
    INNER JOIN ciudades  c ON c.ciudad_id   = v.ciudad_id
    GROUP BY c.nombre
)
SELECT RANK() OVER (ORDER BY alquileres DESC)                    AS puesto,
       ciudad,
       alquileres,
       ROUND(100.0 * alquileres / SUM(alquileres) OVER (), 1)   AS pct_del_total,
       duracion_media_min
FROM por_ciudad
ORDER BY puesto;

-- -------------------------------------------------------------------
-- Consulta 2 · Pregunta b: ¿qué perfil de cliente, particular o
-- profesional, genera más ingresos por vehículo?
--   LEFT JOIN   usuarios -> alquileres: los usuarios que no han alquilado
--               en el periodo también cuentan en "usuarios" (con INNER JOIN
--               desaparecerían)
--   Agregación  SUM de importes, COUNT y COUNT DISTINCT de vehículos
--   CTE         por_perfil agrega por tipo de usuario
--   Ventana     SUM() OVER () para el % de los ingresos totales
--   Ingresos por vehículo = ingresos del perfil / vehículos distintos que
--   ha usado (definición del grupo)
-- -------------------------------------------------------------------
WITH por_perfil AS (
    SELECT u.tipo_usuario,
           COUNT(DISTINCT u.usuario_id)  AS usuarios,
           COUNT(a.alquiler_id)          AS alquileres,
           COALESCE(SUM(a.importe), 0)   AS ingresos,
           COUNT(DISTINCT a.vehiculo_id) AS vehiculos_usados
    FROM usuarios u
    LEFT JOIN alquileres a ON a.usuario_id = u.usuario_id
    GROUP BY u.tipo_usuario
)
SELECT tipo_usuario,
       usuarios,
       alquileres,
       ingresos,
       vehiculos_usados,
       ROUND(ingresos / NULLIF(vehiculos_usados, 0), 2)         AS ingresos_por_vehiculo,
       ROUND(100 * ingresos / SUM(ingresos) OVER (), 1)         AS pct_ingresos
FROM por_perfil
ORDER BY ingresos_por_vehiculo DESC;

-- c. ¿Cómo evoluciona la demanda por franja horaria y día de la semana en
--    cada ciudad? Franja = hora de inicio. Se da la media de alquileres por
--    día, porque en el periodo no todos los días de la semana salen las
--    mismas veces.
SELECT c.nombre AS ciudad,
       (ARRAY['lunes','martes','miércoles','jueves','viernes','sábado','domingo'])
           [EXTRACT(ISODOW FROM a.inicio)::int] AS dia_semana,
       EXTRACT(HOUR FROM a.inicio)::int AS hora,
       COUNT(*) AS alquileres,
       ROUND(COUNT(*)::numeric / COUNT(DISTINCT a.inicio::date), 1) AS media_por_dia
FROM alquileres a
JOIN vehiculos v ON v.vehiculo_id = a.vehiculo_id
JOIN ciudades  c ON c.ciudad_id   = v.ciudad_id
GROUP BY GROUPING SETS ((c.nombre, EXTRACT(ISODOW FROM a.inicio)),
                        (c.nombre, EXTRACT(HOUR FROM a.inicio)))
ORDER BY ciudad,
         EXTRACT(ISODOW FROM a.inicio) NULLS LAST,
         EXTRACT(HOUR FROM a.inicio) NULLS LAST;
-- GRUPO_5
