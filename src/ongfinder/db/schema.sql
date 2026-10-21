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
