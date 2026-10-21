-- Esquema global: Provincia 1 - 1..* Localidad 1 - * Entidad
-- Los códigos los asigna la BD (SERIAL). Es idempotente: se ejecuta en cada arranque.
DO $$ BEGIN
    CREATE TYPE ambito_enum AS ENUM (
        'MAYORES', 'DISCAPACIDAD', 'SALUD_MENTAL', 'INFANCIA_Y_JUVENTUD', 'MUJER', 'MIGRACION',
        'INCLUSION_SOCIAL', 'EDUCACION_Y_FORMACION', 'EMPLEO_E_INSERCION_LABORAL',
        'SALUD_Y_ATENCION_SOCIOSANITARIA', 'VOLUNTARIADO_Y_PARTICIPACION_COMUNITARIA',
        'CULTURA_Y_DESARROLLO_COMUNITARIO'
    );
EXCEPTION WHEN duplicate_object THEN NULL;
END $$;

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
    cod_entidad      SERIAL PRIMARY KEY,
    nombre           TEXT NOT NULL,
    ambito           ambito_enum NOT NULL,
    direccion        TEXT NOT NULL DEFAULT '',
    codigo_postal    TEXT NOT NULL DEFAULT '',
    longitud         DOUBLE PRECISION,
    latitud          DOUBLE PRECISION,
    descripcion      TEXT NOT NULL DEFAULT '',
    contacto         TEXT NOT NULL DEFAULT '',
    url              TEXT NOT NULL DEFAULT '',
    fuente           TEXT NOT NULL DEFAULT '',
    localidad_codigo INTEGER NOT NULL REFERENCES localidad (codigo),
    UNIQUE (nombre, localidad_codigo, ambito)  -- un centro puede figurar en varios ámbitos
);
CREATE INDEX IF NOT EXISTS idx_entidad_ambito ON entidad (ambito);

-- Migración para bases creadas antes de existir la columna
ALTER TABLE entidad ADD COLUMN IF NOT EXISTS fuente TEXT NOT NULL DEFAULT '';
