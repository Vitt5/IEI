-- Esquema global: Provincia 1 - 1..* Localidad 1 - * Entidad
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
    codigo VARCHAR(50) PRIMARY KEY,
    nombre VARCHAR(255) NOT NULL
);

CREATE TABLE IF NOT EXISTS localidad (
    codigo           VARCHAR(50) PRIMARY KEY,
    nombre           VARCHAR(255) NOT NULL,
    provincia_codigo VARCHAR(50) NOT NULL REFERENCES provincia (codigo) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS entidad (
    cod_entidad      VARCHAR(50) PRIMARY KEY,
    nombre           VARCHAR(255) NOT NULL,
    ambito           ambito_enum NOT NULL,
    direccion        TEXT,
    codigo_postal    VARCHAR(20),
    longitud         NUMERIC(10, 6),
    latitud          NUMERIC(10, 6),
    descripcion      TEXT,
    contacto         VARCHAR(255),
    url              TEXT,
    localidad_codigo VARCHAR(50) NOT NULL REFERENCES localidad (codigo) ON DELETE CASCADE
);
