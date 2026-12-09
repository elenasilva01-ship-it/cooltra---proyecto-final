-- Modelo relacional en 3FN (PostgreSQL). Uso, desde la carpeta del proyecto:
--   psql -d cooltra -f 02_relacional.sql
DROP TABLE IF EXISTS contrato_vehiculo, contratos, clientes_flota, alquileres,
                     vehiculos, usuarios, ciudades CASCADE;
CREATE TABLE ciudades (
    ciudad_id  INT PRIMARY KEY,
    nombre     VARCHAR(50) NOT NULL UNIQUE
);
CREATE TABLE usuarios (
    usuario_id    INT PRIMARY KEY,
    tipo_usuario  VARCHAR(12) NOT NULL CHECK (tipo_usuario IN ('particular', 'profesional')),
    fecha_alta    DATE NOT NULL
);
CREATE TABLE vehiculos (
    vehiculo_id  VARCHAR(10) PRIMARY KEY,
    matricula    VARCHAR(10) NOT NULL UNIQUE,
    modelo       VARCHAR(30) NOT NULL,
    ciudad_id    INT NOT NULL REFERENCES ciudades (ciudad_id),
    linea        VARCHAR(7) NOT NULL CHECK (linea IN ('sharing', 'flota'))
);
CREATE TABLE alquileres (
    alquiler_id   INT PRIMARY KEY,
    usuario_id    INT NOT NULL REFERENCES usuarios (usuario_id),
    vehiculo_id   VARCHAR(10) NOT NULL REFERENCES vehiculos (vehiculo_id),
    inicio        TIMESTAMP NOT NULL,
    fin           TIMESTAMP NOT NULL,
    distancia_km  NUMERIC(6,2) NOT NULL CHECK (distancia_km >= 0),
    importe       NUMERIC(8,2) NOT NULL CHECK (importe >= 0),
    estado        VARCHAR(12) NOT NULL CHECK (estado IN ('completado', 'cancelado', 'interrumpido')),
    CHECK (fin >= inicio)
);
CREATE TABLE clientes_flota (
    cliente_id  INT PRIMARY KEY,
    nombre      VARCHAR(100) NOT NULL,
    tipo        VARCHAR(20) NOT NULL CHECK (tipo IN ('empresa', 'administracion', 'cuerpo de seguridad'))
);
CREATE TABLE contratos (
    contrato_id      INT PRIMARY KEY,
    cliente_id       INT NOT NULL REFERENCES clientes_flota (cliente_id),
    fecha_inicio     DATE NOT NULL,
    fecha_fin        DATE NOT NULL,
    importe_mensual  NUMERIC(10,2) NOT NULL CHECK (importe_mensual >= 0),
    CHECK (fecha_fin >= fecha_inicio)
);
CREATE TABLE contrato_vehiculo (
    contrato_id  INT REFERENCES contratos (contrato_id),
    vehiculo_id  VARCHAR(10) REFERENCES vehiculos (vehiculo_id),
    PRIMARY KEY (contrato_id, vehiculo_id)
);
-- Índices sobre las claves foráneas que usan las consultas
-- GRUPO_5
CREATE INDEX ON alquileres (vehiculo_id);
CREATE INDEX ON alquileres (usuario_id);
CREATE INDEX ON vehiculos (ciudad_id);
CREATE INDEX ON contratos (cliente_id);
-- Carga (los padres antes que los hijos)
\copy ciudades          FROM 'datos/ciudades.csv'          CSV HEADER
\copy usuarios          FROM 'datos/usuarios.csv'          CSV HEADER
\copy vehiculos         FROM 'datos/vehiculos.csv'         CSV HEADER
\copy alquileres        FROM 'datos/alquileres.csv'        CSV HEADER
\copy clientes_flota    FROM 'datos/clientes_flota.csv'    CSV HEADER
\copy contratos         FROM 'datos/contratos.csv'         CSV HEADER
\copy contrato_vehiculo FROM 'datos/contrato_vehiculo.csv' CSV HEADER
