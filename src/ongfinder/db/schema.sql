CREATE TABLE IF NOT EXISTS provincia (
    codigo SERIAL PRIMARY KEY,
    nombre TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS localidad (
    codigo           SERIAL PRIMARY KEY,
    nombre           TEXT NOT NULL,
    provincia_codigo INTEGER NOT NULL REFERENCES provincia (codigo),
    UNIQUE (nombre, provincia_codigo)
);

CREATE TABLE IF NOT EXISTS entidad (
    cod_entidad     SERIAL PRIMARY KEY,
    nombre          TEXT NOT NULL,
    ambito          TEXT NOT NULL,
    direccion       TEXT NOT NULL DEFAULT '',
    codigo_postal   TEXT NOT NULL DEFAULT '',
    longitud        DOUBLE PRECISION,
    latitud         DOUBLE PRECISION,
    descripcion     TEXT NOT NULL DEFAULT '',
    contacto        TEXT NOT NULL DEFAULT '',
    url             TEXT NOT NULL DEFAULT '',
    fuente          TEXT NOT NULL DEFAULT '',
    localidad_codigo INTEGER NOT NULL REFERENCES localidad (codigo),
    UNIQUE (nombre, localidad_codigo, ambito)  -- un centro puede figurar en varios ámbitos
);
CREATE INDEX IF NOT EXISTS idx_entidad_ambito ON entidad (ambito);

-- Migración para bases creadas antes de existir la columna
ALTER TABLE entidad ADD COLUMN IF NOT EXISTS fuente TEXT NOT NULL DEFAULT '';
CREATE UNIQUE INDEX IF NOT EXISTS uq_entidad_nombre_loc_ambito ON entidad (nombre, localidad_codigo, ambito);
CREATE UNIQUE INDEX IF NOT EXISTS uq_provincia_nombre ON provincia (nombre);
CREATE UNIQUE INDEX IF NOT EXISTS uq_localidad_nombre_prov ON localidad (nombre, provincia_codigo);
