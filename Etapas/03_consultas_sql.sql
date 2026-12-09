-- Preguntas de resumen (a, b, c) sobre la base relacional.
--   psql -d cooltra -f 03_consultas_sql.sql
-- La duración y la ciudad del alquiler no se guardan: salen de inicio/fin y
-- de la ciudad del vehículo.
-- a. ¿Qué ciudad tiene mayor número de alquileres por minutos y cuál es su
--    duración media? (la duración media excluye los cancelados, que no llegan
--    a empezar y duran 0 minutos)
--    CTE para el resumen por ciudad y funciones de ventana para el puesto y
--    el peso de cada ciudad sobre el total.
WITH por_ciudad AS (
    SELECT c.nombre AS ciudad,
           COUNT(*) AS alquileres,
           ROUND(AVG(EXTRACT(EPOCH FROM (a.fin - a.inicio)) / 60)
                 FILTER (WHERE a.estado <> 'cancelado'), 1) AS duracion_media_min
    FROM alquileres a
    JOIN vehiculos v ON v.vehiculo_id = a.vehiculo_id
    JOIN ciudades  c ON c.ciudad_id   = v.ciudad_id
    GROUP BY c.nombre
)
SELECT RANK() OVER (ORDER BY alquileres DESC) AS puesto,
       ciudad,
       alquileres,
       ROUND(100.0 * alquileres / SUM(alquileres) OVER (), 1) AS pct_del_total,
       duracion_media_min
FROM por_ciudad
ORDER BY puesto;
-- b. ¿Qué perfil de cliente, particular o profesional, genera más ingresos
--    por vehículo? (ingresos del perfil / vehículos distintos que ha usado;
--    la ventana da el peso de cada perfil sobre los ingresos totales)
SELECT u.tipo_usuario,
       SUM(a.importe) AS ingresos,
       COUNT(DISTINCT a.vehiculo_id) AS vehiculos_usados,
       ROUND(SUM(a.importe) / COUNT(DISTINCT a.vehiculo_id), 2) AS ingresos_por_vehiculo,
       ROUND(100.0 * SUM(a.importe) / SUM(SUM(a.importe)) OVER (), 1) AS pct_ingresos
FROM alquileres a
JOIN usuarios u ON u.usuario_id = a.usuario_id
GROUP BY u.tipo_usuario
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
