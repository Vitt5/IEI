CREATE TABLE IF NOT EXISTS ong (
    id          SERIAL PRIMARY KEY,
    nombre      TEXT NOT NULL,
    ambito      TEXT NOT NULL,
    descripcion TEXT NOT NULL DEFAULT '',
    direccion   TEXT NOT NULL DEFAULT '',
    municipio   TEXT NOT NULL DEFAULT '',
    provincia   TEXT NOT NULL DEFAULT '',
    lat         DOUBLE PRECISION,
    lon         DOUBLE PRECISION,
    web         TEXT NOT NULL DEFAULT '',
    fuente      TEXT NOT NULL DEFAULT '',
    UNIQUE (nombre, municipio)
);
CREATE INDEX IF NOT EXISTS idx_ong_ambito ON ong (ambito);
ALTER TABLE ong ADD COLUMN IF NOT EXISTS codigo_postal TEXT NOT NULL DEFAULT '';
ALTER TABLE ong ADD COLUMN IF NOT EXISTS contacto TEXT NOT NULL DEFAULT '';

